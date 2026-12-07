# 会员空间平台 · 上线主视觉 KV 与主海报

订单 S4-BRAND-009。一套主视觉，四种规格：竖版、横版、方版与 A2 印刷版；标题、日期、二维码、标识为独立可替换图层；画面不含真实人物、真实地标与任何真实品牌名。

主视觉方向为 **A 节点场**：深海军蓝底上的节点与连线场，圆心为暖橙高光，隐喻“连接资源、对接商机、服务会员”。另外两个方向（B 门/通道、C 轨道/环）以竖版草图形式提交，作为选型对照。三方向说明、选型理由与配色/字体/尺寸要点另有单页 A4 版：`deliverables/pdf/design-notes.pdf`；长版见 [docs/DESIGN-NOTES.md](docs/DESIGN-NOTES.md)。

## 交付物

| 文件 | 规格 | 用途 |
| --- | --- | --- |
| `deliverables/png/launch-vertical.png` | 1080 × 1920 px | 竖版主 KV，公众号/朋友圈/站内开屏 |
| `deliverables/png/launch-landscape.png` | 1920 × 1080 px | 横版，官网 banner、发布会大屏 |
| `deliverables/png/launch-square.png` | 1080 × 1080 px | 方版，信息流/社群卡片 |
| `deliverables/png/launch-a2.png` | 5031 × 7087 px（426 × 600 mm @300 dpi，含 3 mm 出血） | A2 印刷版像素预览 |
| `deliverables/pdf/launch-a2-print-cmyk.pdf` | MediaBox 426 × 600 mm，TrimBox 420 × 594 mm | 印厂文件，纯 CMYK、字体全嵌入、无位图 |
| `deliverables/pdf/design-notes.pdf` | 单页 A4（210 × 297 mm） | 设计说明：三方向各 1 段 + 选定理由 + 配色/字体/尺寸 |
| `deliverables/previews/swap-compare-*.png` | 四种规格 | 图层替换前后对比图 |
| `deliverables/svg/launch-*.svg` | 四种规格 × 基础/替换 | 可编辑矢量源，图层命名保留 |
| `deliverables/png/sketch-a.png` `sketch-b.png` `sketch-c.png` | 1080 × 1920 px | 三方向竖版草图 |
| `deliverables/checks/measurements.json` | JSON | 每个可替换图层槽位的像素实测 |
| `deliverables/checks/build-report.txt` | 文本 | 一次构建的完整输出（含字体 SHA-256 与来源） |

## 环境与依赖

- Python 3.11（实测 3.11.9），无需 Node、浏览器或设计软件。
- `python -m pip install -r requirements.txt`：pillow 11.0.0、reportlab 4.3.0、pypdf 6.1.1、qrcode 8.2、fonttools 4.55.8、pytest 8.4.2、numpy 2.4.6。
- 字体：Noto Sans SC（SIL Open Font License 1.1），可商用开源的简体中文无衬线体。两个字重的静态实例随仓库放在 `fonts/`（含 `fonts/OFL.txt`），构建直接读取，不依赖本机安装；SHA-256 见 `docs/CHECKS.md`。若只有可变字体，脚本会从环境变量 `NOTO_SC_FONT` / `NOTO_SC_DIR`、仓库 `fonts/`、系统字体目录依次查找并实例化 400 / 700，缓存到 `build/fonts/` 复用。

## 构建

```bash
python -m src.build --out deliverables
```

实测输出（节选，Windows 10 / Python 3.11.9）：

```text
ClawForge pid 2686 build report

vertical   1080x1920 px  layers=12  prims=526  png=launch-vertical.png  243 kB
landscape  1920x1080 px  layers=12  prims=555  png=launch-landscape.png  236 kB
square     1080x1080 px  layers=12  prims=375  png=launch-square.png  195 kB
a2         5031x7087 px  layers=12  prims=489  png=launch-a2.png  756 kB
sketch-a   1080x1920 px  layers=12  prims=526  png=sketch-a.png  243 kB
sketch-b   1080x1920 px  layers=12  prims=56  png=sketch-b.png  160 kB
sketch-c   1080x1920 px  layers=12  prims=170  png=sketch-c.png  234 kB
vertical: slots_base=7 slots_swap=7 outside=none hash_equal=True title_ratio=0.7504
landscape: slots_base=7 slots_swap=7 outside=none hash_equal=True title_ratio=0.6165
square: slots_base=7 slots_swap=7 outside=none hash_equal=True title_ratio=0.8216
a2: slots_base=7 slots_swap=7 outside=none hash_equal=True title_ratio=0.7972

design-notes.pdf  1 page A4  81.2 kB  bytes=83150
font NotoSansSC-Regular.ttf   sha256=9843469d…8a32  10.60 MB  source=repo
font NotoSansSC-Bold.ttf      sha256=de8b54e5…4b3c  10.59 MB  source=repo
```

构建是逐字节确定性的：同一份 `config/` 连续两次构建，`deliverables/` 的 31 个文件 sha256 全同。PDF 的 Info 字典写死为 `D:20260101000000+08'00'`（可用 `SOURCE_DATE_EPOCH` 覆盖），字体按 Regular → Bold 固定顺序子集化。证据见 [docs/checks/determinism.txt](docs/checks/determinism.txt)。

## 测试

```bash
python -m pytest tests -q
```

实测：`30 passed in 138.29s`（第 30 条连续构建两次并逐字节比较，占掉两次构建的时间；其余 29 条在 5 s 量级。完整输出见 [docs/checks/pytest.txt](docs/checks/pytest.txt) 与 [docs/CHECKS.md](docs/CHECKS.md)）。测试覆盖四个规格的像素尺寸、A2 的 300 dpi 与 3 mm 出血换算、PDF 的 MediaBox/TrimBox、纯 CMYK 与字体嵌入、A2 PDF 无任何位图（二维码为 100% K 矢量方块）、单页 A4 设计说明、12 个图层是否齐全、替换后非替换图层几何哈希是否不变、标题自动适配、槽位实测是否越界、文案硬性规则、二维码有效性、配色是否只由三种品牌墨混合而成、总墨量是否 ≤ 300%、是否出现外来品牌名、是否夹带照片资源。

## 目录结构

```text
config/            品牌色与 CMYK、文案（基础版/替换版）、二维码内容
src/brand.py       Ink / Brand / Copy 数据模型，墨量校验
src/prims.py       图元与场景（Rect / Line / Poly / Circle / Text / Img，Layer，Scene）
src/field.py       三个方向的主图形生成器（节点场 / 门廊 / 轨道）
src/layout.py      四种规格 + 三个草图的版式，命名图层，可替换槽位，标题自动适配
src/render_svg.py  矢量源输出，一个图层一个 <g id="layer-*">
src/render_png.py  Pillow 光栅化，屏幕版 2 倍超采样后 LANCZOS 缩回
src/render_pdf.py  reportlab 纯 CMYK 输出，pypdf 补 TrimBox，清洗未用字体
src/pdfmeta.py     固定 PDF 元数据与日期，保证两次构建逐字节相同
src/qr.py          二维码生成（PNG 供屏幕，模块矩阵供印前矢量绘制）
src/design_notes.py 单页 A4 设计说明 PDF
src/build.py       一次构建全部产物与实测报告
tests/             30 条验收用例（含两次构建逐字节比较）
docs/              设计说明、印前规格、替换证明、实测日志
fonts/             Noto Sans SC Regular/Bold 静态实例 + OFL.txt
deliverables/      31 个已构建产物（随仓库提交，便于直接取用）
```

## 可替换图层与替换方式

12 个图层按绘制顺序命名，SVG 中每个图层是一个 `id` 稳定的 `<g>`，可被 Illustrator / Figma / Inkscape 识别为图层：

`layer-background` `layer-graphic` `layer-rules` `layer-logo` `layer-eyebrow` `layer-title` `layer-subtitle` `layer-cta` `layer-date` `layer-qr` `layer-footer` `layer-print-marks`

其中 5 个是需求指定的可替换图层：`layer-title`、`layer-date`、`layer-qr`、`layer-logo`、`layer-cta`。每个图层有固定槽位（`layout.SLOT_LAYERS`），替换只改内容不动坐标：

1. **改文案**：编辑 `config/content.json` 后重新构建，或直接在 SVG 里改 `<text>` 的文字。标题最长两行，自动适配会在 0.62–1.0 倍名义字号之间收缩，基线保持不动。
2. **换标识**：`layer-logo` 的图形与字标在同一图层内，替换为等尺寸矢量即可；槽位按 1.30 倍标识宽 + 字标宽预留。
3. **换二维码**：`layer-qr` 内的位图是真实可扫的二维码，替换为同尺寸 PNG 后保留原有沙色底板与角标。
4. **换日期**：`layer-date` 是独立文本，基线固定在版式网格上；示例值为 `YYYY.MM.DD`，交付时按上线日替换。

`deliverables/previews/swap-compare-*.png` 是同一版式在替换前后的并排对比；替换版刻意使用更长的标题（两行合计 14 字）与不同二维码内容，用来证明版式不因内容变化而位移。`docs/SWAP-PROOF.md` 记录几何哈希与逐槽位像素实测。

## 印刷

见 [docs/PRINT-SPEC.md](docs/PRINT-SPEC.md)：成品 420 × 594 mm，出血 3 mm，页面 426 × 600 mm；纯 CMYK，总墨量 ≤ 300%；四角裁切标记与四边中点套准标记位于出血区内；字体全部以子集嵌入。

## 验收对照

| 需求 | 交付 | 证据 |
| --- | --- | --- |
| 3 个不同方向的竖版草图，各附 1 段设计说明 | `deliverables/png/sketch-a/b/c.png` + 单页设计说明 | `deliverables/pdf/design-notes.pdf`、`docs/DESIGN-NOTES.md` |
| 选定方向完成竖版、横版、方版、A2 印刷版，尺寸与出血符合 | `launch-vertical/landscape/square/a2` + 印厂 PDF | `docs/PRINT-SPEC.md`、`tests/test_delivery.py` 尺寸用例 |
| 标题/日期/二维码/标识为独立可替换图层，替换后版式不变形，附前后对比 | 5 个可替换图层 + 4 张对比图 | `docs/SWAP-PROOF.md`、`deliverables/checks/measurements.json` |
| 不含真实人物照片、真实地标、真实品牌名 | 全部为几何图形与排印，无照片资源 | `tests/test_delivery.py` 中资源与品牌名用例 |

## 许可与来源

- 代码：MIT。
- 图形元素：本单原创，全部由 `src/field.py` 的几何构造生成，不含第三方素材、照片或图标库。
- 字体：Noto Sans SC，SIL OFL 1.1，可商用；`fonts/` 随仓库提供 400/700 两个静态实例与许可原文，构建直接读取。
- 二维码：由 `qrcode` 生成，内容为真实可扫的深链文本（示例指向会员端入口），替换时按最终链接重新生成。
