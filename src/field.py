"""Deterministic artwork generators for the three visual directions.

Geometry only: nodes, links, arcs and trapezoids built from a seeded random
number generator, so every build is reproducible and nothing depends on a
photograph, a map or a third-party brand mark.  All tints are flat colours
mixed in ink space (no alpha), which keeps the print master honest.
"""

from __future__ import annotations

import math
import random
from typing import Iterable

from .brand import Ink
from .prims import Circle, Line, Poly, Prim, Rect

Box = tuple[float, float, float, float]


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _ray_box(cx: float, cy: float, angle: float, box: Box) -> float:
    """Distance from (cx, cy) to the box border along ``angle`` (radians)."""
    x0, y0, x1, y1 = box
    dx, dy = math.cos(angle), math.sin(angle)
    best = float("inf")
    if abs(dx) > 1e-9:
        for edge in (x0, x1):
            t = (edge - cx) / dx
            y = cy + dy * t
            if t > 0 and y0 - 0.01 <= y <= y1 + 0.01:
                best = min(best, t)
    if abs(dy) > 1e-9:
        for edge in (y0, y1):
            t = (edge - cy) / dy
            x = cx + dx * t
            if t > 0 and x0 - 0.01 <= x <= x1 + 0.01:
                best = min(best, t)
    return best


def _bezier(p0: tuple[float, float], p1: tuple[float, float], p2: tuple[float, float],
            t: float) -> tuple[float, float]:
    u = 1.0 - t
    return (u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
            u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1])


def _arc(cx: float, cy: float, r: float, a0: float, a1: float, steps: int = 36) -> tuple[tuple[float, float], ...]:
    return tuple(
        (cx + r * math.cos(a0 + (a1 - a0) * i / steps), cy + r * math.sin(a0 + (a1 - a0) * i / steps))
        for i in range(steps + 1)
    )


def _tick(cx: float, cy: float, angle: float, r0: float, r1: float, ink: Ink, width: float) -> Line:
    return Line(cx + r0 * math.cos(angle), cy + r0 * math.sin(angle),
                cx + r1 * math.cos(angle), cy + r1 * math.sin(angle), ink, width)


def _dot_lattice(box: Box, u: float, rng: random.Random, ink: Ink, step: float = 4.0,
                 density: float = 0.55) -> list[Circle]:
    """A sparse measurement lattice: the technical paper the artwork sits on."""
    x0, y0, x1, y1 = box
    dots: list[Circle] = []
    y = y0
    while y < y1:
        x = x0
        while x < x1:
            if rng.random() < density:
                dots.append(Circle(x + rng.uniform(-0.6, 0.6) * u, y + rng.uniform(-0.6, 0.6) * u,
                                   u * 0.075, fill=ink))
            x += step * u
        y += step * u
    return dots


def node_field(box: Box, hub: tuple[float, float], u: float, bg: Ink, sand: Ink, accent: Ink,
               seed: int, *, beams: int = 7, per_beam: int = 8, lattice: bool = True) -> tuple[list[Prim], dict]:
    """Direction A - a field of connected nodes with one bright hub.

    Beams leave the hub and stop at the artwork box border, so the composition
    is always framed by the page rather than by random chance.
    """
    rng = random.Random(seed)
    prims: list[Prim] = []
    stats = {"beams": beams, "nodes": 0, "edges": 0, "clusters": 1, "branches": 0}
    x0, y0, x1, y1 = box

    if lattice:
        prims.extend(_dot_lattice((x0, y0, max(x0, x1 - 2 * u), max(y0, y1 - 2 * u)), u, rng,
                                  sand.over(bg, 0.13)))

    node_boxes = [(hub[0], hub[1])]

    def beam(origin: tuple[float, float], angle: float, reach: float, count: int,
             tint_scale: float, radius_scale: float) -> tuple[float, float]:
        direction = (math.cos(angle), math.sin(angle))
        end = (origin[0] + direction[0] * reach, origin[1] + direction[1] * reach)
        perp = (-direction[1], direction[0])
        bow = rng.uniform(-0.16, 0.16) * reach
        control = (origin[0] + direction[0] * reach * 0.5 + perp[0] * bow,
                   origin[1] + direction[1] * reach * 0.5 + perp[1] * bow)
        chain: list[tuple[float, float]] = []
        for k in range(count):
            t = 0.14 + (0.99 - 0.14) * (k / max(1, count - 1))
            px, py = _bezier(origin, control, end, t)
            jitter = u * rng.uniform(-0.35, 0.35)
            px += perp[0] * jitter
            py += perp[1] * jitter
            chain.append((px, py))
        for k, (px, py) in enumerate(chain):
            t = 0.14 + (0.99 - 0.14) * (k / max(1, count - 1))
            radius = max(u * 0.16, u * (0.34 - 0.20 * t) * rng.uniform(0.8, 1.2) * radius_scale)
            tint = min(0.94, (0.92 - 0.58 * t) * tint_scale)
            prims.append(Circle(px, py, radius, fill=sand.over(bg, tint)))
            stats["nodes"] += 1
            if k:
                ax, ay = chain[k - 1]
                width = max(u * 0.035, u * (0.11 - 0.07 * t))
                prims.append(Line(ax, ay, px, py, sand.over(bg, min(0.34, (0.36 - 0.22 * t) * tint_scale)), width))
                stats["edges"] += 1
        # one short branch per beam keeps the field from looking like a star
        if count > 4:
            base = chain[rng.randrange(2, len(chain) - 1)]
            side = angle + rng.choice((-1, 1)) * rng.uniform(0.7, 1.15)
            b_reach = reach * rng.uniform(0.18, 0.30)
            prev = base
            for k in range(1, 3):
                px = base[0] + math.cos(side) * b_reach * (k / 2)
                py = base[1] + math.sin(side) * b_reach * (k / 2)
                prims.append(Line(prev[0], prev[1], px, py, sand.over(bg, 0.16 * tint_scale), max(u * 0.03, u * 0.06)))
                prims.append(Circle(px, py, max(u * 0.12, radius * 0.55), fill=sand.over(bg, 0.45 * tint_scale)))
                stats["edges"] += 1
                stats["nodes"] += 1
                stats["branches"] += 1
                prev = (px, py)
        return end

    base_angle = rng.uniform(0, 360)
    for i in range(beams):
        angle = math.radians(base_angle + i * (360.0 / beams) + rng.uniform(-9, 9))
        reach = _ray_box(hub[0], hub[1], angle, (x0 + 1.2 * u, y0 + 1.2 * u, x1 - 1.2 * u, y1 - 1.2 * u))
        if not math.isfinite(reach):
            continue
        beam(hub, angle, reach - 0.8 * u, per_beam + rng.choice((-1, 0, 1)), 1.0, 1.0)

    # secondary cluster: hierarchy without a second focal point
    hub2 = (x0 + (x1 - x0) * rng.uniform(0.14, 0.24), y0 + (y1 - y0) * rng.uniform(0.68, 0.78))
    for i in range(4):
        angle = math.radians(rng.uniform(0, 360))
        reach = min(_ray_box(hub2[0], hub2[1], angle, (x0, y0, x1, y1)), (x1 - x0) * 0.30)
        beam(hub2, angle, reach, 4, 0.55, 0.72)
        stats["clusters"] += 1
    prims.append(Circle(hub2[0], hub2[1], u * 0.62, fill=sand.over(bg, 0.72)))

    # cross links: the network reads as a mesh, not only a star
    for _ in range(6):
        a = (rng.uniform(x0, x1), rng.uniform(y0, y1))
        b = (a[0] + rng.uniform(-8, 8) * u, a[1] + rng.uniform(-8, 8) * u)
        if x0 < b[0] < x1 and y0 < b[1] < y1:
            prims.append(Line(a[0], a[1], b[0], b[1], sand.over(bg, 0.12), u * 0.035))
            stats["edges"] += 1

    # hub: halo rings, a bright core and one accent arc
    for radius, tint in ((2.2, 0.22), (3.4, 0.15), (4.9, 0.09)):
        prims.append(Circle(hub[0], hub[1], radius * u, stroke=sand.over(bg, tint), sw=u * 0.055))
    a0 = math.radians(rng.uniform(-40, 30))
    prims.append(Poly(_arc(hub[0], hub[1], 3.4 * u, a0, a0 + math.radians(78)),
                      stroke=accent, sw=u * 0.16))
    prims.append(Circle(hub[0], hub[1], 1.35 * u, fill=accent))
    prims.append(Circle(hub[0], hub[1], 0.42 * u, fill=sand))
    stats["nodes"] += 2
    return prims, stats



def portal_field(box: Box, u: float, paper: Ink, navy: Ink, accent: Ink,
                 seed: int) -> tuple[list[Prim], dict]:
    """Direction B - a navy gate with a corridor receding to one lit slit.

    The gate is a single solid trapezoid; a tall door is cut into it and six
    nested openings step toward the vanishing point, lightening as they go,
    so the corridor ends in a single accent slit.
    """
    rng = random.Random(seed)
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    cx = (x0 + x1) / 2.0
    vp = (cx, y0 + 0.34 * h)
    prims: list[Prim] = []
    steps = (0.12, 0.30, 0.47, 0.62, 0.75, 0.87)
    tints = (0.16, 0.30, 0.44, 0.58, 0.72, 0.86)
    stats = {"steps": len(steps), "nodes": 0}

    outer = ((x0 + 0.030 * w, y1), (x0 + 0.105 * w, y0), (x1 - 0.105 * w, y0), (x1 - 0.030 * w, y1))
    prims.append(Poly(outer, fill=navy, closed=True))

    door = ((x0 + 0.255 * w, y1 - 0.02 * h), (x0 + 0.300 * w, y0 + 0.115 * h),
            (x1 - 0.300 * w, y0 + 0.115 * h), (x1 - 0.255 * w, y1 - 0.02 * h))
    prims.append(Poly(door, fill=paper.over(navy, 0.10), closed=True))

    for i, (step, tint) in enumerate(zip(steps, tints)):
        pts = tuple((_lerp(p[0], vp[0], step), _lerp(p[1], vp[1], step)) for p in door)
        prims.append(Poly(pts, fill=paper.over(navy, tint), closed=True))
        dw = w * (0.26 - 0.036 * i)
        dy = pts[0][1] - h * 0.006
        prims.append(Line((pts[0][0] + pts[3][0]) / 2 - dw / 2, dy,
                          (pts[0][0] + pts[3][0]) / 2 + dw / 2, dy,
                          accent.over(navy, 0.32 + 0.11 * i), max(u * 0.10, u * (0.30 - 0.04 * i))))

    slit_w, slit_h = 0.030 * w, 0.085 * h
    prims.append(Rect(vp[0] - slit_w / 2, vp[1] - slit_h / 2, slit_w, slit_h, fill=accent))
    prims.append(Rect(vp[0] - slit_w * 2.2, vp[1] - slit_h * 0.72, slit_w * 4.4, slit_h * 1.44,
                      stroke=accent.over(navy, 0.58), sw=u * 0.10))
    prims.append(Rect(vp[0] - slit_w * 4.0, vp[1] - slit_h * 0.98, slit_w * 8.0, slit_h * 1.96,
                      stroke=accent.over(navy, 0.30), sw=u * 0.07))

    # four members on each jamb, set into the solid band beside the door
    for side in (-1, 1):
        top = door[1] if side < 0 else door[2]
        bot = door[0] if side < 0 else door[3]
        for k in range(4):
            t = 0.10 + 0.26 * k
            px = _lerp(top[0], bot[0], t) + side * 0.028 * w
            py = _lerp(top[1], bot[1], t)
            prims.append(Circle(px, py, u * 0.66, fill=paper.over(navy, 0.94)))
            stats["nodes"] += 1

    # accent lintel hugging the door head
    prims.append(Line(door[1][0], door[1][1] - h * 0.022, door[2][0], door[2][1] - h * 0.022,
                      accent, u * 0.30))
    prims.append(Line(outer[1][0], outer[1][1] + h * 0.020, outer[2][0], outer[2][1] + h * 0.020,
                      paper.over(navy, 0.40), u * 0.08))
    stats["seed"] = rng.randint(0, 9999)
    return prims, stats


def orbit_field(box: Box, center: tuple[float, float], u: float, bg: Ink, sand: Ink, accent: Ink,
                seed: int) -> tuple[list[Prim], dict]:
    """Direction C - measured orbits around a diamond hub.

    Ticks, rings and radial beams read like an instrument dial; the diamond is
    the member at the centre of everything the platform connects.
    """
    rng = random.Random(seed)
    cx, cy = center
    x0, y0, x1, y1 = box
    r_out = 0.365 * min(x1 - x0, y1 - y0)
    prims: list[Prim] = []
    stats = {"ticks": 72, "nodes": 0, "rings": 3, "beams": 12}

    for i in range(72):
        a = math.tau * i / 72.0
        major = i % 6 == 0
        r1 = r_out * (1.16 if major else 1.10)
        prims.append(_tick(cx, cy, a, r_out * 1.04, r1, sand.over(bg, 0.55 if major else 0.28),
                           u * (0.16 if major else 0.07)))

    for i in range(12):
        a = math.tau * i / 12.0 + 0.05
        prims.append(Line(cx + r_out * 0.44 * math.cos(a), cy + r_out * 0.44 * math.sin(a),
                          cx + r_out * 0.98 * math.cos(a), cy + r_out * 0.98 * math.sin(a),
                          sand.over(bg, 0.10), u * 0.05))

    rings = ((0.50, 7, (-2.55, 0.95)), (0.75, 10, (0.35, 3.30)), (1.00, 13, (-0.35, 2.30)))
    for idx, (ratio, count, (a0, a1)) in enumerate(rings):
        r = r_out * ratio
        prims.append(Poly(_arc(cx, cy, r, a0, a1, max(24, int(abs(a1 - a0) * 16))),
                          stroke=sand.over(bg, 0.62 - 0.10 * idx), sw=u * 0.13, closed=False))
        prims.append(Poly(_arc(cx, cy, r, a0 + math.pi, a1 + math.pi, max(24, int(abs(a1 - a0) * 16))),
                          stroke=sand.over(bg, 0.20), sw=u * 0.05, closed=False))
        for k in range(count):
            a = a0 + (a1 - a0) * (k / max(1, count - 1))
            px, py = cx + r * math.cos(a), cy + r * math.sin(a)
            hot = rng.random() < 0.18
            rad = u * (0.44 + 0.12 * idx) * (1.35 if hot else 1.0)
            prims.append(Circle(px, py, rad, fill=accent if hot else sand.over(bg, 0.92)))
            stats["nodes"] += 1

    a0, a1 = -0.62, 0.30
    prims.append(Poly(_arc(cx, cy, r_out * 1.045, a0, a1, 40), stroke=accent, sw=u * 0.34, closed=False))

    for idx, (ratio, fill) in enumerate(((1.00, sand.over(bg, 0.90)), (0.78, None), (0.56, accent), (0.30, None))):
        r = r_out * 0.115 * (2.6 - ratio)
        pts = ((cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy))
        prims.append(Poly(pts, fill=fill, stroke=None if fill else sand.over(bg, 0.70),
                          sw=u * 0.12, closed=True))

    axis_top = y0 + 0.05 * (y1 - y0)
    prims.append(Line(x0 + 0.06 * (x1 - x0), axis_top, x0 + 0.06 * (x1 - x0), y1,
                      sand.over(bg, 0.18), u * 0.07))
    for k in range(14):
        ty = axis_top + (y1 - axis_top) * k / 13.0
        prims.append(Line(x0 + 0.06 * (x1 - x0), ty, x0 + 0.06 * (x1 - x0) + u * 0.9, ty,
                          sand.over(bg, 0.24), u * 0.05))
    return prims, stats