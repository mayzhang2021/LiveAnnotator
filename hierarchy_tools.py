# -*- coding: utf-8 -*-
"""
Page Hierarchy Management Tools

Functions for:
1. Auto-discovering module_block_page (pages with actual MODULE blocks)
2. Updating hierarchy with discovered pages
3. Loading/saving hierarchy JSON
"""
import pymupdf
import json
import sys
import io

if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')


def load_hierarchy(hierarchy_path):
    """Load page_hierarchy.json"""
    with open(hierarchy_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_hierarchy(hierarchy, hierarchy_path):
    """Save hierarchy to page_hierarchy.json"""
    with open(hierarchy_path, 'w', encoding='utf-8') as f:
        json.dump(hierarchy, f, indent=2, ensure_ascii=False)


def find_actual_module_pages(pdf_path, hierarchy):
    """
    Auto-discover actual PDF pages where MODULE blocks are placed.
    
    Strategy:
    1. Search all pages for pages containing module name text
    2. Exclude pages referenced in hierarchy (second-level attributes)
    3. Result = actual module block placement pages
    
    Args:
        pdf_path: Path to PDF file
        hierarchy: Loaded hierarchy dict
    
    Returns:
        {mod_name: [pdf_page, ...], ...}
    """
    doc = pymupdf.open(pdf_path)
    result = {}
    
    for mod_name, mod_info in hierarchy.items():
        # Step 1: Find all pages containing this module name
        pages_with_text = set()
        for pn in range(doc.page_count):
            pdf_page = pn + 1
            page = doc.load_page(pn)
            text = page.get_text()
            if mod_name.upper() in text.upper():
                pages_with_text.add(pdf_page)
        
        # Step 2: Collect all pages referenced in hierarchy (to exclude)
        hierarchy_pages = set()
        for key, value in mod_info.items():
            if isinstance(value, int):
                hierarchy_pages.add(value)
            elif isinstance(value, list) and all(isinstance(v, int) for v in value):
                hierarchy_pages.update(value)
        
        # Step 3: Calculate actual module block pages
        actual_pages = pages_with_text - hierarchy_pages
        if actual_pages:
            result[mod_name] = sorted(list(actual_pages))
    
    doc.close()
    return result


def update_hierarchy_with_module_block_pages(hierarchy, module_block_pages):
    """
    Update hierarchy with auto-discovered module_block_page values.
    
    Adds 'module_block_page' field to:
    - Module level (e.g., nezha_module.module_block_page)
    - Instance level (e.g., nezha_module.instances[0].module_block_page)
    
    Args:
        hierarchy: Loaded hierarchy dict
        module_block_pages: Dict from find_actual_module_pages()
    
    Returns:
        Updated hierarchy
    """
    for mod_name, pages in module_block_pages.items():
        if mod_name not in hierarchy:
            continue
        
        mod_info = hierarchy[mod_name]
        
        # Add to module level
        if len(pages) == 1:
            mod_info['module_block_page'] = pages[0]
        else:
            mod_info['module_block_pages'] = pages
        
        # Add to each instance
        if 'instances' in mod_info:
            for instance in mod_info['instances']:
                if len(pages) == 1:
                    instance['module_block_page'] = pages[0]
                else:
                    instance['module_block_pages'] = pages
    
    return hierarchy


def verify_module_block_pages(pdf_path, hierarchy):
    """
    Verify that discovered module_block_page values match expected block counts.
    
    Args:
        pdf_path: Path to PDF file
        hierarchy: Hierarchy with module_block_page already set
    
    Returns:
        {mod_name: None} if verified, prints results
    """
    doc = pymupdf.open(pdf_path)
    
    print("="*80)
    print("VERIFICATION: Module block page discovery")
    print("="*80)
    
    for mod_name, mod_info in sorted(hierarchy.items()):
        print(f"\n{mod_name.upper()}:")
        
        # Get module block page(s)
        pages = []
        if 'module_block_page' in mod_info:
            pages = [mod_info['module_block_page']]
        elif 'module_block_pages' in mod_info:
            pages = mod_info['module_block_pages']
        
        if not pages:
            print(f"  WARNING: No module_block_page found")
            continue
        
        # Count module blocks on these pages
        total_blocks = 0
        for pdf_page in pages:
            page = doc.load_page(pdf_page - 1)
            words = page.get_text("words")
            # Count "MODULE" blocks with this module's name
            module_count = sum(1 for w in words 
                             if "MODULE" in w[4].upper() 
                             and mod_name.upper().replace("_MODULE", "") in w[4].upper())
            total_blocks += module_count
            print(f"  Page {pdf_page}: {module_count} module blocks")
        
        expected = mod_info.get('instance_count', 0)
        status = "✓ OK" if total_blocks == expected else "⚠ MISMATCH"
        print(f"  Total: {total_blocks} blocks (expected: {expected}) {status}")
    
    doc.close()
    print(f"\n{'='*80}\n")


def main():
    """Main workflow: discover and update hierarchy"""
    pdf_path = "6656153a.pdf"
    hierarchy_path = "page_hierarchy.json"
    
    # Load hierarchy
    print("Loading hierarchy...")
    hierarchy = load_hierarchy(hierarchy_path)
    
    # Auto-discover module block pages
    print("Auto-discovering module block pages...\n")
    module_block_pages = find_actual_module_pages(pdf_path, hierarchy)
    
    for mod_name, pages in sorted(module_block_pages.items()):
        print(f"  {mod_name}: {pages}")
    
    # Update hierarchy
    print("\nUpdating hierarchy...")
    hierarchy = update_hierarchy_with_module_block_pages(hierarchy, module_block_pages)
    
    # Save updated hierarchy
    print("Saving updated hierarchy...")
    save_hierarchy(hierarchy, hierarchy_path)
    
    # Verify
    verify_module_block_pages(pdf_path, hierarchy)
    
    print("DONE! page_hierarchy.json updated successfully!")


if __name__ == "__main__":
    main()
