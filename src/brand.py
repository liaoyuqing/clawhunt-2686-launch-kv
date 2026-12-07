"""Brand tokens: colour, type and copy for the launch key visual.

Everything the renderers draw is derived from here or from ``config/*.json``.
No renderer hard-codes a colour or a string.  CMYK builds are the print-master
values (total ink coverage stays at or below 300 %); tints are mixed in ink
space so the raster, SVG and print renderers agree on every value.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config"

RGB = tuple[int, int, int]
CMYK = tuple[float, float, float, float]


def hex_to_rgb(value: str) -> RGB:
    v = value.lstrip("#")
    if len(v) != 6:
        raise ValueError(f"bad hex colour: {value!r}")
    return (int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16))


def rgb_to_cmyk(rgb: RGB) -> CMYK:
    r, g, b = (c / 255.0 for c in rgb)
    k = 1.0 - max(r, g, b)
    if k >= 0.999:
        return (0.0, 0.0, 0.0, 1.0)
    d = 1.0 - k
    return ((1 - r - k) / d, (1 - g - k) / d, (1 - b - k) / d, k)


@dataclass(frozen=True)
class Ink:
    """A printable colour with an RGB preview and an explicit CMYK build."""

    name: str
    rgb: RGB
    cmyk: CMYK

    @property
    def hex(self) -> str:
        return "#%02X%02X%02X" % self.rgb

    def over(self, base: "Ink", t: float) -> "Ink":
        """Return this ink laid at coverage ``t`` over opaque ``base``.

        The artwork never relies on alpha or blend modes: every tint is a
        flat colour mixed in ink space, so screen and press agree.
        """
        t = max(0.0, min(1.0, t))
        rgb = tuple(int(round(a * t + b * (1.0 - t))) for a, b in zip(self.rgb, base.rgb))
        cmyk = tuple(round(a * t + b * (1.0 - t), 4) for a, b in zip(self.cmyk, base.cmyk))
        return Ink(f"{self.name}@{int(round(t * 100)):02d}", rgb, cmyk)  # type: ignore[arg-type]

    def total_ink(self) -> float:
        return round(sum(self.cmyk), 4)


def _build_ink(name: str, hex_value: str, cmyk: Any = None) -> Ink:
    rgb = hex_to_rgb(hex_value)
    build = tuple(float(x) for x in cmyk) if cmyk is not None else rgb_to_cmyk(rgb)
    if len(build) != 4:
        raise ValueError(f"CMYK build for {name} needs four values")
    ink = Ink(name, rgb, build)  # type: ignore[arg-type]
    if ink.total_ink() > 3.0001:
        raise ValueError(f"{name}: total ink {ink.total_ink():.3f} exceeds 300%")
    return ink


@dataclass(frozen=True)
class Brand:
    primary: Ink
    secondary: Ink
    accent: Ink
    family: str
    display_weight: int
    text_weight: int

    @property
    def bg(self) -> Ink:
        return self.primary

    @property
    def paper(self) -> Ink:
        return self.secondary

    def deep(self) -> Ink:
        """A deeper primary used for the base plate of the artwork."""
        black = Ink("black", (0, 0, 0), (0.0, 0.0, 0.0, 1.0))
        return self.primary.over(black, 0.30)

    def tints(self) -> list[Ink]:
        """Every colour the artwork is allowed to contain."""
        out = [self.primary, self.secondary, self.accent, self.deep()]
        for t in range(4, 101, 2):
            out.append(self.secondary.over(self.primary, t / 100.0))
            out.append(self.accent.over(self.primary, t / 100.0))
            out.append(self.secondary.over(self.accent, t / 100.0))
            out.append(self.accent.over(self.secondary, t / 100.0))
        return out


def load_brand(path: Path | None = None) -> Brand:
    path = path or CONFIG / "brand.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    colors = data["colors"]
    cmyk = data.get("cmyk", {})
    return Brand(
        primary=_build_ink("primary", colors["primary"], cmyk.get("primary")),
        secondary=_build_ink("secondary", colors["secondary"], cmyk.get("secondary")),
        accent=_build_ink("accent", colors["accent"], cmyk.get("accent")),
        family=data["type"]["family"],
        display_weight=int(data["type"]["display_weight"]),
        text_weight=int(data["type"]["text_weight"]),
    )


COPY_FIELDS = (
    "title_1",
    "title_2",
    "subtitle",
    "date",
    "cta",
    "logo_text",
    "eyebrow",
    "footer",
)


@dataclass(frozen=True)
class Copy:
    title_1: str
    title_2: str
    subtitle: str
    date: str
    cta: str
    logo_text: str
    eyebrow: str
    footer: str

    @classmethod
    def from_mapping(cls, data: Mapping[str, str]) -> "Copy":
        missing = [f for f in COPY_FIELDS if not data.get(f)]
        if missing:
            raise ValueError(f"copy is missing: {', '.join(missing)}")
        return cls(**{f: str(data[f]) for f in COPY_FIELDS})  # type: ignore[arg-type]


def load_copy(path: Path | None = None) -> dict[str, Copy]:
    path = path or CONFIG / "content.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    return {name: Copy.from_mapping(data[name]) for name in ("base", "swap")}


def qr_payloads(path: Path | None = None) -> dict[str, str]:
    """The two demonstration payloads: as delivered, and the swapped-in one."""
    path = path or CONFIG / "content.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    return {k: str(v) for k, v in data["qr"].items() if k.startswith("payload")}


def qr_payload(path: Path | None = None) -> str:
    return qr_payloads(path)["payload"]