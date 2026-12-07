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

上面列出的版本就是 `requirements.txt` 里钉住的版本，安装后无需额外字体包：构建时从系统字体取得 Noto Sans SC 可变字体并实例化 400 / 700。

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
```

`outside=none` 表示 7 个槽位在基础版与替换版里都没有越界；`hash_equal=True` 表示非替换图层的几何哈希一致。

## 测试

```bash
python -m pytest tests -q
```

输出（`docs/checks/pytest.txt` 原文）：

```text
.........................                                                [100%]
25 passed in 2.17s
```

同一套用例在冷缓存首次运行为 `25 passed in 3.85s`，差异只是字体实例化与图片解码的缓存。

## 交付物核对

```bash
python tools/verify.py
```

输出节选（完整输出见 `docs/checks/verify.txt`，含 30 个文件的 sha256 前缀）：

```text
== raster sizes ==
launch-a2-swap.png       5031x7087 px  RGB
launch-a2.png            5031x7087 px  RGB
launch-landscape-swap.png 1920x1080 px  RGB
launch-landscape.png     1920x1080 px  RGB
launch-square-swap.png   1080x1080 px  RGB
launch-square.png        1080x1080 px  RGB
launch-vertical-swap.png 1080x1920 px  RGB
launch-vertical.png      1080x1920 px  RGB
sketch-a.png             1080x1920 px  RGB
sketch-b.png             1080x1920 px  RGB
sketch-c.png             1080x1920 px  RGB

== launch-a2-print-cmyk.pdf ==
size on disk        173,359 B
MediaBox            1207.56 x 1700.79 pt = 426.0 x 600.0 mm
TrimBox             1190.55 x 1683.78 pt = 420.0 x 594.0 mm
TrimBox inset       left 3.0 mm  bottom 3.0 mm
RGB fill ops        0
RGB stroke ops      0
CMYK fill ops       448
CMYK stroke ops     253
font /F2+0    /AAAAAA+NotoSansSC-Bold            embedded=True
font /F3+0    /AAAAAA+NotoSansSC-Regular         embedded=True
```

`docs/checks/verify.txt` 里还有逐槽位的像素实测表（56 行，全部 `inside=True`）。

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

## 没有做的事

- 没有在真实印机上打样，也没有做色彩仪读数；CMYK 数值是按总墨量与叠印关系给的印刷四色，若印厂有专色或纸张 ICC，需按印厂给的墨量曲线微调。
- 没有做多语种版本；`layer-subtitle` / `layer-footer` 已独立成层，换语种只需替换这两层与标题。
- 二维码指向的是示例深链，不是可访问的线上页面；正式上线时按客户最终链接重新生成并复测。
