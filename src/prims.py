"""Drawing primitives shared by the SVG, PNG and print-PDF renderers.

A scene is a list of named layers, each holding immutable primitives in
top-left-origin pixel coordinates at the scene native resolution.  Keeping one
intermediate representation is what lets the three renderers stay in lock-step:
the editable SVG, the PNG deliverables and the CMYK PDF are compiled from the
same numbers.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Iterable, Sequence

from .brand import Ink

Point = tuple[float, float]


def _r(value: float) -> float:
    return round(float(value), 3)


def _ink(ink: Ink | None) -> str | None:
    return None if ink is None else ink.name


@dataclass(frozen=True)
class Rect:
    x: float
    y: float
    w: float
    h: float
    fill: Ink | None = None
    stroke: Ink | None = None
    sw: float = 0.0
    radius: float = 0.0

    def describe(self) -> dict:
        return {"k": "rect", "x": _r(self.x), "y": _r(self.y), "w": _r(self.w), "h": _r(self.h),
                "fill": _ink(self.fill), "stroke": _ink(self.stroke), "sw": _r(self.sw),
                "radius": _r(self.radius)}


@dataclass(frozen=True)
class Line:
    x1: float
    y1: float
    x2: float
    y2: float
    stroke: Ink
    sw: float = 1.0

    def describe(self) -> dict:
        return {"k": "line", "x1": _r(self.x1), "y1": _r(self.y1), "x2": _r(self.x2),
                "y2": _r(self.y2), "stroke": self.stroke.name, "sw": _r(self.sw)}


@dataclass(frozen=True)
class Poly:
    points: tuple[Point, ...]
    fill: Ink | None = None
    stroke: Ink | None = None
    sw: float = 0.0
    closed: bool = False

    def describe(self) -> dict:
        flat: list[float] = []
        for x, y in self.points:
            flat.extend((_r(x), _r(y)))
        return {"k": "poly", "pts": flat, "fill": _ink(self.fill), "stroke": _ink(self.stroke),
                "sw": _r(self.sw), "closed": self.closed}


@dataclass(frozen=True)
class Circle:
    cx: float
    cy: float
    r: float
    fill: Ink | None = None
    stroke: Ink | None = None
    sw: float = 0.0

    def describe(self) -> dict:
        return {"k": "circle", "cx": _r(self.cx), "cy": _r(self.cy), "r": _r(self.r),
                "fill": _ink(self.fill), "stroke": _ink(self.stroke), "sw": _r(self.sw)}


@dataclass(frozen=True)
class Text:
    s: str
    x: float
    y: float
    size: float
    ink: Ink
    weight: str = "regular"
    anchor: str = "left"
    tracking: float = 0.0

    def describe(self) -> dict:
        return {"k": "text", "s": self.s, "x": _r(self.x), "y": _r(self.y), "size": _r(self.size),
                "ink": self.ink.name, "weight": self.weight, "anchor": self.anchor,
                "tracking": _r(self.tracking)}


@dataclass(frozen=True)
class Img:
    """A raster asset placed into a fixed box (the swapped QR module)."""

    path: str
    x: float
    y: float
    w: float
    h: float
    rows: tuple[tuple[bool, ...], ...] | None = None
    quiet: int = 0

    def describe(self) -> dict:
        return {"k": "img", "path": self.path, "x": _r(self.x), "y": _r(self.y),
                "w": _r(self.w), "h": _r(self.h)}


Prim = Rect | Line | Poly | Circle | Text | Img


@dataclass(frozen=True)
class Layer:
    lid: str
    label: str
    prims: tuple[Prim, ...] = ()

    def describe(self) -> list[dict]:
        return [p.describe() for p in self.prims]


@dataclass(frozen=True)
class Slot:
    """A reserved box that an independent layer must stay inside."""

    x: float
    y: float
    w: float
    h: float

    @property
    def box(self) -> tuple[float, float, float, float]:
        return (_r(self.x), _r(self.y), _r(self.w), _r(self.h))

    def contains(self, box: Sequence[float], tolerance: float = 0.75) -> bool:
        x, y, w, h = box
        return (x >= self.x - tolerance and y >= self.y - tolerance
                and x + w <= self.x + self.w + tolerance
                and y + h <= self.y + self.h + tolerance)


@dataclass(frozen=True)
class Scene:
    name: str
    w: int
    h: int
    dpi: int
    layers: tuple[Layer, ...]
    slots: dict[str, Slot]
    meta: dict = field(default_factory=dict)

    def layer(self, lid: str) -> Layer:
        for layer in self.layers:
            if layer.lid == lid:
                return layer
        raise KeyError(lid)

    def prims(self) -> tuple[Prim, ...]:
        return tuple(p for layer in self.layers for p in layer.prims)

    def geometry_hash(self, ignore: Sequence[str] = ()) -> str:
        """Stable hash of everything that must not move when copy is swapped."""
        payload = []
        for layer in self.layers:
            if layer.lid in ignore:
                continue
            payload.append([layer.lid, layer.describe()])
        blob = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]

    def with_layer(self, lid: str, prims: Sequence[Prim]) -> "Scene":
        layers = tuple(Layer(l.lid, l.label, tuple(prims)) if l.lid == lid else l for l in self.layers)
        return Scene(self.name, self.w, self.h, self.dpi, layers, self.slots, self.meta)
