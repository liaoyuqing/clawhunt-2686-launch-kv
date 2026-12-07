"""Raster writer - supersampled flat colour, no alpha in the delivered file."""

from __future__ import annotations

import pathlib

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .prims import Circle, Img, Line, Poly, Rect, Scene, Text

ANCHOR = {"left": 0.0, "center": 0.5, "right": 1.0}
WEIGHT_KEY = {"regular": "regular", "bold": "bold"}


class Rasterizer:
    def __init__(self, scene: Scene, fonts: dict, scale: float = 1.0, background=None):
        self.scene = scene
        self.scale = scale
        self.fonts = fonts
        self._faces: dict[tuple[str, float], ImageFont.FreeTypeFont] = {}
        w, h = int(round(scene.w * scale)), int(round(scene.h * scale))
        color = background if background is not None else scene.layers[0].prims[0].fill
        self.img = Image.new("RGB", (w, h), color.hex if color is not None else "#000000")
        self.draw = ImageDraw.Draw(self.img)
        self._widths: dict[str, float] = {}

    def face(self, weight: str, size: float) -> ImageFont.FreeTypeFont:
        key = (weight, round(size * 8) / 8)
        f = self._faces.get(key)
        if f is None:
            f = ImageFont.truetype(str(self.fonts[WEIGHT_KEY.get(weight, "regular")]),
                                   max(1, int(round(size * self.scale))))
            self._faces[key] = f
        return f

    def text_width(self, s: str, size: float, weight: str, tracking: float) -> float:
        key = f"{weight}|{size}|{tracking}|{s}"
        if key in self._widths:
            return self._widths[key]
        f = self.face(weight, size)
        total = sum(f.getlength(ch) for ch in s) + tracking * self.scale * max(0, len(s) - 1)
        self._widths[key] = total
        return total

    def draw_text(self, p: Text) -> None:
        f = self.face(p.weight, p.size)
        x, y = p.x * self.scale, p.y * self.scale
        total = self.text_width(p.s, p.size, p.weight, p.tracking)
        start = x - total * ANCHOR.get(p.anchor, 0.0)
        if not p.tracking:
            self.draw.text((start, y), p.s, font=f, fill=p.ink.hex, anchor="ls")
            return
        step = p.tracking * self.scale
        for ch in p.s:
            self.draw.text((start, y), ch, font=f, fill=p.ink.hex, anchor="ls")
            start += f.getlength(ch) + step

    def draw_prim(self, p) -> None:
        s = self.scale
        if isinstance(p, Rect):
            box = [p.x * s, p.y * s, (p.x + p.w) * s, (p.y + p.h) * s]
            if getattr(p, "radius", 0):
                self.draw.rounded_rectangle(box, radius=p.radius * s, fill=p.fill.hex if p.fill else None,
                                            outline=p.stroke.hex if p.stroke else None,
                                            width=max(1, int(round(p.sw * s))))
            else:
                self.draw.rectangle(box, fill=p.fill.hex if p.fill else None,
                                    outline=p.stroke.hex if p.stroke else None,
                                    width=max(1, int(round(p.sw * s))) if p.stroke else 0)
        elif isinstance(p, Line):
            self.draw.line([p.x1 * s, p.y1 * s, p.x2 * s, p.y2 * s], fill=p.stroke.hex,
                           width=max(1, int(round(p.sw * s))))
        elif isinstance(p, Poly):
            pts = [(x * s, y * s) for x, y in p.points]
            if p.closed:
                self.draw.polygon(pts, fill=p.fill.hex if p.fill else None,
                                  outline=p.stroke.hex if p.stroke else None)
            elif p.stroke is not None:
                self.draw.line(pts, fill=p.stroke.hex, width=max(1, int(round(p.sw * s))), joint="curve")
        elif isinstance(p, Circle):
            box = [(p.cx - p.r) * s, (p.cy - p.r) * s, (p.cx + p.r) * s, (p.cy + p.r) * s]
            self.draw.ellipse(box, fill=p.fill.hex if p.fill else None,
                              outline=p.stroke.hex if p.stroke else None,
                              width=max(1, int(round(p.sw * s))) if p.stroke else 0)
        elif isinstance(p, Text):
            self.draw_text(p)
        elif isinstance(p, Img):
            icon = Image.open(p.path).convert("RGB")
            icon = icon.resize((max(1, int(round(p.w * s))), max(1, int(round(p.h * s)))), Image.LANCZOS)
            self.img.paste(icon, (int(round(p.x * s)), int(round(p.y * s))))
        else:
            raise TypeError(f"unsupported primitive: {type(p).__name__}")

    def run(self, layers=None) -> Image.Image:
        for layer in self.scene.layers:
            if layers is not None and layer.lid not in layers:
                continue
            for prim in layer.prims:
                self.draw_prim(prim)
        if self.scale != 1.0:
            return self.img.resize((self.scene.w, self.scene.h), Image.LANCZOS)
        return self.img


def render_png(scene: Scene, fonts: dict, path: str, supersample: float = 2.0) -> pathlib.Path:
    img = Rasterizer(scene, fonts, scale=supersample).run() if supersample != 1.0 else \
        Rasterizer(scene, fonts, scale=1.0).run()
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    img.save(p, format="PNG", optimize=True)
    return p


def render_layer_bbox(scene: Scene, fonts: dict, lid: str) -> tuple[int, int, int, int] | None:
    """Ink box of one layer as (x, y, w, h), measured on real pixels."""
    plate = scene.layers[0].prims[0].fill
    r = Rasterizer(scene, fonts, scale=1.0, background=plate)
    for layer in scene.layers:
        if layer.lid == lid:
            for prim in layer.prims:
                r.draw_prim(prim)
    arr = np.asarray(r.img).astype(np.int16)
    bgc = np.array([int(plate.hex[i:i + 2], 16) for i in (1, 3, 5)], dtype=np.int16)
    mask = np.any(arr != bgc, axis=2)
    ys, xs = np.where(mask)
    if not len(xs):
        return None
    left, top = int(xs.min()), int(ys.min())
    return (left, top, int(xs.max()) + 1 - left, int(ys.max()) + 1 - top)