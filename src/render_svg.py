"""SVG writer - the editable master. Every replaceable element is its own layer."""

from __future__ import annotations

import base64
import pathlib
from xml.sax.saxutils import escape, quoteattr

from .prims import Circle, Img, Line, Poly, Rect, Scene, Text

ANCHOR = {"left": "start", "center": "middle", "right": "end"}
WEIGHT = {"regular": 400, "bold": 700}
NS = ('xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
      'xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"')


def _n(v: float) -> str:
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return s if s not in ("", "-0") else "0"


def _paint(fill, stroke, sw: float) -> str:
    out = [f'fill="{fill.hex}"' if fill is not None else 'fill="none"']
    if stroke is not None:
        out.append(f'stroke="{stroke.hex}" stroke-width="{_n(sw)}' + '"')
    return " ".join(out)


def _img_href(path: str) -> str:
    p = pathlib.Path(path)
    mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
    data = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{data}"


def prim_svg(p) -> str:
    if isinstance(p, Rect):
        r = f' rx="{_n(p.radius)}"' if getattr(p, "radius", 0) else ""
        return (f'<rect x="{_n(p.x)}" y="{_n(p.y)}" width="{_n(p.w)}" height="{_n(p.h)}"'
                f"{r} {_paint(p.fill, p.stroke, p.sw)}/>")
    if isinstance(p, Line):
        return (f'<line x1="{_n(p.x1)}" y1="{_n(p.y1)}" x2="{_n(p.x2)}" y2="{_n(p.y2)}"'
                f' {_paint(None, p.stroke, p.sw)}/>')
    if isinstance(p, Poly):
        pts = " ".join(f"{_n(x)},{_n(y)}" for x, y in p.points)
        tag = "polygon" if p.closed else "polyline"
        return f'<{tag} points="{pts}" {_paint(p.fill, p.stroke, p.sw)}/>'
    if isinstance(p, Circle):
        return (f'<circle cx="{_n(p.cx)}" cy="{_n(p.cy)}" r="{_n(p.r)}" {_paint(p.fill, p.stroke, p.sw)}/>')
    if isinstance(p, Text):
        ls = f' letter-spacing="{_n(p.tracking)}"' if p.tracking else ""
        return (f'<text x="{_n(p.x)}" y="{_n(p.y)}" font-family="Noto Sans SC" '
                f'font-size="{_n(p.size)}" font-weight="{WEIGHT.get(p.weight, 400)}" '
                f'fill="{p.ink.hex}" text-anchor="{ANCHOR.get(p.anchor, "start")}"{ls}>'
                f"{escape(p.s)}</text>")
    if isinstance(p, Img):
        return (f'<image x="{_n(p.x)}" y="{_n(p.y)}" width="{_n(p.w)}" height="{_n(p.h)}" '
                f'preserveAspectRatio="none" xlink:href={quoteattr(_img_href(p.path))}/>')
    raise TypeError(f"unsupported primitive: {type(p).__name__}")


def render_svg(scene: Scene) -> str:
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           f'<svg {NS} width="{scene.w}" height="{scene.h}" '
           f'viewBox="0 0 {scene.w} {scene.h}" version="1.1">',
           f"  <title>{escape(scene.name)}</title>",
           f"  <desc>ClawForge launch KV - {scene.w}x{scene.h} px, editable layer groups.</desc>"]
    for layer in scene.layers:
        out.append(f'  <g id="{layer.lid}" inkscape:groupmode="layer" '
                   f'inkscape:label={quoteattr(layer.label)} data-label={quoteattr(layer.label)}>')
        for prim in layer.prims:
            out.append("    " + prim_svg(prim))
        out.append("  </g>")
    out.append("</svg>")
    return "\n".join(out) + "\n"


def write_svg(scene: Scene, path: str) -> pathlib.Path:
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(render_svg(scene), encoding="utf-8")
    return p

