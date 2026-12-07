"""Text measurement from the font file itself.

Layout must be identical in the raster, SVG and print renderers, so fitting and
slot checks use the font advance widths (units per em) rather than any one
renderer engine.  Rows are cached per weight.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from fontTools.ttLib import TTFont


@dataclass(frozen=True)
class Face:
    cmap: dict[int, str]
    metrics: dict[str, tuple[int, int]]
    units_per_em: int
    ascent: float
    descent: float


class TextMetrics:
    def __init__(self, fonts: Mapping[str, Path]):
        self._fonts = {name: Path(path) for name, path in fonts.items()}
        self._faces: dict[str, Face] = {}

    def face(self, weight: str) -> Face:
        if weight not in self._faces:
            path = self._fonts[weight]
            font = TTFont(str(path), lazy=True)
            try:
                cmap = font.getBestCmap() or {}
                head = font["head"]
                hhea = font["hhea"]
                upm = int(head.unitsPerEm)
                face = Face(
                    cmap=cmap,
                    metrics=font["hmtx"].metrics,
                    units_per_em=upm,
                    ascent=float(hhea.ascent) / upm,
                    descent=abs(float(hhea.descent)) / upm,
                )
            finally:
                font.close()
            self._faces[weight] = face
        return self._faces[weight]

    def width(self, text: str, size: float, weight: str = "regular", tracking: float = 0.0) -> float:
        face = self.face(weight)
        total = 0.0
        for ch in text:
            glyph = face.cmap.get(ord(ch))
            advance = face.metrics.get(glyph, (face.units_per_em // 2, 0))[0] if glyph else face.units_per_em // 2
            total += advance / face.units_per_em * size
        if tracking and text:
            total += tracking * max(0, len(text) - 1)
        return total

    def ascent(self, weight: str = "regular") -> float:
        return self.face(weight).ascent

    def descent(self, weight: str = "regular") -> float:
        return self.face(weight).descent

    def box(self, text: str, x: float, y: float, size: float, weight: str = "regular",
            anchor: str = "left", tracking: float = 0.0) -> tuple[float, float, float, float]:
        """Ink box (x, y, w, h) of a single text run, y being the baseline."""
        face = self.face(weight)
        w = self.width(text, size, weight, tracking)
        if anchor == "center":
            x -= w / 2.0
        elif anchor == "right":
            x -= w
        top = y - face.ascent * size
        height = (face.ascent + face.descent) * size
        return (x, top, w, height)

