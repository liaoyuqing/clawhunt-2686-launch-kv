# 实测日志

全部命令在本机执行，日志原样保存在 `docs/checks/`。

## 环境

```text
Windows-10-10.0.26300-SP0
Python 3.11.9 (tags/v3.11.9:de54cf5, Apr  2 2024, 10:12:12) [MSC v.1938 64 bit (AMD64)]
pillow 11.0.0  reportlab 4.3.0  pypdf 6.1.1  qrcode 8.2  fonttools 4.55.8  numpy 2.4.6  pytest 8.4.2
```

## 安装

```bash
python -m pip install -r requirements.txt
```

上面列出的版本就是 `requirements.txt` 里钉住的版本。

## 字体（复现性）

两个字重的静态实例随仓库分发在 `fonts/`，构建直接从仓库读取，不落到系统字体；`fonts/OFL.txt` 是 SIL OFL 1.1 许可原文。`src/fonts.py` 先看 `NOTO_SC_FONT` / `NOTO_SC_DIR`，再找仓库 `fonts/`，最后才找系统字体目录；只有拿到可变字体时才会实例化到 `build/fonts/` 缓存。构建报告会打印每个字重的来源与 SHA-256：

| 文件 | 字节 | SHA-256 | 来源 |
| --- | --- | --- | --- |
| `fonts/NotoSansSC-Regular.ttf` | 10,596,424 | `9843469db469e85c90b689d374e39034dcb0863821e8ac5e59566b5e3fff8a32` | `repo` |
| `fonts/NotoSansSC-Bold.ttf` | 10,585,984 | `de8b54e578a49d2bd2a887689d5923a98bfcef3367548a02de58214d55124b3c` | `repo` |

复核方式（任意一台机器）：

```bash
python -c "import hashlib;print(hashlib.sha256(open('fonts/NotoSansSC-Regular.ttf','rb').read()).hexdigest())"
```

## 构建

```bash
python -m src.build --out deliverables
```

输出（`docs/checks/build-report.txt` 原文）：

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

`outside=none` 表示 7 个槽位在基础版与替换版里都没有越界；`hash_equal=True` 表示非替换图层的几何哈希一致。

## 构建确定性

同一棵树连续构建两次，`deliverables/` 下 31 个文件逐字节相同；证据是 `docs/checks/determinism.txt`（两次独立构建的 sha256 对照）与 `tests/test_reproducible_build.py`（连续构建两次，断言 7 个主产物 sha256 相同，并校验 Info 字典与字体资源）。

- 固定元数据：所有 PDF 写出后由 `src/pdfmeta.py` 统一重写 Info 字典，`/CreationDate` 与 `/ModDate` 同为 `D:20260101000000+08'00'`（`SOURCE_DATE_EPOCH` 未设置时的默认值），`/Producer` 固定为 `ClawForge build.py (ReportLab)`，`/Creator` 为 `ClawForge build.py`，`/Title`、`/Author`、`/Subject` 逐规格写死。
- 时间戳来源：优先读环境变量 `SOURCE_DATE_EPOCH`，按 UTC+8 换成年月日时分秒；未设置时用上面的默认常量。设置后同一 epoch 在任意机器得到同一日期串：

  ```powershell
  $env:SOURCE_DATE_EPOCH = '0'; python -m src.build --out build/repro
  ```

  得到 `D:19700101080000+08'00'`。
- 字体子集顺序：`src/render_pdf.py` 用 `WEIGHT_ORDER = ("regular", "bold")` 显式注册，不遍历 dict；页面先以 Regular 起笔，因此子集标签顺序固定为 Regular → Bold，两次构建的字体资源表完全一致。`pdfmeta.stamp()` 还会移除 reportlab 的空 Helvetica 前导，PDF 里不再出现未嵌入的 base-14 字体名。
- 位图：Pillow 写 PNG 不带时间块；四张主 PNG 由固定场景生成，A2 的二维码按模块画成矢量，不经过图像重采样。

## 测试

```bash
python -m pytest tests -q
```

输出（`docs/checks/pytest.txt` 原文）：

```text
..............................                                           [100%]
30 passed in 138.29s (0:02:18)
```

30 条里第 30 条是两次完整构建的逐字节比较，因此总时长主要由两次构建构成（单次构建约 65 s）；其余 29 条在 5 s 量级。

## 交付物核对

```bash
python tools/verify.py
```

输出节选（完整输出见 `docs/checks/verify.txt`，含 31 个文件的 sha256 前缀）：

```text
files in deliverables/: 31 (expected 31)
missing: none   unexpected: none

== raster sizes ==
launch-a2-swap.png       5031x7087 px  RGB
launch-a2.png            5031x7087 px  RGB
launch-vertical.png      1080x1920 px  RGB
...

== design-notes.pdf ==
pages               1
size on disk        83,150 B
page size           210.0 x 297.0 mm (A4 = 210.0 x 297.0)
direction paragraphs 99 / 86 / 92 chars

== launch-a2-print-cmyk.pdf ==
MediaBox            1207.56 x 1700.79 pt = 426.0 x 600.0 mm
TrimBox             1190.55 x 1683.78 pt = 420.0 x 594.0 mm
TrimBox inset       left 3.0 mm  bottom 3.0 mm
RGB fill ops        0
RGB stroke ops      0
CMYK fill ops       378
CMYK stroke ops     213
raster images       0 (pypdf)  0 (fitz)
font /F2+0    /AAAAAA+NotoSansSC-Bold            embedded=True
font /F3+0    /AAAAAA+NotoSansSC-Regular         embedded=True

== font provenance ==
font NotoSansSC-Regular.ttf   sha256=9843469d…8a32  10.60 MB  source=repo
font NotoSansSC-Bold.ttf      sha256=de8b54e5…4b3c  10.59 MB  source=repo

all checks passed
```

`docs/checks/verify.txt` 里还有逐槽位的像素实测表（56 行，全部 `inside=True`）。`verify.py` 有断言，任一属性不成立会以非零退出码结束。

## 用例清单

| # | 断言 | 对应用验收 |
| --- | --- | --- |
| 1 | 三个屏幕规格的 PNG 尺寸与需求逐像素一致 | 尺寸 |
| 2 | A2 为 300 dpi、426 × 600 mm 含 3 mm 出血，出血 35.43 px | 尺寸与出血 |
| 3 | 屏幕规格为 1080 × 1920 / 1920 × 1080 / 1080 × 1080 | 尺寸 |
| 4 | 每套场景都有 12 个命名图层 | 图层可编辑 |
| 5 | 替换前后非替换图层几何哈希相同 | 版式不变形 |
| 6 | 替换版标题收缩比落在 [0.60, 1.0) | 版式不变形 |
| 7 | 只有 5 个可替换图层的内容发生变化（逐层逐图元比较） | 独立可替换 |
| 8 | 7 个槽位在四种规格的基础版与替换版里都没有越界 | 版式不变形 |
| 9 | 每个规格的 SVG 都含 `layer-title` / `layer-date` / `layer-qr` / `layer-logo` | 独立图层 |
| 10 | SVG 里标题、行动号召是真实 `<text>`，不是轮廓化路径 | 可编辑 |
| 11 | PDF 的 MediaBox 426 × 600 mm、TrimBox 420 × 594 mm、内缩 3 mm | 印刷尺寸 |
| 12 | PDF 中 RGB 运算符为 0，CMYK 运算符存在 | 纯 CMYK |
| 13 | PDF 的每个字体都有 FontFile2/FontFile3 | 字体嵌入 |
| 14 | 背景矩形覆盖整页（含出血） | 出血满版 |
| 15 | 裁切与套准标记全部落在出血带内 | 印前标记 |
| 16 | 位图只出现在 `layer-qr` 图层 | 无照片、无地标 |
| 17 | 标题拼合为“会员空间平台正式上线”，副标题 ≤ 24 字，日期为 `YYYY.MM.DD`，行动号召为“扫码进入会员端” | 文案 |
| 18 | 基础版与替换版的二维码内容不同 | 二维码可替换 |
| 19 | 二维码模块数 ≥ 21，位图 1024 × 1024 | 二维码可扫 |
| 20 | 画面每个颜色都落在三种品牌墨的两两混合线上（容差 1.6/255） | 配色 |
| 21 | 所有墨色总墨量 ≤ 300% | 印前 |
| 22 | 文案中不出现外来品牌名 | 无真实品牌 |
| 23 | 仓库内没有 jpg / jpeg / heic / webp 照片资源 | 无真实人物 |
| 24 | 每个文本的墨迹盒都在画布内（不裁字） | 版式 |
| 25 | 三个草图文件都存在且互不相同 | 三方向草图 |
| 26 | 两份 A2 PDF 的图像 XObject 计数为 0（二维码为矢量，不再嵌位图） | 印刷安全 |
| 27 | A2 PDF 里出现 `0 0 0 1 k`，二维码模块为纯 K | 印刷安全 |
| 28 | `design-notes.pdf` 单页 A4，三方向说明各 60–100 字，正文可抽取 | 单页设计说明 |
| 29 | `deliverables/` 的 31 个文件与清单完全一致，无多无少 | 交付清单 |
| 30 | 连续构建两次，7 个主产物 sha256 全部相同，PDF Info 日期固定、字体顺序固定 | 可复现 |

## 已知取舍

- 屏幕 PNG 的二维码是品牌深蓝位图，A2 印前文件是纯 100% K 矢量方块：同一模块矩阵，两种输出介质下各自取最稳的印色。
- 没有在真实印机上打样，也没有做色彩仪读数；CMYK 数值是按总墨量与叠印关系给的印刷四色，若印厂有专色或纸张 ICC，需按印厂给的墨量曲线微调。
- 没有做多语种版本；`layer-subtitle` / `layer-footer` 已独立成层，换语种只需替换这两层与标题。
- 二维码指向的是示例深链，不是可访问的线上页面；正式上线时按客户最终链接重新生成并复测。
