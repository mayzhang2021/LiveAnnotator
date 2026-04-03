"""
extract_module_ports.py

All-in-one tool for module port extraction from PDF schematics and DCFX netlists.

Two generation strategies:
  ┌─────────────────────────────────────────────────────────────────────────────┐
  │ Mode A – PDF only (no --dcfx)                                             │
  │   *_module_ports_pdf.json  : port keys + inside-signal values from PDF    │
  │   *_module_ports_dcfx.json : same port keys, all signal values = ""       │
  │                               (empty framework, ready for future DCFX)    │
  └─────────────────────────────────────────────────────────────────────────────┘
  ┌─────────────────────────────────────────────────────────────────────────────┐
  │ Mode B – PDF + DCFX (--dcfx supplied)                                     │
  │   *_module_ports_pdf.json  : port keys + inside-signal values from PDF    │
  │   *_module_ports_dcfx.json : port keys from PDF (framework only),         │
  │                               signal values EXCLUSIVELY from DCFX.        │
  │                               PDF signals are NEVER used as fallback.     │
  └─────────────────────────────────────────────────────────────────────────────┘

Modes:
  --build       Build page_hierarchy.json from PDF TOC
  --ports       Unified: PDF always + DCFX when --dcfx given (recommended)
  --pdf-ports   Extract port→inside-signal maps from PDF block pages (standalone)
  --dcfx-ports  Extract port→net maps from a Cadence DCFX file (standalone)

Usage:
  python extract_module_ports.py --build <schematic.pdf> [hierarchy.json] [--dcfx <design.dcf.dcfx>]
  python extract_module_ports.py --ports <schematic.pdf> <hierarchy.json> [--dcfx <design.dcf.dcfx>]
  python extract_module_ports.py --pdf-ports <schematic.pdf> <hierarchy.json> [output.json]
  python extract_module_ports.py --dcfx-ports <design.dcf.dcfx> [pdf_ports.json] [output.json]
"""
import sys, re, json, traceback
import pymupdf
import xml.etree.ElementTree as ET
from collections import Counter

# ── Cadence XML namespace constants (shared by DCFX parsing functions) ────────
_NS_OBJ  = "{http://www.cadence.com/xsd/objects}"
_OBJ     = _NS_OBJ + "object"
_ATTR    = _NS_OBJ + "attribute"
_VAL     = _NS_OBJ + "value"
_ALIAS   = _NS_OBJ + "alias"

# Regex to parse DCFX alias names:
# e.g.  @\...\6656153a\(sch_1):page81_i51@\...\mario_module(sch_1):apu_f_lx
_RE_ALIAS = re.compile(
    r':(?P<inst>[^:@\\]+)@[^@]*\.(?P<mod>[A-Za-z]\w+)\(sch_\d+\):(?P<port>[^:@\\\s]+)$',
    re.IGNORECASE
)


def _xml_attrs(obj_elem):
    """Return dict of attribute Name → Value for a Cadence XML object element."""
    return {
        a.get("Name"): a.find(_VAL).get("Value")
        for a in obj_elem.findall(_ATTR)
        if a.find(_VAL) is not None
    }

RE_SUFFIX    = re.compile(r'^_[Ss](\d+)$')

# Port names containing these keywords are power/ground nets.
# They are recorded in the port map with an empty signal value
# (no y-matching needed, saving computation).
_PWR_GND_KEYWORDS = (
    'agnd', 'gnd', '+5v', '-5v', '+15v', '-15v',
    '+24v', '-24v', '48v', '+12v', '-12v',
)

# Port names that start with these prefixes are instrument/module signals and
# should NOT be filtered even if they also contain a GND/PWR keyword.
# e.g. HSD_GND_0_15, APU_AGND, SPMB_GND_REF
_INSTRUMENT_PREFIXES = (
    'hsd_', 'apu_', 'spu_', 'spmb_', 'qms_', 'upd_', 'mcmux_',
)

def _is_pwr_gnd_port(text):
    """Return True if port name is a bare power/ground supply (should be skipped).

    Exception: port names that start with a known instrument prefix (e.g. HSD_,
    APU_) are always kept even if they contain a GND/PWR keyword, because they
    represent instrument-side signals, not board supply rails.
    """
    lower = text.lower()
    if any(lower.startswith(pfx) for pfx in _INSTRUMENT_PREFIXES):
        return False
    return any(kw in lower for kw in _PWR_GND_KEYWORDS)


# ── Step 1 : find flat schematic pages containing module blocks ────────────────

def find_actual_module_pages(doc, hierarchy):
    """
    Automatic discovery of pages where module blocks are actually placed.
    
    Strategy:
    1. Search all PDF pages for pages containing module name text
    2. Exclude pages referenced in hierarchy (second-level attributes)
    3. Result = actual module block placement pages
    
    Returns {mod_name: [pdf_page, …]}
    """
    result = {}

    for mod_name, mod_info in hierarchy.items():
        # Step 1: Find all pages where the module name appears as a whole word.
        # Use word-level extraction instead of raw text substring to avoid
        # false positives from short or generic module names.
        target = mod_name.upper()
        pages_with_text = set()
        for pn in range(doc.page_count):
            pdf_page = pn + 1
            page = doc.load_page(pn)
            words = page.get_text("words")
            if any(w[4].upper() == target for w in words):
                pages_with_text.add(pdf_page)
        
        # Step 2: Collect instance expansion pages to exclude
        hierarchy_pages = set(
            inst["pdf_page"] for inst in mod_info.get("instances", [])
            if isinstance(inst, dict) and "pdf_page" in inst
        )
        
        # Step 3: Calculate actual module block pages
        actual_pages = pages_with_text - hierarchy_pages
        if actual_pages:
            result[mod_name] = sorted(list(actual_pages))
    
    return result


def enrich_with_instkeys(hierarchy, dcfx_path):
    """
    Optional enrichment: parse a DCFX file and add inst_key to each instance
    in the hierarchy dict.  If dcfx_path is None or parsing fails, the
    hierarchy is returned unchanged (inst_key fields simply absent).

    inst_key format: "page81_i51"  (Cadence internal schematic page + instance index)
    """
    if not dcfx_path:
        return hierarchy

    try:
        tree = ET.parse(dcfx_path)
        root = tree.getroot()

        RE_IK = re.compile(r'page\d+_i(\d+)$')
        RE_AL = re.compile(
            r':(?P<inst>[^:@\\]+)@[^@]*\.(?P<mod>[A-Za-z]\w+)\(sch_\d+\):',
            re.IGNORECASE
        )

        # Build (module, instance_index) → pdf_page lookup from current hierarchy
        idx_to_pdfpage = {}
        for mod, info in hierarchy.items():
            for inst in info['instances']:
                idx_to_pdfpage[(mod, inst['instance'])] = inst['pdf_page']

        # Step A: derive inst_key → module from Net aliases (authoritative)
        inst_to_module = {}
        for obj in root.iter(_OBJ):
            for al in obj.findall(_ALIAS):
                am = RE_AL.search(al.get('Name', ''))
                if not am:
                    continue
                mod = am.group('mod').lower()
                if mod in hierarchy:
                    inst_to_module[am.group('inst')] = mod

        # Step B: DesignInstance → collect inst_key / instance_index / module
        # Build reverse map: (module, idx) → inst_key and subdesign_suffix
        idx_to_instkey = {}
        idx_to_subdesign_suffix = {}
        for obj in root.iter(_OBJ):
            attrs = _xml_attrs(obj)
            if 'SUBDESIGN_SUFFIX' not in attrs:
                continue
            inst_key = obj.get('Name', '').rsplit(':', 1)[-1]
            m = RE_IK.search(inst_key)
            if not m:
                continue
            idx = int(m.group(1))
            module = inst_to_module.get(inst_key)
            if module and (module, idx) in idx_to_pdfpage:
                idx_to_instkey[(module, idx)] = inst_key
                raw = attrs.get('SUBDESIGN_SUFFIX', '').strip()
                idx_to_subdesign_suffix[(module, idx)] = raw if raw.startswith('_') else f'_{raw}'

        # Step C: write inst_key and subdesign_suffix into hierarchy instances.
        # Only overwrite subdesign_suffix when DCFX provides a non-empty value
        # (preserves the PDF-matched value as fallback when DCFX is incomplete).
        count = 0
        for mod, info in hierarchy.items():
            for inst in info['instances']:
                ik = idx_to_instkey.get((mod, inst['instance']))
                inst['inst_key'] = ik if ik else ''
                dcfx_suf = idx_to_subdesign_suffix.get((mod, inst['instance']), '')
                if dcfx_suf:
                    inst['subdesign_suffix'] = dcfx_suf
                if ik:
                    count += 1

        print(f"  inst_key enrichment: {count} instances resolved from DCFX.")

    except Exception as e:
        print(f"  WARNING: DCFX inst_key enrichment failed: {e}")

    return hierarchy


def match_suffix_to_pages(doc, suffixes, pdf_pages):
    """
    Match each suffix string (e.g. '_S25') to the pdf_page (1-indexed) whose
    schematic contains the most component names ending with that suffix.

    Algorithm (greedy):
      1. Build score matrix: scores[suffix][pdf_page] = count of words ending
         with suffix (case-insensitive) on that page.
      2. Repeatedly pick the (suffix, pdf_page) pair with the highest score,
         assign it, then remove both from the candidate pool.

    Returns dict: pdf_page (int) → suffix (str)
    """
    scores = {s: {} for s in suffixes}
    for pp in pdf_pages:
        try:
            pg = doc.load_page(pp - 1)
            words = pg.get_text("words")
        except Exception:
            continue
        for s in suffixes:
            pat = s.upper()
            scores[s][pp] = sum(1 for w in words if w[4].upper().endswith(pat))

    result = {}                      # pdf_page → suffix
    remaining_suf  = list(suffixes)
    remaining_page = list(pdf_pages)

    while remaining_suf and remaining_page:
        best_score, best_s, best_pp = -1, None, None
        for s in remaining_suf:
            for pp in remaining_page:
                sc = scores[s].get(pp, 0)
                if sc > best_score:
                    best_score, best_s, best_pp = sc, s, pp
        if best_score <= 0:
            break
        result[best_pp] = best_s
        remaining_suf.remove(best_s)
        remaining_page.remove(best_pp)

    return result


def build_hierarchy_json(pdf_path, output_path, dcfx_path=None):
    """
    Fully automatic: read PDF TOC → discover module_block_page → save page_hierarchy.json.

    Steps:
      1. Parse all module instances from PDF bookmarks (TOC).
      2. For each module, scan all pages to find those NOT in the instance list
         but still containing the module name → these are the block-definition pages.
      3. Merge module_block_page into each module and each instance entry.
      4. Save to output_path.
    """
    RE_MOD = re.compile(
        r'^(?P<module>[A-Za-z]\w+)<page(?P<src_page>\d+)_i(?P<inst>\d+)>\((?P<pdf_page>\d+)\)$'
    )

    doc = pymupdf.open(pdf_path)
    toc = doc.get_toc()

    # ── Step 1: build base hierarchy from TOC ────────────────────────────────
    module_groups = {}
    for _level, title, _page in toc:
        m = RE_MOD.match(title.strip())
        if not m:
            continue
        mod_name = m.group("module")
        module_groups.setdefault(mod_name, []).append({
            "instance": int(m.group("inst")),
            "src_page": int(m.group("src_page")),
            "pdf_page": int(m.group("pdf_page")),
        })

    hierarchy = {}
    for mod_name, instances in module_groups.items():
        instances.sort(key=lambda x: x["pdf_page"])
        hierarchy[mod_name] = {
            "instance_count": len(instances),
            "src_page":       instances[0]["src_page"],
            # inst_key: always present in output; populated ONLY when --dcfx is supplied.
            #           Without DCFX, remains "".
            # subdesign_suffix: populated from PDF (component name matching); DCFX overrides if available.
            "instances":      [dict(inst, inst_key="", subdesign_suffix="") for inst in instances],
        }

    # ── Step 2: discover module_block_page for each module ───────────────────
    block_pages = find_actual_module_pages(doc, hierarchy)

    # ── Step 2.5: extract SUBDESIGN_SUFFIX labels (_Sxx) from block definition pages
    # Works from PDF alone (no DCFX needed).
    # a) Reads each block rect → collects suffix labels.
    # b) Scores every (suffix, instance_pdf_page) pair by counting component
    #    names ending with that suffix on that page, then greedy-assigns each
    #    suffix to the best-matching page → builds `suffix_to_pdf_page` dict
    #    (suffix → pdf_page) at module level and fills per-instance `subdesign_suffix`.
    def _site_sort_key(s: str):
        m_num = re.search(r'(\d+)$', s)
        return int(m_num.group(1)) if m_num else s

    pdf_suffix_to_page = {}   # mod_name → {suffix → pdf_page}
    pdf_suffix_map     = {}   # mod_name → {pdf_page → suffix}  (internal)
    for mod_name, pages in block_pages.items():
        suffixes = []
        for pdf_page in pages:
            try:
                pg = doc.load_page(pdf_page - 1)
                words = pg.get_text("words")
                block_rects = find_block_rects(pg, mod_name)
                for br in block_rects:
                    suf = find_suffix_near(words, br)
                    if suf:
                        suffixes.append(suf)
            except Exception:
                pass
        if not suffixes:
            continue
        suffixes_sorted = sorted(set(suffixes), key=_site_sort_key)
        # Match each suffix to the instance page where it appears most often
        inst_pages = [i["pdf_page"] for i in hierarchy[mod_name]["instances"]]
        page_to_suf = match_suffix_to_pages(doc, suffixes_sorted, inst_pages)
        pdf_suffix_map[mod_name] = page_to_suf
        # Invert and sort by pdf_page value to match instances order
        pdf_suffix_to_page[mod_name] = {
            suf: pp
            for suf, pp in sorted(
                ((suf, pp) for pp, suf in page_to_suf.items()),
                key=lambda x: x[1]
            )
        }

    doc.close()

    # ── Step 3: merge module_block_pages and suffix_to_pdf_page into hierarchy ──
    for mod_name, pages in block_pages.items():
        if mod_name not in hierarchy:
            continue
        hierarchy[mod_name]["module_block_pages"] = pages   # always a list
        if mod_name in pdf_suffix_to_page:
            hierarchy[mod_name]["suffix_to_pdf_page"] = pdf_suffix_to_page[mod_name]
        suf_map = pdf_suffix_map.get(mod_name, {})
        for inst in hierarchy[mod_name]["instances"]:
            inst["module_block_page"] = pages[0]   # single int per instance
            inst.setdefault("inst_key", "")
            inst["subdesign_suffix"] = suf_map.get(inst["pdf_page"], "")

    # ── Step 4: reorder keys and save ────────────────────────────────────────
    key_order = ["instance_count", "src_page", "module_block_pages", "suffix_to_pdf_page", "instances"]
    ordered = {}
    for mod_name, info in hierarchy.items():
        ordered[mod_name] = {k: info[k] for k in key_order if k in info}
    hierarchy = ordered

    # ── Step 5 (optional): enrich with DCFX inst_key ───────────────────────
    if dcfx_path:
        print(f"Enriching with DCFX inst_key from: {dcfx_path}")
        hierarchy = enrich_with_instkeys(hierarchy, dcfx_path)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(hierarchy, f, indent=2, ensure_ascii=False)

    print(f"Hierarchy saved to: {output_path}")
    for mod_name, info in hierarchy.items():
        blk = info.get('module_block_pages', '?')
        has_ik = any(i.get('inst_key') for i in info['instances'])
        ik_tag = '  [inst_key: yes]' if has_ik else ''
        print(f"  {mod_name}: {info['instance_count']} instances, module_block_pages={blk}{ik_tag}")

    return hierarchy


# ── Step 2 : find module block rectangle(s) on a page ─────────────────────────

def find_block_rects(page, mod_name):
    """
    Locate all instances of a module block rectangle on this page.

    Primary strategy:
      1. Find the smallest drawing rect containing the title (title_rect / name box).
      2. Find all drawing rects that share an exact edge with title_rect
         (x0, x1, y0, or y1 exactly equal → the two sub-boxes are adjacent).
      3. Merge all found rects into one bounding rect = full block boundary.

    Fallback (when no rect drawings exist):
      Infer block boundaries from the x-gap between inside/outside text columns.

    Returns list of pymupdf.Rect (one per block instance on this page).
    """
    title = mod_name.upper()
    words = page.get_text("words")
    drawings = page.get_drawings()

    # Pre-collect all valid drawing rects (width>20, height>20)
    all_rects = []
    for d in drawings:
        r = d.get("rect")
        if r is None:
            continue
        r = pymupdf.Rect(r)
        if r.width > 20 and r.height > 20:
            all_rects.append(r)

    # Pre-collect unique tall vertical line segments (dx<2, dy>100)
    # These form the left/right edges of blocks drawn with individual strokes
    _vl_seen = set()
    vline_segments = []   # (x, y0, y1)
    for d in drawings:
        for item in d.get("items", []):
            if item[0] != "l":
                continue
            p1, p2 = item[1], item[2]
            if abs(p1.x - p2.x) < 2 and abs(p1.y - p2.y) > 100:
                vx  = (p1.x + p2.x) / 2
                vy0 = min(p1.y, p2.y)
                vy1 = max(p1.y, p2.y)
                key = (round(vx, 1), round(vy0, 1), round(vy1, 1))
                if key not in _vl_seen:
                    _vl_seen.add(key)
                    vline_segments.append((vx, vy0, vy1))

    # Collect all title positions
    title_positions = []   # (cx, cy)
    for w in words:
        if w[4].upper() == title:
            cx = (w[0] + w[2]) / 2
            cy = (w[1] + w[3]) / 2
            title_positions.append((cx, cy))

    if not title_positions:
        return []

    def shares_edge(r1, r2):
        """Return True if r1 and r2 share exactly one common edge coordinate."""
        return (r1.x0 == r2.x0 or r1.x1 == r2.x1 or
                r1.y0 == r2.y0 or r1.y1 == r2.y1 or
                r1.y1 == r2.y0 or r1.y0 == r2.y1)

    rects = []
    for (cx, cy) in title_positions:
        pt = pymupdf.Point(cx, cy)

        # ── Step 1: find smallest rect containing the title (name box) ────────
        title_rect, best_area = None, float('inf')
        for r in all_rects:
            if r.contains(pt):
                area = r.get_area()
                if area < best_area:
                    best_area = area
                    title_rect = r

        if title_rect is None:
            # ── Secondary fallback: pair vertical lines flanking the title ─────
            lefts  = [(vx, vy0, vy1) for vx, vy0, vy1 in vline_segments
                      if vx < cx and vy0 <= cy <= vy1]
            rights = [(vx, vy0, vy1) for vx, vy0, vy1 in vline_segments
                      if vx > cx and vy0 <= cy <= vy1]
            if lefts and rights:
                lx, ly0, ly1 = max(lefts,  key=lambda v: v[0])
                rx, ry0, ry1 = min(rights, key=lambda v: v[0])
                blk_y0 = max(ly0, ry0)
                blk_y1 = min(ly1, ry1)
                rects.append(pymupdf.Rect(lx, blk_y0, rx, blk_y1))
                continue
            # No vertical lines found → fall through to text-gap fallback below
        else:
            # ── Step 2: collect all rects sharing an exact edge with title_rect
            group = [title_rect]
            for r in all_rects:
                if r == title_rect:
                    continue
                if shares_edge(title_rect, r):
                    group.append(r)

            # ── Step 3: merge all into one bounding rect
            x0 = min(r.x0 for r in group)
            y0 = min(r.y0 for r in group)
            x1 = max(r.x1 for r in group)
            y1 = max(r.y1 for r in group)
            rects.append(pymupdf.Rect(x0, y0, x1, y1))
            continue

        # ── Fallback: infer from text x-gap distribution ──────────────────────

        # Step 1: block height from same-column title spacing
        same_col_y = sorted(p[1] for p in title_positions if abs(p[0] - cx) < 50)
        idx_y = same_col_y.index(cy)
        if idx_y + 1 < len(same_col_y):
            block_height = same_col_y[idx_y + 1] - cy - 20
        elif idx_y > 0:
            block_height = cy - same_col_y[idx_y - 1] - 20
        else:
            block_height = 680

        y_min = cy - 50        # include the suffix label above the title
        y_max = cy + block_height

        # Step 2: column half-width from same-row title spacing
        same_row_x = sorted(p[0] for p in title_positions if abs(p[1] - cy) < 50)
        idx_x = same_row_x.index(cx)
        neighbors = []
        if idx_x > 0:
            neighbors.append(abs(cx - same_row_x[idx_x - 1]))
        if idx_x + 1 < len(same_row_x):
            neighbors.append(abs(same_row_x[idx_x + 1] - cx))
        col_half = min(neighbors) / 2 - 10 if neighbors else 280

        # Step 3: collect word x-positions in this column/row band
        col_word_x = []
        for w in words:
            wcx = (w[0] + w[2]) / 2
            wcy = (w[1] + w[3]) / 2
            text = w[4]
            if text.upper() == title or re.match(r'^_[Ss]\d+$', text):
                continue
            if (cx - col_half <= wcx <= cx + col_half and
                    y_min <= wcy <= y_max):
                col_word_x.append(wcx)

        if len(col_word_x) < 4:
            rects.append(pymupdf.Rect(cx - 130, y_min, cx + 130, y_max))
            continue

        # Step 4: find the largest x-gap on each side → block boundary
        def largest_gap_mid(xs):
            xs = sorted(xs)
            if len(xs) < 2:
                return None
            gaps = [(xs[i+1] - xs[i], (xs[i] + xs[i+1]) / 2)
                    for i in range(len(xs) - 1)]
            return max(gaps, key=lambda g: g[0])[1]

        left_x  = [wcx for wcx in col_word_x if wcx < cx - 10]
        right_x = [wcx for wcx in col_word_x if wcx > cx + 10]

        left_boundary  = largest_gap_mid(left_x)  or (cx - 130)
        right_boundary = largest_gap_mid(right_x) or (cx + 130)

        rects.append(pymupdf.Rect(left_boundary, y_min, right_boundary, y_max))

    return rects


# ── Step 3 : extract suffix + port_map from one block ────────────────────────

def find_suffix_near(words, block_rect, margin=60):
    """
    Find _Sx label near the block (inside enlarged search area).
    Returns the CLOSEST suffix to the block's top-right corner,
    not the first one found in word order (avoids picking a bottom-row
    suffix when searching a top-row block in the same column).
    """
    search = pymupdf.Rect(
        block_rect.x0 - margin, block_rect.y0 - margin,
        block_rect.x1 + margin, block_rect.y1 + margin
    )
    # Reference point: top-right corner of block (suffix label is typically there)
    ref_x, ref_y = block_rect.x1, block_rect.y0

    best_suffix, best_dist = None, float('inf')
    for w in words:
        m = RE_SUFFIX.match(w[4])
        if m:
            cx = (w[0] + w[2]) / 2
            cy = (w[1] + w[3]) / 2
            if search.contains(pymupdf.Point(cx, cy)):
                dist = (cx - ref_x) ** 2 + (cy - ref_y) ** 2
                if dist < best_dist:
                    best_dist = dist
                    best_suffix = w[4]
    return best_suffix


def extract_port_map(words, block_rect, all_block_rects, mod_name=""):
    """
    For each inside port name, scan outward from the block edge on the same
    y-row and return the first word with len > 3 as the signal.

    Words inside ANY block rectangle are excluded from the outside candidate pool.
    The module name (mod_name) is excluded from inside ports.

    y_tol is computed dynamically as half the minimum gap between adjacent
    inside port y-positions (so we never match across rows).

    Returns {port_name: signal_string} ordered left-side first, then right-side,
    each sorted by y ascending.
    """
    cx_mid = (block_rect.x0 + block_rect.x1) / 2
    exclude_text = mod_name.upper()

    def in_any_block(cx, cy):
        for r in all_block_rects:
            if r.x0 <= cx <= r.x1 and r.y0 <= cy <= r.y1:
                return True
        return False

    inside        = []
    outside_left  = []
    outside_right = []

    for w in words:
        cx = (w[0] + w[2]) / 2
        cy = (w[1] + w[3]) / 2
        text = w[4].strip()
        if not text or len(text) <= 1:
            continue
        if (block_rect.x0 <= cx <= block_rect.x1 and
                block_rect.y0 <= cy <= block_rect.y1):
            if text != exclude_text:
                inside.append((cx, cy, text))
        elif cx < block_rect.x0 and block_rect.y0 <= cy <= block_rect.y1 and not in_any_block(cx, cy):
            outside_left.append((cx, w[3], text))   # use y1 (bottom edge)
        elif cx > block_rect.x1 and block_rect.y0 <= cy <= block_rect.y1 and not in_any_block(cx, cy):
            outside_right.append((cx, w[3], text))  # use y1 (bottom edge)

    # Compute y_tol from minimum gap between adjacent inside port y-positions
    inside_ys = sorted(set(round(cy, 1) for _, cy, _ in inside))
    if len(inside_ys) >= 2:
        min_gap = min(inside_ys[i+1] - inside_ys[i]
                      for i in range(len(inside_ys) - 1))
        y_tol = min_gap * 0.7
    else:
        y_tol = 5.0

    # Collect results with sort key: (side: 0=left 1=right, y)
    entries = []
    for px, py, port in inside:
        if _is_pwr_gnd_port(port):
            side = 0 if px <= cx_mid else 1
            entries.append((side, py, port, ""))
            continue

        if px <= cx_mid:
            side = 0
            candidates = [(cx, text) for cx, cy, text in outside_left
                          if abs(cy - py) <= y_tol]
            candidates.sort(key=lambda v: -v[0])
        else:
            side = 1
            candidates = [(cx, text) for cx, cy, text in outside_right
                          if abs(cy - py) <= y_tol]
            candidates.sort(key=lambda v: v[0])

        signal = ""
        for _, text in candidates:
            if len(text) > 3:
                signal = text
                break
        entries.append((side, py, port, signal))

    entries.sort(key=lambda e: (e[0], e[1]))
    return {port: signal for _, _, port, signal in entries}



def parse_dcfx(dcfx_path, pdf_ports_path=None):
    """
    Parse a Cadence DCFX file and return port→net maps.

    Port keys (framework) are taken from the PDF json (if supplied).
    Signal values come EXCLUSIVELY from the DCFX netlist — PDF inside-signal
    values are NEVER used as fallback.

    Returns:
        {
          "mario_module": { "_S1": {"APU_F_LX": "APU32_24_FH72", …}, … },
          "nezha_module": { … },
        }

    Value resolution per port:
      1. DCFX real signal (non-empty)               → use DCFX signal
      2. Synonym propagation (sibling on same Net)   → copy sibling value
      3. ""                                          → DCFX has no mapping
    """
    print(f"Parsing: {dcfx_path}")
    tree = ET.parse(dcfx_path)
    root = tree.getroot()

    # ── Step 1: build instance_key → (module_name, suffix, x, y) ────────────
    inst_map = {}   # instance_key → [module_name, suffix, x, y]
    for obj in root.iter(_OBJ):
        attrs = _xml_attrs(obj)
        suffix = attrs.get("SUBDESIGN_SUFFIX")
        if suffix is None:
            continue
        inst_key = obj.get("Name", "").rsplit(":", 1)[-1]
        xy_str = attrs.get("XY", "(0,0)")
        xy_m = re.search(r'\((-?[\d.]+),(-?[\d.]+)\)', xy_str)
        x = float(xy_m.group(1)) if xy_m else 0.0
        y = float(xy_m.group(2)) if xy_m else 0.0
        inst_map[inst_key] = [None, suffix, x, y]
    print(f"  Found {len(inst_map)} subdesign instances")

    # ── Step 2: build PDF port whitelist (per module, upper-cased) ───────────
    pdf_data = None
    port_whitelist = {}
    if pdf_ports_path:
        with open(pdf_ports_path, encoding="utf-8") as f:
            pdf_data = json.load(f)
        for mod_name, mod_info in pdf_data.items():
            instances_data = mod_info.get("instances", mod_info)
            ports = set()
            for suffix_ports in instances_data.values():
                ports.update(p.lower() for p in suffix_ports.keys())
            port_whitelist[mod_name.lower()] = ports
        print(f"  PDF whitelist loaded: {', '.join(f'{m}({len(p)} ports)' for m,p in port_whitelist.items())}")

    # ── Step 2.5: build port name remap & synonym groups from module-level aliases
    # Module-level aliases (no instance path) reveal that different port names
    # co-exist on the same Net object inside the module, meaning they are
    # electrically identical.
    #
    # Two outputs:
    #   port_remap:    dcfx_internal_name → pdf_port_name   (for names NOT in PDF)
    #   port_synonyms: module → {pdf_port → set of sibling pdf_ports on same Net}
    #                  (for names that ARE all in PDF but wired together internally)
    _RE_MOD_ALIAS = re.compile(
        r'^@[^@]*\.(?P<mod>[A-Za-z]\w+)\(sch_\d+\):(?P<name>\S+)$', re.I
    )
    port_remap    = {}   # module → {dcfx_port_lower: pdf_port_lower}
    port_synonyms = {}   # module → {pdf_port_lower: set of sibling pdf_port_lowers}
    if port_whitelist:
        for obj in root.iter(_OBJ):
            mod_names_on_net = {}  # module → set of alias names (upper)
            for al in obj.findall(_ALIAS):
                aname = al.get("Name", "")
                if aname.count("@") > 1:
                    continue
                m = _RE_MOD_ALIAS.match(aname)
                if not m:
                    continue
                mod = m.group("mod").lower()
                name = m.group("name").lower()
                # Strip Cadence page-prefix (e.g. page1_, page2_) — tool artifact
                name = re.sub(r'^page\d+_', '', name)
                mod_names_on_net.setdefault(mod, set()).add(name)

            for mod, names in mod_names_on_net.items():
                wl = port_whitelist.get(mod)
                if wl is None:
                    continue
                pdf_names  = names & wl
                dcfx_names = names - wl
                # Case A: DCFX internal names not in PDF → remap to a PDF name
                if pdf_names and dcfx_names:
                    remap = port_remap.setdefault(mod, {})
                    for dn in dcfx_names:
                        # Pick ONE pdf target (arbitrary but deterministic)
                        remap[dn] = sorted(pdf_names)[0]
                # Case B: multiple PDF port names on same Net → synonym group
                if len(pdf_names) >= 2:
                    syns = port_synonyms.setdefault(mod, {})
                    for pn in pdf_names:
                        syns.setdefault(pn, set()).update(pdf_names - {pn})

        if port_remap:
            for mod, remap in port_remap.items():
                print(f"  Port remap ({mod}): {len(remap)} DCFX→PDF translations")
                for dn, pn in sorted(remap.items()):
                    print(f"    {dn:30s} → {pn}")
        if port_synonyms:
            for mod, syns in port_synonyms.items():
                print(f"  Port synonyms ({mod}): {len(syns)} ports with siblings")
                for pn, siblings in sorted(syns.items()):
                    print(f"    {pn:30s} ↔ {sorted(siblings)}")

    # ── Step 3: parse top-level Net objects → port → signal ─────────────────
    result = {}
    nets_parsed = mappings_found = shared_count = 0
    for obj in root.iter(_OBJ):
        attrs = _xml_attrs(obj)
        signal = attrs.get("CDS_PHYS_NET_NAME") or obj.get("AltName", "")
        if not signal:
            continue

        hits = []
        for alias_elem in obj.findall(_ALIAS):
            alias_name = alias_elem.get("Name", "")
            m = _RE_ALIAS.search(alias_name)
            if not m:
                continue
            inst_key    = m.group("inst")
            port_name   = m.group("port").upper()
            module_name = m.group("mod").lower()
            if inst_key not in inst_map:
                continue
            # Apply port name remap: translate DCFX internal name → PDF name
            remap = port_remap.get(module_name)
            port_key = port_name.lower()
            if remap and port_key in remap:
                port_name = remap[port_key].upper()
            wl = port_whitelist.get(module_name)
            if wl is not None and port_name.lower() not in wl:
                continue
            suffix = inst_map[inst_key][1]
            if inst_map[inst_key][0] is None:
                inst_map[inst_key][0] = module_name
            hits.append((module_name, inst_key, suffix, port_name))

        # Count how many distinct instances share the same (mod, port) on
        # this Net.  A port connected to 2+ instances via the same physical
        # net is perfectly valid — every instance gets the PHYS_NET value.
        port_instance_count = Counter((mod, port) for mod, _, suf, port in hits)
        for module_name, inst_key, suffix, port_name in hits:
            key = (module_name, port_name)
            if port_instance_count[key] > 1:
                shared_count += 1
            # Ports whose top-level PHYS_NET is strictly "GND" carry no
            # useful routing info → clear them so they stay empty.
            val = "" if signal == "GND" else signal
            result.setdefault(module_name, {}).setdefault(suffix, {})[port_name] = val
            mappings_found += 1
        nets_parsed += 1

    print(f"  Nets parsed: {nets_parsed},  mappings found: {mappings_found},  cross-instance shared: {shared_count}")

    # ── Step 4: sort suffixes by XY (left group first, then y asc) ───────────
    suffix_xy = {}
    for inst_key, (mod, suf, x, y) in inst_map.items():
        if mod is not None:
            suffix_xy[(mod, suf)] = (x, y)

    def _suf_sort(module_name, suffix):
        x, y = suffix_xy.get((module_name, suffix), (0, 0))
        return (0 if x < 0 else 1, y, x)

    ordered_result = {}
    for mod_name, suffixes in result.items():
        sorted_suf = sorted(suffixes.keys(), key=lambda s: _suf_sort(mod_name, s))
        ordered_result[mod_name] = {s: suffixes[s] for s in sorted_suf}
    result = ordered_result

    # ── Step 5: sort ports by PDF port order ─────────────────────────────────
    if pdf_data:
        for mod_name, suffixes in result.items():
            pdf_mod = pdf_data.get(mod_name, {})
            pdf_instances = pdf_mod.get("instances", pdf_mod)
            ref_order = []
            for suf_data in pdf_instances.values():
                ref_order = list(suf_data.keys())
                break
            if not ref_order:
                continue
            ref_index = {p: i for i, p in enumerate(ref_order)}
            for suffix, port_map in suffixes.items():
                sorted_ports = sorted(port_map.keys(), key=lambda p: ref_index.get(p, len(ref_order)))
                suffixes[suffix] = {p: port_map[p] for p in sorted_ports}

    # ── Step 6: use PDF port list as template; fill values from DCFX ONLY ─────
    # Port keys:     copied from _pdf.json — defines which ports exist and their order.
    # Signal values: DCFX real signal > __shared__ > "" (NEVER fall back to PDF signal).
    # This enforces Mode B: once DCFX is involved, PDF signals are not consulted.
    if pdf_data:
        for mod_name, mod_info in pdf_data.items():
            pdf_instances = mod_info.get("instances", mod_info)
            for suffix, pdf_pm in pdf_instances.items():
                dcfx_pm = result.get(mod_name, {}).get(suffix, {})
                merged = {}
                for port, pdf_sig in pdf_pm.items():
                    if _is_pwr_gnd_port(port):
                        merged[port] = ""   # power/GND port: always empty (same rule as PDF extraction)
                        continue
                    dcfx_sig = dcfx_pm.get(port)
                    if dcfx_sig and dcfx_sig != "__shared__":
                        merged[port] = dcfx_sig
                    elif dcfx_sig == "__shared__":
                        merged[port] = "__shared__"
                    else:
                        merged[port] = ""   # DCFX has no net for this port
                result.setdefault(mod_name, {})[suffix] = merged

    # ── Step 6.5: synonym propagation — fill empty ports from sibling ports ──
    # If SPU_FH_A and SPMB_CH0_IN_F are synonyms (same Net inside module),
    # and SPMB_CH0_IN_F has a value but SPU_FH_A doesn't, copy the value over.
    if pdf_data and port_synonyms:
        syn_filled = 0
        for module_name, suffix_dict in result.items():
            syns = port_synonyms.get(module_name, {})
            if not syns:
                continue
            for suffix, port_map in suffix_dict.items():
                for port in list(port_map.keys()):
                    if port_map[port]:  # already has a value
                        continue
                    siblings = syns.get(port.lower(), set())
                    for sib in siblings:
                        sib_val = port_map.get(sib.upper(), "")
                        if sib_val and sib_val != "__shared__":
                            port_map[port] = sib_val
                            syn_filled += 1
                            break
        if syn_filled:
            print(f"  Synonym propagation: {syn_filled} ports filled from siblings")

    # ── Step 7: wrap with metadata from pdf_data (mirror _pdf.json structure) ─
    if pdf_data:
        wrapped = {}
        for mod_name, suffixes in result.items():
            pdf_mod = pdf_data.get(mod_name, {})
            pdf_instances = pdf_mod.get("instances", pdf_mod)
            # Reorder suffixes to match PDF page order
            pdf_order = list(pdf_instances.keys())
            ordered_suffixes = {s: suffixes[s] for s in pdf_order if s in suffixes}
            # Append any DCFX-only suffixes not seen in PDF (shouldn't normally happen)
            for s in suffixes:
                if s not in ordered_suffixes:
                    ordered_suffixes[s] = suffixes[s]
            wrapped[mod_name] = {
                "instance_count":     pdf_mod.get("instance_count", len(ordered_suffixes)),
                "module_block_pages": pdf_mod.get("module_block_pages", []),
                "instances":          ordered_suffixes,
            }
        result = wrapped

    # ── Summary ───────────────────────────────────────────────────────────────
    for mod_name, mod_info in sorted(result.items()):
        suffixes = mod_info.get("instances", mod_info)
        print(f"\n  {mod_name}: {len(suffixes)} instance(s)")
        for suffix in sorted(suffixes):
            pm = suffixes[suffix]
            print(f"    {suffix}: {len(pm)} port mappings")
            for port, sig in list(pm.items())[:3]:
                print(f"      {port:<30} -> {sig}")
            if len(pm) > 3:
                print(f"      … ({len(pm)-3} more)")

    return result


def process(pdf_path, hierarchy_path):
    doc = pymupdf.open(pdf_path)
    with open(hierarchy_path, encoding="utf-8") as f:
        hierarchy = json.load(f)

    result = {}

    for mod_name, mod_info in hierarchy.items():
        pages = mod_info.get("module_block_pages", [])
        if not pages:
            print(f"\nWARNING: No module_block_pages for {mod_name} in hierarchy")
            continue

        print(f"\n{'='*60}")
        print(f"MODULE: {mod_name}")

        instances = {}   # suffix (e.g. "S1") → port_map dict

        for pdf_page in pages:
            try:
                page = doc.load_page(pdf_page - 1)
                words = page.get_text("words")
                block_rects = find_block_rects(page, mod_name)

                print(f"  PDF page {pdf_page}: {len(block_rects)} block(s) found")

                for i, block_rect in enumerate(block_rects):
                    suffix   = find_suffix_near(words, block_rect) or f"blk{len(instances)}"
                    port_map = extract_port_map(words, block_rect, block_rects, mod_name)

                    instances[suffix] = port_map
                    print(f"    {suffix}: {len(port_map)} port mappings")
                    for port, sig in list(port_map.items())[:5]:
                        print(f"      {port:<25} -> {sig}")
                    if len(port_map) > 5:
                        print(f"      … ({len(port_map)-5} more)")

            except Exception as e:
                print(f"\n  ERROR processing page {pdf_page}: {e}")
                traceback.print_exc()

        # Reorder suffixes to match page_hierarchy.json instance order (by pdf_page)
        hier_order = [inst["subdesign_suffix"] for inst in mod_info.get("instances", [])
                      if inst.get("subdesign_suffix")]
        ordered_instances = {s: instances[s] for s in hier_order if s in instances}
        # Append any unmatched suffixes (fallback)
        for s in instances:
            if s not in ordered_instances:
                ordered_instances[s] = instances[s]

        result[mod_name] = {
            "instance_count": mod_info.get("instance_count", 0),
            "module_block_pages": pages,
            "instances": ordered_instances,
        }

    doc.close()
    return result


def main():
    # ── Mode 1: --build       → generate page_hierarchy.json from PDF TOC
    # ── Mode 2: --ports       → unified: PDF ports always; DCFX ports if --dcfx given
    # ── Mode 3: --pdf-ports   → extract port maps from PDF block pages (standalone)
    # ── Mode 4: --dcfx-ports  → extract port→net maps from DCFX (+ optional PDF merge)

    mode = sys.argv[1] if len(sys.argv) >= 2 else ""

    # ── --build ──────────────────────────────────────────────────────────────
    if mode == "--build":
        if len(sys.argv) < 3:
            print("Usage: python extract_module_ports.py --build <schematic.pdf> [hierarchy.json] [--dcfx <design.dcf.dcfx>]")
            sys.exit(1)
        pdf_path  = sys.argv[2]
        dcfx_path = None
        pos_args  = []
        i = 3
        while i < len(sys.argv):
            if sys.argv[i] == '--dcfx' and i + 1 < len(sys.argv):
                dcfx_path = sys.argv[i + 1]
                i += 2
            else:
                pos_args.append(sys.argv[i])
                i += 1
        out_hier = pos_args[0] if pos_args else pdf_path.replace('.pdf', '_hierarchy.json')
        build_hierarchy_json(pdf_path, out_hier, dcfx_path=dcfx_path)
        return

    # ── --ports  (unified PDF → always; DCFX → only when --dcfx given) ───────
    # Usage:
    #   python extract_module_ports.py --ports <pdf> <hierarchy.json> [--dcfx <design.dcf.dcfx>]
    #                                  [--out-pdf <out_pdf.json>] [--out-dcfx <out_dcfx.json>]
    #
    # Behaviour:
    #   Step 1 (always):  run PDF block extraction → save *_module_ports_pdf.json
    #   Step 2 (if dcfx): use Step 1 output as template, overlay DCFX nets
    #                     → save *_module_ports_dcfx.json
    #   No dcfx given  :  *_module_ports_dcfx.json is left untouched.
    if mode == "--ports":
        if len(sys.argv) < 4:
            print("Usage: python extract_module_ports.py --ports <schematic.pdf> <hierarchy.json> [--dcfx <design.dcf.dcfx>] [--out-pdf <file>] [--out-dcfx <file>]")
            sys.exit(1)
        pdf_path       = sys.argv[2]
        hierarchy_path = sys.argv[3]
        dcfx_path      = None
        out_pdf        = None
        out_dcfx       = None
        i = 4
        while i < len(sys.argv):
            if sys.argv[i] == '--dcfx' and i + 1 < len(sys.argv):
                dcfx_path = sys.argv[i + 1]; i += 2
            elif sys.argv[i] == '--out-pdf' and i + 1 < len(sys.argv):
                out_pdf = sys.argv[i + 1]; i += 2
            elif sys.argv[i] == '--out-dcfx' and i + 1 < len(sys.argv):
                out_dcfx = sys.argv[i + 1]; i += 2
            else:
                i += 1
        stem     = pdf_path.replace(".pdf", "")
        out_pdf  = out_pdf  or f"{stem}_module_ports_pdf.json"
        out_dcfx = out_dcfx or f"{stem}_module_ports_dcfx.json"

        # Step 1: PDF extraction → always done
        print(f"\n{'='*60}")
        print(f"Step 1: Extracting PDF inside-signal port maps")
        print(f"{'='*60}")
        pdf_result = process(pdf_path, hierarchy_path)
        with open(out_pdf, "w", encoding="utf-8") as f:
            json.dump(pdf_result, f, indent=2, ensure_ascii=False)
        print(f"\n=> PDF ports saved to: {out_pdf}")

        # Step 2 (Mode B): DCFX extraction — port keys from PDF, signals from DCFX only
        if dcfx_path:
            print(f"\n{'='*60}")
            print(f"Step 2 [Mode B]: Extracting DCFX nets (PDF framework + DCFX signals ONLY)")
            print(f"{'='*60}")
            dcfx_result = parse_dcfx(dcfx_path, out_pdf)
            with open(out_dcfx, "w", encoding="utf-8") as f:
                json.dump(dcfx_result, f, indent=2, ensure_ascii=False)
            print(f"\n=> DCFX ports saved to: {out_dcfx}")
        else:
            # ── Mode A (PDF only): create empty DCFX framework ──────────────
            # Same port keys as pdf_result but ALL signal values = ""
            # Always (re)create the file to keep it in sync with the PDF output.
            clean = {}
            for mod_name, mod_info in pdf_result.items():
                clean[mod_name] = {
                    "instance_count":     mod_info["instance_count"],
                    "module_block_pages": mod_info["module_block_pages"],
                    "instances": {
                        suf: {port: "" for port in pm}
                        for suf, pm in mod_info["instances"].items()
                    },
                }
            with open(out_dcfx, "w", encoding="utf-8") as f:
                json.dump(clean, f, indent=2, ensure_ascii=False)
            print(f"\n[Mode A — No --dcfx supplied. Empty DCFX framework saved to: {out_dcfx}]")
        return

    # ── --dcfx-ports ─────────────────────────────────────────────────────────
    if mode == "--dcfx-ports":
        if len(sys.argv) < 3:
            print("Usage: python extract_module_ports.py --dcfx-ports <design.dcf.dcfx> [pdf_ports.json] [output.json]")
            sys.exit(1)
        dcfx_path      = sys.argv[2]
        pdf_ports_path = sys.argv[3] if len(sys.argv) > 3 else None
        out_path       = sys.argv[4] if len(sys.argv) > 4 else \
                         dcfx_path.replace(".dcf.dcfx", "_module_ports_dcfx.json").replace(".dcfx", "_module_ports_dcfx.json")
        result = parse_dcfx(dcfx_path, pdf_ports_path)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        print(f"\n=> Saved to: {out_path}")
        return

    # ── --pdf-ports (or legacy positional args) ───────────────────────────────
    if mode == "--pdf-ports":
        args = sys.argv[2:]
    else:
        args = sys.argv[1:]   # backward-compatible: no flag needed

    if len(args) < 2:
        print("Usage:")
        print("  Build hierarchy  : python extract_module_ports.py --build <schematic.pdf> [hierarchy.json]")
        print("  Unified ports    : python extract_module_ports.py --ports <schematic.pdf> <hierarchy.json> [--dcfx <design.dcf.dcfx>]")
        print("  PDF ports only   : python extract_module_ports.py --pdf-ports <schematic.pdf> <hierarchy.json> [output.json]")
        print("  DCFX ports only  : python extract_module_ports.py --dcfx-ports <design.dcf.dcfx> [pdf_ports.json] [output.json]")
        sys.exit(1)

    pdf_path       = args[0]
    hierarchy_path = args[1]
    out_path       = args[2] if len(args) > 2 else \
                     pdf_path.replace(".pdf", "_module_ports.json")

    result = process(pdf_path, hierarchy_path)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"\n=> Saved to: {out_path}")


if __name__ == "__main__":
    main()
