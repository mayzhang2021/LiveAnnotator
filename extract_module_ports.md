# extract_module_ports.py — 技术文档

## 概述

从 PDF 原理图和 Cadence DCFX 网表中提取模块端口映射关系，输出两个 JSON 文件：

| 文件 | 内容 |
|---|---|
| `*_module_ports_pdf.json` | 端口名 → PDF inside-signal（PDF 原始信号） |
| `*_module_ports_dcfx.json` | 端口名 → PHYS_NET（DCFX 物理网络名） |

---

## 命令行使用方式

```bash
# 建立页面层级（只需运行一次）
python extract_module_ports.py --build <schematic.pdf> [hierarchy.json]

# 推荐方式：同时生成 PDF 和 DCFX 两个文件
python extract_module_ports.py --ports <schematic.pdf> <hierarchy.json> [--dcfx <design.dcf.dcfx>]

# 单独生成 PDF 端口文件
python extract_module_ports.py --pdf-ports <schematic.pdf> <hierarchy.json> [output.json]

# 单独生成 DCFX 端口文件
python extract_module_ports.py --dcfx-ports <design.dcf.dcfx> [pdf_ports.json] [output.json]
```

---

## 两种生成模式

### Mode A — 仅 PDF（不提供 `--dcfx`）

```
PDF schematic
      │
      ▼
  [Step 1]  定位模块 block 所在 PDF 页面
            依据 page_hierarchy.json → module_block_pages
      │
      ▼
  [Step 2]  提取每个 block 的端口名和 inside-signal
            识别 block 边框 → 扫描左右两侧文字
      │
      ▼
  输出① *_module_ports_pdf.json
         {module: {suffix: {port: inside_signal}}}

  输出② *_module_ports_dcfx.json
         与 pdf.json 结构相同，但所有 signal 值 = ""
         （空框架，等待日后填入 DCFX 信号）
```

**适用场景**：还没有 DCFX 文件，或只需要查 PDF 中的引脚连接关系。

---

### Mode B — PDF 框架 + DCFX 信号（提供 `--dcfx`）

```
PDF schematic              Cadence DCFX (.dcf.dcfx)
      │                              │
      ▼                              ▼
  [PDF Step 1~2]             [DCFX Step 1]
  提取端口名列表              建立 inst_map
  → port whitelist            {inst_key → [module, suffix]}
      │                              │
      └──────────────┬───────────────┘
                     ▼
          [DCFX Step 2.5]  扫描模块级 alias（单 @）
                            同一 Net object 上出现多个 port 名时：
                            ┌─ DCFX内部名 ∉ PDF whitelist
                            │  → port_remap: {dcfx_name → pdf_name}
                            └─ 多个名字都在 PDF whitelist
                               → port_synonyms: {pdf_name → {siblings}}
                     ▼
          [DCFX Step 3]  扫描顶层 Net 对象（实例级 alias，含 @@）
                          alias 格式: @@<inst_key>:<port>\\<mod>
                          ├─ inst_map 匹配 suffix
                          ├─ port_remap 翻译 DCFX内部名 → PDF名
                          ├─ whitelist 过滤无关端口
                          └─ PHYS_NET == "GND" → 值强制为 ""
                          → result: {module: {suffix: {port: PHYS_NET}}}
                     ▼
          [DCFX Step 6]  以 PDF port list 为模板合并
                          port key  ← _pdf.json（权威，定义端口是否存在）
                          port value ← DCFX PHYS_NET
                          规则：
                            _is_pwr_gnd_port(port) → ""
                            DCFX 有值                → 用 DCFX 值
                            DCFX 无映射              → ""
                          （PDF inside-signal 永远不作为 fallback）
                     ▼
          [DCFX Step 6.5]  synonym 传播
                            port A 为空 && A 的 synonym B 有值
                            → A = B 的值
                     ▼
          输出 *_module_ports_dcfx.json
               {module: {suffix: {port: PHYS_NET}}}
```

**适用场景**：有完整的 DCFX 网表，需要精确的物理网络名用于信号路由/调试。

---

## 关键设计原则

| 原则 | 说明 |
|---|---|
| **Port key 来自 PDF** | 端口命名以 PDF 为准（用户可见命名），DCFX 内部名仅作翻译用 |
| **Signal 值来自 DCFX** | 物理连接以 DCFX 为准，PDF inside-signal 不参与 Mode B 的值填充 |
| **port_remap** | DCFX 与 PDF 对同一引脚命名不同时，通过同 Net 上的模块级 alias 自动建立映射 |
| **port_synonyms** | 模块内部多个引脚接同一 Net 时，任一引脚有值即可传播给其他引脚 |
| **pageN_ 前缀剥离** | Cadence 工具自动添加的页面前缀（如 `page1_`），非用户命名，解析时自动去掉 |
| **GND 过滤** | PHYS_NET 严格等于 `"GND"` 的端口无路由意义，强制置空 |
| **电源地端口过滤** | `_is_pwr_gnd_port()` 检测端口名中的电源/地关键字，仪器前缀保护 |

---

## 输出 JSON 结构

```json
{
  "mario_module": {
    "instance_count": 8,
    "module_block_pages": [39],
    "instances": {
      "_S1": {
        "HSD_ADDR":      "HSD32_20_IO74",
        "HSD_GND_0_15":  "",
        "APU_F_VIN":     "APU32_20_FH76",
        "DUT_+24V":      ""
      },
      "_S2": { "..." : "..." }
    }
  },
  "nezha_module": { "..." : "..." }
}
```

- 空字符串 `""` 表示该端口无有效信号（电源/地端口，或 DCFX 中无连线）
- 端口顺序与 PDF block 中的顺序一致

---

## 文件依赖关系

```
page_hierarchy.json          (--build 生成，或手工维护)
        │
        ├──── --ports / --pdf-ports
        │              │
        │         <schematic.pdf>
        │              │
        │              ▼
        │     *_module_ports_pdf.json
        │              │
        └──── --ports / --dcfx-ports (Mode B)
                       │
                  <design.dcf.dcfx>
                       │
                       ▼
             *_module_ports_dcfx.json
```
