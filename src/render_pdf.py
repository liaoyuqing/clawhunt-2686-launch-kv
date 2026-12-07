"""CMYK print writer: trim box, bleed box, crop marks, fonts embedded."""

from __future__ import annotations

import pathlib

from reportlab.lib.colors import CMYKColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as rl_canvas

from .prims import Circle, Img, Line, Poly, Rect, Scene, Text
from . import pdfmeta

FONT_NAMES = {"regular": "ClawForgeSans", "bold": "ClawForgeSans-Bold"}
WEIGHT_ORDER = ("regular", "bold")  # fixed order: font subset tags must not depend on dict order
ANCHOR = {"left": 0.0, "center": 0.5, "right": 1.0}


def register_fonts(fonts: dict) -> None:
    for weight in WEIGHT_ORDER:
        name = FONT_NAMES[weight]
        if weight not in fonts:
            continue
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, str(fonts[weight])))


def _c(ink) -> CMYKColor:
    return CMYKColor(*ink.cmyk)


def _qr_vector(c, prim: Img, X, Y, sx: float, sy: float) -> None:
    """Draw the QR grid as CMYK squares - no raster image in the print file.

    The symbol is a two-colour flat graphic, so the print master carries it as
    geometry: 100 % K squares sized to the module grid.  A 1024 px RGB bitmap
    would force the RIP to resample and could pick up a colour cast.
    """
    n = len(prim.rows) + 2 * prim.quiet
    cw = prim.w * sx / n
    ch = prim.h * sy / n
    x0 = X(prim.x)
    y0 = Y(prim.y + prim.h)
    c.setFillColorCMYK(0, 0, 0, 1)
    for r, row in enumerate(prim.rows):
        y = y0 + (n - prim.quiet - r - 1) * ch
        for col, dark in enumerate(row):
            if dark:
                # 0.4 % overlap keeps adjacent squares from showing hairline seams.
                c.rect(x0 + (col + prim.quiet) * cw, y, cw * 1.004, ch * 1.004,
                       stroke=0, fill=1)


def render_pdf(scene: Scene, fonts: dict, path: str) -> pathlib.Path:
    register_fonts(fonts)
    f = scene.meta.get("format_spec", {})
    page_mm = f.get("page_mm", (scene.w / scene.dpi * 25.4, scene.h / scene.dpi * 25.4))
    trim_mm = f.get("trim_mm")
    bleed_mm = f.get("bleed_mm", 0.0)
    page_w, page_h = page_mm[0] / 25.4 * 72.0, page_mm[1] / 25.4 * 72.0
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)

    c = rl_canvas.Canvas(str(p), pagesize=(page_w, page_h), pageCompression=0)
    c.setTitle(f"ClawForge launch KV {scene.w}x{scene.h} px 300 dpi CMYK")
    c.setAuthor("ClawForge")
    c.setCreator("ClawForge build.py")
    c.setSubject("Member space platform launch key visual - print master")
    c.setFont(FONT_NAMES["regular"], 10)  # keep the page preamble off Helvetica

    sx = page_w / scene.w
    sy = page_h / scene.h

    def X(v: float) -> float:
        return v * sx

    def Y(v: float) -> float:
        return page_h - v * sy

    c.setLineCap(0)
    c.setLineJoin(1)

    for layer in scene.layers:
        for prim in layer.prims:
            if isinstance(prim, Rect):
                if prim.fill is not None:
                    c.setFillColor(_c(prim.fill))
                if prim.stroke is not None:
                    c.setStrokeColor(_c(prim.stroke))
                    c.setLineWidth(prim.sw * sx)
                c.rect(X(prim.x), Y(prim.y + prim.h), prim.w * sx, prim.h * sy,
                       stroke=1 if prim.stroke is not None else 0, fill=1 if prim.fill is not None else 0)
            elif isinstance(prim, Line):
                c.setStrokeColor(_c(prim.stroke))
                c.setLineWidth(max(prim.sw * sx, 0.15))
                c.line(X(prim.x1), Y(prim.y1), X(prim.x2), Y(prim.y2))
            elif isinstance(prim, Poly):
                path_obj = c.beginPath()
                path_obj.moveTo(X(prim.points[0][0]), Y(prim.points[0][1]))
                for px, py in prim.points[1:]:
                    path_obj.lineTo(X(px), Y(py))
                if prim.closed:
                    path_obj.close()
                if prim.fill is not None:
                    c.setFillColor(_c(prim.fill))
                if prim.stroke is not None:
                    c.setStrokeColor(_c(prim.stroke))
                    c.setLineWidth(max(prim.sw * sx, 0.15))
                c.drawPath(path_obj,
                           stroke=1 if prim.stroke is not None else 0,
                           fill=1 if prim.fill is not None else 0)
            elif isinstance(prim, Circle):
                if prim.fill is not None:
                    c.setFillColor(_c(prim.fill))
                if prim.stroke is not None:
                    c.setStrokeColor(_c(prim.stroke))
                    c.setLineWidth(max(prim.sw * sx, 0.15))
                c.circle(X(prim.cx), Y(prim.cy), prim.r * sx,
                         stroke=1 if prim.stroke is not None else 0,
                         fill=1 if prim.fill is not None else 0)
            elif isinstance(prim, Text):
                name = FONT_NAMES.get(prim.weight, FONT_NAMES["regular"])
                size = prim.size * sy
                cs = prim.tracking * sx
                width = pdfmetrics.stringWidth(prim.s, name, size) + cs * max(0, len(prim.s) - 1)
                x = X(prim.x) - width * ANCHOR.get(prim.anchor, 0.0)
                to = c.beginText(x, Y(prim.y))
                to.setFont(name, size)
                to.setFillColor(_c(prim.ink))
                if cs:
                    to.setCharSpace(cs)
                to.textOut(prim.s)
                c.drawText(to)
            elif isinstance(prim, Img):
                if prim.rows:
                    # The QR symbol is redrawn module by module: a print master
                    # must not carry a 1024 px DeviceRGB bitmap for a flat grid.
                    _qr_vector(c, prim, X, Y, sx, sy)
                else:
                    c.drawImage(str(prim.path), X(prim.x), Y(prim.y + prim.h),
                                prim.w * sx, prim.h * sy, mask=None)
            else:
                raise TypeError(f"unsupported primitive: {type(prim).__name__}")

    c.showPage()
    c.save()

    if trim_mm and bleed_mm:
        _boxes(p, (page_w, page_h), trim_mm, bleed_mm)
    return p


def _boxes(path, page, trim_mm, bleed_mm) -> None:
    """Add TrimBox / BleedBox / CropBox and drop reportlab's unused Helvetica.

    reportlab writes a page preamble that names its default base-14 font even
    when no glyph is drawn with it; a print master should declare embedded
    fonts only, so the preamble reference and the leftover resource go.
    """
    import re

    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import DecodedStreamObject, NameObject, RectangleObject

    w, h = page
    inset = bleed_mm / 25.4 * 72.0
    trim_w, trim_h = trim_mm[0] / 25.4 * 72.0, trim_mm[1] / 25.4 * 72.0
    tx, ty = (w - trim_w) / 2.0, (h - trim_h) / 2.0
    reader = PdfReader(str(path))
    writer = PdfWriter()
    for page_obj in reader.pages:
        content = page_obj.get_contents().get_data()
        stripped = re.sub(rb"/F1\s+[\d.]+\s+Tf", b"", content, count=1)
        if stripped != content:
            stream = DecodedStreamObject()
            stream.set_data(stripped)
            page_obj.replace_contents(stream)
            resources = page_obj.get("/Resources")
            resources = resources.get_object() if resources is not None else None
            font_dict = resources.get("/Font") if resources is not None else None
            font_dict = font_dict.get_object() if font_dict is not None else None
            if isinstance(font_dict, dict) and "/F1" in font_dict:
                del font_dict[NameObject("/F1")]
        page_obj.mediabox = RectangleObject((0, 0, w, h))
        page_obj.bleedbox = RectangleObject((0, 0, w, h))
        page_obj.cropbox = RectangleObject((0, 0, w, h))
        page_obj.trimbox = RectangleObject((tx, ty, tx + trim_w, ty + trim_h))
        writer.add_page(page_obj)
    writer.add_metadata({
        **pdfmeta.metadata(
            title=f"ClawForge launch KV print master {trim_mm[0]:g}x{trim_mm[1]:g} mm CMYK",
            subject=f"420x594 mm trim, {bleed_mm:g} mm bleed, {inset:.2f} pt bleed inset",
        ),
    })
    with open(path, "wb") as fh:
        writer.write(fh)
