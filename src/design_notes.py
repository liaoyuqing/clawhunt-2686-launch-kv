"""One-page A4 design note - the client-facing sheet the brief asks for.

The long-form rationale stays in ``docs/DESIGN-NOTES.md``; this module renders
the single printable page that ships with the four key visuals: the three
directions, why A was chosen, and the colour / type / size rules.
"""

from __future__ import annotations

import pathlib
import re

from reportlab.lib.colors import CMYKColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas as rl_canvas

from .render_pdf import FONT_NAMES, register_fonts
from . import pdfmeta

DIRECTIONS = (
    ("A 节点场（选定）",
     "以节点与连线为图形语言：右侧橙色核心代表平台，七条弧线向外分叉为细枝，节点由密到疏，暗示资源与会员网络仍在生长；深蓝满幅铺底，沙色承担信息，橙色只给核心与标题第二行，形成深底、沙字、橙点的三级层次。"),
    ("B 门与通道",
     "以门与通道为隐喻：六层门洞由外向内逐级提亮，尽头是一道橙色光缝，象征会员入口被推开的一刻；两侧光点是人流，十条地面透视线收进消失点，沙色纸面配海军蓝门体，气质更接近邀请函。"),
    ("C 轨道与环",
     "以轨道与环表达长期运营：三层断开的同心环对应资源、商机、服务，环上节点代表不同层级会员，橙色重弧标出本期上线的相位；外圈刻度与放射线让画面像一块仪表盘，强调平台能力可被度量、可被运营。"),
)

RATIONALE = ("选定 A：需求动词是连接、对接、服务，节点场是最直接的图形翻译；满幅场在横版只需右移、"
             "方版只需压扁，不必重画；橙色占比可控，缩略图与四色印刷都稳定。")
PALETTE = ("主色 #1F2A44（CMYK 90/78/40/45，总墨量 253%）、辅色 #E8DCC8（5/9/19/2）、"
           "强调色 #E4572E（0/66/85/4）；所有中间色由三墨两两混合，无 alpha、无渐变。")
TYPOGRAPHY = ("Noto Sans SC 400 / 700（SIL OFL 1.1，可商用）；标题 700、字距 -0.01 em，"
              "正文 400，页脚与行动号召 +0.06～0.10 em；PDF 以子集嵌入，不依赖收件方字体。")
SIZES = ("竖版 1080×1920、横版 1920×1080、方版 1080×1080；A2 成品 420×594 mm，出血 3 mm，"
         "页面 426×600 mm，300 dpi；标题槽位在 0.62–1.0 倍字号内收缩，基线不动。")

TOKEN = re.compile(r"[A-Za-z0-9#%./+\-–—]+|.", re.S)


def _wrap(text: str, font: str, size: float, width: float) -> list[str]:
    lines: list[str] = []
    line = ""
    for token in TOKEN.findall(text):
        trial = line + token
        if line and pdfmetrics.stringWidth(trial, font, size) > width:
            lines.append(line)
            line = token
        else:
            line = trial
    if line:
        lines.append(line)
    return lines


def _para(c, text: str, x: float, y: float, width: float, color,
          size: float = 9.0, leading: float = 13.6, font: str | None = None) -> float:
    font = font or FONT_NAMES["regular"]
    c.setFont(font, size)
    c.setFillColor(color)
    for line in _wrap(text, font, size, width):
        c.drawString(x, y, line)
        y -= leading
    return y


def _section(c, label: str, x: float, y: float, width: float, accent, text_ink) -> float:
    c.setFillColor(accent)
    c.rect(x, y + 3.2, 13, 1.6, stroke=0, fill=1)
    c.setFont(FONT_NAMES["bold"], 9.6)
    c.setFillColor(text_ink)
    c.drawString(x + 19, y, label)
    return y - 17


def build(path, fonts: dict, brand) -> pathlib.Path:
    register_fonts(fonts)
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    w, h = A4
    margin = 54.0
    inner = w - 2 * margin

    primary = CMYKColor(*brand.primary.cmyk)
    accent = CMYKColor(*brand.accent.cmyk)
    sand = CMYKColor(*brand.secondary.cmyk)
    muted = CMYKColor(0.72, 0.63, 0.42, 0.30)

    c = rl_canvas.Canvas(str(p), pagesize=A4, pageCompression=1, invariant=True)
    c.setTitle("会员空间平台 · 上线主视觉设计说明")
    c.setAuthor("ClawForge")
    c.setSubject("S4-BRAND-009 one-page design note: three directions, selected direction, colour / type / size")
    c.setCreator("ClawForge build.py")

    c.setFillColor(accent)
    c.rect(margin, h - 56, 46, 3.2, stroke=0, fill=1)
    eyebrow = c.beginText(margin, h - 74)
    eyebrow.setFont(FONT_NAMES["regular"], 7.4)
    eyebrow.setFillColor(muted)
    eyebrow.setCharSpace(1.5)
    eyebrow.textOut("S4-BRAND-009  ·  LAUNCH KEY VISUAL")
    eyebrow.setCharSpace(0)  # Tc is page state: reset it or every later line inherits it
    c.drawText(eyebrow)

    c.setFont(FONT_NAMES["bold"], 21)
    c.setFillColor(primary)
    c.drawString(margin, h - 110, "会员空间平台 · 上线主视觉设计说明")

    c.setFont(FONT_NAMES["regular"], 8.2)
    c.setFillColor(muted)
    c.drawString(margin, h - 130, "ClawForge  ·  2026.03.18  ·  单页 A4  ·  随四种规格 KV 与 A2 印前文件交付")

    c.setStrokeColor(CMYKColor(0.15, 0.12, 0.20, 0.08))
    c.setLineWidth(0.6)
    c.line(margin, h - 144, w - margin, h - 144)

    y = h - 172
    y = _section(c, "一 · 三个方向（竖版草图）", margin, y, inner, accent, primary)
    for name, body in DIRECTIONS:
        c.setFont(FONT_NAMES["bold"], 9.2)
        c.setFillColor(primary)
        c.drawString(margin, y, name)
        y -= 14.4
        y = _para(c, body, margin, y, inner, CMYKColor(0.25, 0.20, 0.12, 0.78), 9.0, 13.6)
        y -= 8

    y -= 2
    y = _section(c, "二 · 选定方向与理由", margin, y, inner, accent, primary)
    y = _para(c, RATIONALE, margin, y, inner, CMYKColor(0.25, 0.20, 0.12, 0.78), 9.0, 13.6)
    y -= 12

    y = _section(c, "三 · 配色、字体与尺寸", margin, y, inner, accent, primary)
    y = _para(c, PALETTE, margin, y, inner, CMYKColor(0.25, 0.20, 0.12, 0.78), 8.8, 13.2)
    y -= 4

    # three ink chips with their hex values, drawn from the same CMYK numbers as the artwork
    chips = (("主色", brand.primary), ("辅色", brand.secondary), ("强调色", brand.accent))
    chip_w, chip_h, gap = 46.0, 13.0, 22.0
    cx = margin
    for label, ink in chips:
        c.setFillColor(CMYKColor(*ink.cmyk))
        c.rect(cx, y - chip_h + 2, chip_w, chip_h, stroke=0, fill=1)
        c.setFont(FONT_NAMES["regular"], 6.4)
        c.setFillColor(muted)
        c.drawString(cx, y - chip_h - 8, f"{label} {ink.hex.upper()}")
        cx += chip_w + gap
    y -= 30

    y = _para(c, TYPOGRAPHY, margin, y, inner, CMYKColor(0.25, 0.20, 0.12, 0.78), 8.8, 13.2)
    y -= 4
    y = _para(c, SIZES, margin, y, inner, CMYKColor(0.25, 0.20, 0.12, 0.78), 8.8, 13.2)

    c.setStrokeColor(CMYKColor(0.15, 0.12, 0.20, 0.08))
    c.setLineWidth(0.6)
    c.line(margin, 58, w - margin, 58)
    c.setFont(FONT_NAMES["regular"], 7.2)
    c.setFillColor(muted)
    c.drawString(margin, 46, "ClawForge  ·  pid 2686  ·  长版说明见 docs/DESIGN-NOTES.md  ·  1 / 1")
    c.setFillColor(sand)
    c.rect(w - margin - 10, 43, 10, 10, stroke=0, fill=1)

    c.showPage()
    c.save()
    pdfmeta.stamp(
        p,
        title="会员空间平台 · 上线主视觉设计说明",
        subject="S4-BRAND-009 one-page design note: three directions, selected direction, colour / type / size",
    )
    return p
