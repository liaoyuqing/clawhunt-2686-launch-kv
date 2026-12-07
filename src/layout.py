"""Page compositions for the four deliverables and the three sketch directions.

All geometry is written in ``u`` units - one unit is one percent of the short
side of the page - so the same composition scales from a phone screen to an A2
sheet without re-drawing.  Each format owns four fixed groups of numbers:
text slots (reserved boxes), baselines, the artwork box and the QR block.
Copy is injected afterwards, which is why swapping a title can never move the
rest of the layout.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Iterable, Mapping

from .brand import Brand, Copy, Ink
from .field import node_field, orbit_field, portal_field
from .metrics import TextMetrics
from .prims import Circle, Img, Layer, Line, Poly, Rect, Scene, Slot, Text

if TYPE_CHECKING:
    from .qr import QrArt

REGISTRATION = Ink("registration", (0, 0, 0), (1.0, 1.0, 1.0, 1.0))

LAYERS: tuple[tuple[str, str], ...] = (
    ("layer-background", "Background"),
    ("layer-graphic", "Artwork / node field"),
    ("layer-rules", "Rules and ticks"),
    ("layer-logo", "Logo mark and wordmark (replaceable)"),
    ("layer-eyebrow", "Eyebrow label"),
    ("layer-title", "Title (replaceable)"),
    ("layer-subtitle", "Subtitle (replaceable)"),
    ("layer-cta", "Call to action (replaceable)"),
    ("layer-date", "Launch date (replaceable)"),
    ("layer-qr", "QR entry (replaceable)"),
    ("layer-footer", "Footer"),
    ("layer-print-marks", "Printer marks (A2 only)"),
)

SWAP_LAYERS = ("layer-logo", "layer-title", "layer-date", "layer-qr", "layer-cta")
SLOT_LAYERS = {"layer-logo": "logo", "layer-title": "title", "layer-subtitle": "subtitle",
               "layer-date": "date", "layer-qr": "qr", "layer-cta": "cta", "layer-footer": "footer"}


@dataclass(frozen=True)
class Format:
    key: str
    label: str
    w: int
    h: int
    dpi: int
    u: float
    page_mm: tuple[float, float] | None = None
    trim_mm: tuple[float, float] | None = None
    bleed_mm: float = 0.0

    @property
    def bleed_px(self) -> float:
        return self.bleed_mm / 25.4 * self.dpi if self.bleed_mm else 0.0

    @property
    def mm_per_px(self) -> float:
        return 25.4 / self.dpi


def _fmt(key: str, label: str, w: int, h: int, dpi: int, **kw) -> Format:
    return Format(key, label, w, h, dpi, min(w, h) / 100.0, **kw)


A2_PX = (round(426 / 25.4 * 300), round(600 / 25.4 * 300))

FORMATS: dict[str, Format] = {
    "vertical": _fmt("vertical", "Vertical KV 1080x1920", 1080, 1920, 96),
    "landscape": _fmt("landscape", "Landscape KV 1920x1080", 1920, 1080, 96),
    "square": _fmt("square", "Square KV 1080x1080", 1080, 1080, 96),
    "a2": _fmt("a2", "A2 print 420x594 mm + 3 mm bleed", A2_PX[0], A2_PX[1], 300,
               page_mm=(426.0, 600.0), trim_mm=(420.0, 594.0), bleed_mm=3.0),
}


class Composition:
    """Builds one scene: layers of primitives plus the named slots they respect."""

    def __init__(self, fmt: Format, brand: Brand, copy: Copy, metrics: TextMetrics):
        self.f = fmt
        self.brand = brand
        self.copy = copy
        self.metrics = metrics
        self.u = fmt.u
        self.layers: dict[str, list] = {lid: [] for lid, _ in LAYERS}
        self.slots: dict[str, Slot] = {}
        self.meta: dict = {"format": fmt.key, "fit": {}}

    # -- helpers ---------------------------------------------------------
    def px(self, v: float) -> float:
        return v * self.u

    def ink(self, ink: Ink, t: float = 1.0) -> Ink:
        return ink if t >= 1.0 else ink.over(self.brand.bg, t) if ink is not self.brand.bg else ink

    def text(self, layer: str, s: str, x: float, y: float, size: float, ink: Ink,
             weight: str = "regular", anchor: str = "left", tracking_em: float = 0.0) -> None:
        size_px = self.px(size)
        self.layers[layer].append(Text(s, self.px(x), self.px(y), size_px, ink, weight, anchor,
                                       tracking_em * size_px))

    def slot(self, name: str, x: float, y: float, w: float, h: float) -> None:
        self.slots[name] = Slot(self.px(x), self.px(y), self.px(w), self.px(h))

    # -- shared blocks ---------------------------------------------------
    def logo(self, x: float, y: float, size: float, accent_variant: bool = False,
             ink: Ink | None = None) -> None:
        """Node cluster mark plus wordmark, one replaceable layer."""
        s = self.px(size)
        cx, cy = self.px(x) + s / 2, self.px(y) + s / 2
        r = s * 0.20
        gold = ink or self.brand.secondary
        for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
            px, py = cx + dx * s * 0.34, cy + dy * s * 0.34
            self.layers["layer-logo"].append(Line(cx + dx * s * 0.16, cy + dy * s * 0.16, px, py, gold, s * 0.075))
            self.layers["layer-logo"].append(Circle(px, py, r, fill=gold))
        if accent_variant:
            self.layers["layer-logo"].append(Circle(cx, cy, s * 0.20, stroke=self.brand.accent, sw=s * 0.10))
            self.layers["layer-logo"].append(Circle(cx, cy, s * 0.075, fill=self.brand.accent))
        else:
            self.layers["layer-logo"].append(Circle(cx, cy, s * 0.155, fill=self.brand.accent))
        self.text("layer-logo", self.copy.logo_text, x + size * 1.30, y + size * 0.80,
                  size * 0.60, gold, "bold", "left", 0.03)
        text_w = self.metrics.width(self.copy.logo_text, self.px(size * 0.60), "bold",
                                     self.px(size * 0.03)) / self.u
        self.slot("logo", x - 0.06 * size, y - 0.06 * size,
                  size * 1.30 + text_w + 0.30 * size, size * 1.12)

    def qr_block(self, x: float, y: float, size: float, art: "QrArt | None") -> None:
        s = self.px(size)
        left, top = self.px(x), self.px(y)
        self.layers["layer-qr"].append(Rect(left, top, s, s, fill=self.brand.secondary))
        self.layers["layer-qr"].append(Rect(left + s * 0.045, top + s * 0.045, s * 0.91, s * 0.91,
                                             stroke=self.brand.primary, sw=s * 0.011))
        if art is not None:
            inset = s * 0.105
            self.layers["layer-qr"].append(Img(art.path, left + inset, top + inset, s - 2 * inset,
                                               s - 2 * inset, rows=art.rows, quiet=art.quiet))
        out = s * 0.05
        arm, w = s * 0.20, s * 0.022
        for sx, sy, ax, ay in ((0, 0, 1, 1), (1, 0, -1, 1), (0, 1, 1, -1), (1, 1, -1, -1)):
            px = left + sx * s + (-out if sx == 0 else out)
            py = top + sy * s + (-out if sy == 0 else out)
            self.layers["layer-qr"].append(Line(px, py, px + ax * arm, py, self.brand.accent, w))
            self.layers["layer-qr"].append(Line(px, py, px, py + ay * arm, self.brand.accent, w))
        self.slot("qr", x - 0.065 * size, y - 0.065 * size, size * 1.13, size * 1.13)

    def horizon(self, y: float, x0: float, x1: float, ticks: int = 22, accent_from: float = 0.83) -> None:
        u = self.u
        base = self.brand.secondary.over(self.brand.bg, 0.26)
        self.layers["layer-rules"].append(Line(self.px(x0), self.px(y), self.px(x1), self.px(y), base, u * 0.09))
        step = (x1 - x0) / ticks
        for i in range(ticks + 1):
            tx = x0 + step * i
            self.layers["layer-rules"].append(Line(self.px(tx), self.px(y), self.px(tx), self.px(y + 0.55),
                                                  self.brand.secondary.over(self.brand.bg, 0.22), u * 0.05))
        self.layers["layer-rules"].append(
            Rect(self.px(x0 + (x1 - x0) * accent_from), self.px(y - 0.12), self.px((x1 - x0) * (1 - accent_from)),
                 self.px(0.34), fill=self.brand.accent))

    def plate(self, ink: Ink | None = None) -> None:
        """Flat ink plate covering the page (and the bleed, when there is one)."""
        f = self.f
        self.layers["layer-background"].append(Rect(0, 0, f.w, f.h, fill=ink or self.brand.primary))

    def halo(self, cx: float, cy: float, radius: float, steps: int = 40, peak: float = 0.12) -> None:
        """A smooth flat-ink glow: 40 opaque rings, each a hair lighter than the last.

        The outermost ring equals the plate colour, so the glow has no visible
        edge - no gradient mesh, no alpha, nothing a press cannot reproduce.
        """
        for i in range(steps, 0, -1):
            frac = i / steps
            tint = peak * (1.0 - frac) ** 1.8
            self.layers["layer-graphic"].append(
                Circle(self.px(cx), self.px(cy), self.px(radius * (0.40 + 0.60 * frac)),
                       fill=self.brand.secondary.over(self.brand.primary, tint)))

    def title_block(self, lines: tuple[str, str], x: float, bottom: float, nominal: float,
                    slot_box: tuple[float, float, float, float], align: str = "left",
                    tracking_em: float = 0.02, ink2: Ink | None = None,
                    ink1: Ink | None = None) -> None:
        size = self.px(nominal)
        min_size = size * 0.62
        bottom_px = self.px(bottom)
        slot = self.slots["title"]
        while True:
            gap = size * 1.21
            top = bottom_px - gap - size * 0.92
            widest = max(self.metrics.width(s, size, "bold", tracking_em * size) for s in lines)
            height = gap + size * 0.92 + size * 0.16
            fits = widest <= slot.w and top >= slot.y - 0.5 and height <= slot.h + 0.5
            if fits or size <= min_size:
                break
            size *= 0.985
        self.meta["fit"]["title"] = {"nominal": round(self.px(nominal), 2), "used": round(size, 2),
                                     "ratio": round(size / self.px(nominal), 4)}
        second = ink2 or self.brand.accent
        self.text("layer-title", lines[0], x, bottom - gap / self.u, size / self.u,
                  ink1 or self.brand.secondary, "bold", align, tracking_em)
        self.text("layer-title", lines[1], x, bottom, size / self.u, second, "bold", align, tracking_em)

    def finish(self, name: str, extra: Mapping | None = None) -> Scene:
        layers = tuple(Layer(lid, label, tuple(self.layers[lid])) for lid, label in LAYERS)
        meta = dict(self.meta)
        if extra:
            meta.update(extra)
        return Scene(name, self.f.w, self.f.h, self.f.dpi, layers, dict(self.slots), meta)



SEEDS = {"A": 7311, "B": 4517, "C": 9923}


def _artwork(c: Composition, direction: str, box: tuple[float, float, float, float],
             hub: tuple[float, float], seed_offset: int = 0) -> dict:
    b = c.brand
    box_px = tuple(c.px(v) for v in box)
    hub_px = (c.px(hub[0]), c.px(hub[1]))
    seed = SEEDS.get(direction, 1) + seed_offset
    if direction == "A":
        prims, stats = node_field(box_px, hub_px, c.u, b.primary, b.secondary, b.accent, seed)
    elif direction == "B":
        prims, stats = portal_field(box_px, c.u, b.secondary, b.primary, b.accent, seed)
    elif direction == "C":
        prims, stats = orbit_field(box_px, hub_px, c.u, b.primary, b.secondary, b.accent, seed)
    else:
        raise ValueError(f"unknown direction: {direction}")
    c.layers["layer-graphic"].extend(prims)
    return stats


def _vertical(c: Composition, direction: str, qr_image: "QrArt | None", variant: str) -> None:
    b = c.brand
    c.plate()
    c.halo(66, 52, 58)
    stats = _artwork(c, direction, (7, 12, 93, 100), (66, 52), 0)
    c.horizon(102.4, 7, 93)
    c.logo(7, 5.4, 4.2, accent_variant=(variant == "swap"))
    c.text("layer-eyebrow", c.copy.eyebrow, 93, 8.5, 1.85, b.secondary.over(b.primary, 0.60),
           "regular", "right", 0.18)
    c.slot("title", 7, 104.5, 86, 30.5)
    c.slot("subtitle", 7, 135.5, 70, 6.0)
    c.slot("date", 7, 148.4, 40, 5.6)
    c.slot("cta", 7, 157.2, 55, 4.6)
    c.slot("footer", 7, 170.6, 86, 3.6)
    c.title_block((c.copy.title_1, c.copy.title_2), 7, 131.6, 11.2, (7, 104.5, 86, 30.5),
                  tracking_em=0.02)
    c.text("layer-subtitle", c.copy.subtitle, 7, 140.2, 3.05, b.secondary.over(b.primary, 0.84),
           "regular", "left", 0.01)
    c.text("layer-date", c.copy.date, 7, 152.4, 2.75, b.secondary, "bold", "left", 0.06)
    c.text("layer-cta", c.copy.cta, 7, 160.6, 2.45, b.secondary.over(b.primary, 0.72), "regular",
           "left", 0.06)
    c.qr_block(77.5, 149.8, 15.5, qr_image)
    c.text("layer-footer", c.copy.footer, 7, 172.8, 1.4, b.secondary.over(b.primary, 0.42),
           "regular", "left", 0.10)
    c.meta["artwork"] = stats


def _landscape(c: Composition, direction: str, qr_image: "QrArt | None", variant: str) -> None:
    b = c.brand
    c.plate()
    c.halo(118, 44, 56)
    stats = _artwork(c, direction, (76, 10, 170.8, 90), (118, 44), 3)
    c.horizon(92.6, 7, 170.8, ticks=28, accent_from=0.86)
    # a vertical rule separates the type column from the field
    c.layers["layer-rules"].append(
        Line(c.px(72.5), c.px(12), c.px(72.5), c.px(86), b.secondary.over(b.primary, 0.20), c.u * 0.08))
    for k in range(7):
        y = 14 + k * 11.5
        c.layers["layer-rules"].append(
            Line(c.px(72.5), c.px(y), c.px(72.5 - 0.55), c.px(y), b.secondary.over(b.primary, 0.26), c.u * 0.05))
    c.logo(7, 6.0, 3.6, accent_variant=(variant == "swap"))
    c.slot("title", 7, 30.0, 62, 26.0)
    c.slot("subtitle", 7, 59.5, 60, 5.6)
    c.slot("date", 7, 69.6, 34, 5.2)
    c.slot("cta", 21.5, 81.6, 40, 5.0)
    c.slot("footer", 7, 92.4, 86, 3.4)
    c.title_block((c.copy.title_1, c.copy.title_2), 7, 55.0, 9.9, (7, 30.0, 62, 26.0), tracking_em=0.02)
    c.text("layer-subtitle", c.copy.subtitle, 7, 63.0, 2.85, b.secondary.over(b.primary, 0.84),
           "regular", "left", 0.01)
    c.text("layer-date", c.copy.date, 7, 73.0, 2.6, b.secondary, "bold", "left", 0.06)
    c.text("layer-cta", c.copy.cta, 21.5, 84.0, 2.4, b.secondary.over(b.primary, 0.72), "regular",
           "left", 0.06)
    c.qr_block(7, 77.0, 12.5, qr_image)
    c.text("layer-footer", c.copy.footer, 7, 94.5, 1.35, b.secondary.over(b.primary, 0.42),
           "regular", "left", 0.10)
    c.meta["artwork"] = stats


def _square(c: Composition, direction: str, qr_image: "QrArt | None", variant: str) -> None:
    b = c.brand
    c.plate()
    c.halo(63, 30, 50)
    stats = _artwork(c, direction, (6.5, 11, 93.5, 52), (63, 30), 5)
    c.horizon(54.2, 6.5, 93.5, ticks=18)
    c.logo(6.5, 5.4, 3.6, accent_variant=(variant == "swap"))
    c.text("layer-eyebrow", c.copy.eyebrow, 93.5, 8.4, 1.7, b.secondary.over(b.primary, 0.60),
           "regular", "right", 0.18)
    c.slot("title", 6.5, 57.0, 87, 23.0)
    c.slot("subtitle", 6.5, 80.6, 72, 5.4)
    c.slot("date", 6.5, 87.4, 34, 5.0)
    c.slot("cta", 6.5, 92.9, 46, 4.6)
    c.slot("footer", 6.5, 96.9, 60, 3.0)
    c.title_block((c.copy.title_1, c.copy.title_2), 6.5, 79.0, 10.4, (6.5, 57.0, 87, 23.0), tracking_em=0.02)
    c.text("layer-subtitle", c.copy.subtitle, 6.5, 85.0, 2.9, b.secondary.over(b.primary, 0.84),
           "regular", "left", 0.01)
    c.text("layer-date", c.copy.date, 6.5, 91.0, 2.35, b.secondary, "bold", "left", 0.06)
    c.text("layer-cta", c.copy.cta, 6.5, 95.4, 2.25, b.secondary.over(b.primary, 0.72), "regular",
           "left", 0.06)
    c.qr_block(82.0, 84.2, 10.4, qr_image)
    c.text("layer-footer", c.copy.footer, 6.5, 98.6, 1.05, b.secondary.over(b.primary, 0.42),
           "regular", "left", 0.10)
    c.meta["artwork"] = stats


def _print_marks(c: Composition) -> None:
    """Trim marks and registration crosses, kept inside the 3 mm bleed band."""
    f, bl = c.f, c.f.bleed_px
    w = 0.25 / 25.4 * f.dpi
    layers = c.layers["layer-print-marks"]
    tx0, ty0, tx1, ty1 = bl, bl, f.w - bl, f.h - bl
    for x, y in ((tx0, ty0), (tx1, ty0), (tx0, ty1), (tx1, ty1)):
        sx = 0.0 if x == tx0 else f.w
        sy = 0.0 if y == ty0 else f.h
        layers.append(Line(sx, y, x, y, REGISTRATION, w))
        layers.append(Line(x, sy, x, y, REGISTRATION, w))
    arm = 1.1 / 25.4 * f.dpi
    mid = bl / 2.0
    for x, y in ((f.w / 2, mid), (f.w / 2, f.h - mid), (mid, f.h / 2), (f.w - mid, f.h / 2)):
        layers.append(Line(x - arm, y, x + arm, y, REGISTRATION, w))
        layers.append(Line(x, y - arm, x, y + arm, REGISTRATION, w))


def _a2(c: Composition, direction: str, qr_image: "QrArt | None", variant: str) -> None:
    b = c.brand
    c.plate()
    c.halo(66, 42, 56)
    stats = _artwork(c, direction, (6.7, 15, 93.3, 78), (66, 42), 7)
    c.horizon(80.0, 6.7, 93.3, ticks=24)
    c.logo(6.7, 8.0, 4.0, accent_variant=(variant == "swap"))
    c.text("layer-eyebrow", c.copy.eyebrow, 93.3, 11.2, 1.9, b.secondary.over(b.primary, 0.60),
           "regular", "right", 0.18)
    c.slot("title", 6.7, 82.0, 86.6, 25.0)
    c.slot("subtitle", 6.7, 106.4, 68, 6.4)
    c.slot("date", 6.7, 117.5, 40, 5.8)
    c.slot("cta", 6.7, 125.0, 55, 4.8)
    c.slot("footer", 6.7, 132.6, 86, 3.8)
    c.title_block((c.copy.title_1, c.copy.title_2), 6.7, 104.5, 10.6, (6.7, 82.0, 86.6, 25.0),
                  tracking_em=0.02)
    c.text("layer-subtitle", c.copy.subtitle, 6.7, 112.0, 3.15, b.secondary.over(b.primary, 0.84),
           "regular", "left", 0.01)
    c.text("layer-date", c.copy.date, 6.7, 121.5, 2.9, b.secondary, "bold", "left", 0.06)
    c.text("layer-cta", c.copy.cta, 6.7, 128.5, 2.55, b.secondary.over(b.primary, 0.72), "regular",
           "left", 0.06)
    c.qr_block(77.0, 114.0, 15.5, qr_image)
    c.text("layer-footer", c.copy.footer, 6.7, 135.5, 1.45, b.secondary.over(b.primary, 0.42),
           "regular", "left", 0.10)
    _print_marks(c)
    c.meta["artwork"] = stats


def _sketch_b(c: Composition, qr_image: "QrArt | None", variant: str) -> None:
    b = c.brand
    c.plate(b.secondary)
    stats = _artwork(c, "B", (13, 36, 87, 124), (50, 80), 11)
    c.logo(7, 5.4, 4.2, accent_variant=(variant == "swap"), ink=b.primary)
    c.text("layer-eyebrow", c.copy.eyebrow, 93, 8.5, 1.85, b.primary.over(b.secondary, 0.62),
           "regular", "right", 0.18)
    c.slot("title", 8, 9.0, 84, 27.0)
    c.slot("subtitle", 8, 129.0, 84, 6.0)
    c.slot("date", 8, 138.4, 40, 5.6)
    c.slot("cta", 20, 164.4, 60, 5.0)
    c.slot("footer", 8, 171.2, 84, 3.4)
    c.title_block((c.copy.title_1, c.copy.title_2), 50, 31.5, 9.8, (8, 9.0, 84, 27.0), "center", 0.02,
                  ink1=b.primary)
    c.text("layer-subtitle", c.copy.subtitle, 50, 133.0, 2.9, b.primary.over(b.secondary, 0.82),
           "regular", "center", 0.01)
    c.text("layer-date", c.copy.date, 50, 142.4, 2.6, b.primary, "bold", "center", 0.06)
    c.qr_block(42.5, 148.0, 15.0, qr_image)
    c.text("layer-cta", c.copy.cta, 50, 168.0, 2.4, b.primary.over(b.secondary, 0.80), "regular",
           "center", 0.06)
    c.text("layer-footer", c.copy.footer, 50, 173.0, 1.3, b.primary.over(b.secondary, 0.55),
           "regular", "center", 0.10)
    c.meta["artwork"] = stats

def _sketch_c(c: Composition, qr_image: "QrArt | None", variant: str) -> None:
    b = c.brand
    c.plate()
    stats = _artwork(c, "C", (6, 10, 94, 96), (50, 52), 13)
    c.layers["layer-rules"].append(
        Line(c.px(7), c.px(103), c.px(93), c.px(103), b.secondary.over(b.primary, 0.20), c.u * 0.08))
    c.logo(7, 5.4, 4.2, accent_variant=(variant == "swap"))
    c.slot("title", 7, 104.5, 86, 30.5)
    c.slot("subtitle", 7, 135.5, 70, 6.0)
    c.slot("date", 7, 145.4, 40, 5.6)
    c.slot("cta", 7, 153.8, 55, 4.6)
    c.slot("footer", 7, 170.6, 86, 3.6)
    c.text("layer-eyebrow", c.copy.eyebrow, 93, 8.5, 1.85, b.secondary.over(b.primary, 0.60),
           "regular", "right", 0.18)
    c.title_block((c.copy.title_1, c.copy.title_2), 7, 131.6, 10.6, (7, 104.5, 86, 30.5), tracking_em=0.02)
    c.text("layer-subtitle", c.copy.subtitle, 7, 140.2, 3.0, b.secondary.over(b.primary, 0.84),
           "regular", "left", 0.01)
    c.text("layer-date", c.copy.date, 7, 149.5, 2.7, b.secondary, "bold", "left", 0.06)
    c.text("layer-cta", c.copy.cta, 7, 157.0, 2.4, b.secondary.over(b.primary, 0.72), "regular",
           "left", 0.06)
    c.qr_block(77.5, 148.0, 15.0, qr_image)
    c.text("layer-footer", c.copy.footer, 7, 172.5, 1.35, b.secondary.over(b.primary, 0.42),
           "regular", "left", 0.10)
    c.meta["artwork"] = stats


BUILDERS = {
    "vertical": _vertical,
    "landscape": _landscape,
    "square": _square,
    "a2": _a2,
}


def build_scene(fmt_key: str, brand: Brand, copy: Copy, metrics: TextMetrics, *,
                variant: str = "base", qr_image: "QrArt | None" = None,
                direction: str = "A", name: str | None = None) -> Scene:
    if fmt_key in BUILDERS:
        comp = Composition(FORMATS[fmt_key], brand, copy, metrics)
        BUILDERS[fmt_key](comp, direction, qr_image, variant)
    elif fmt_key == "sketch-b":
        comp = Composition(FORMATS["vertical"], brand, copy, metrics)
        _sketch_b(comp, qr_image, variant)
    elif fmt_key == "sketch-c":
        comp = Composition(FORMATS["vertical"], brand, copy, metrics)
        _sketch_c(comp, qr_image, variant)
    else:
        raise ValueError(f"unknown format: {fmt_key}")
    scene = comp.finish(name or fmt_key)
    return scene