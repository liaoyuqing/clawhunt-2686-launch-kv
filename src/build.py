"""Build every deliverable from one parameter set."""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys

from PIL import Image, ImageDraw, ImageFont

from . import design_notes, layout, qr
from .brand import load_brand, load_copy, qr_payloads
from .fonts import ensure_weights, provenance
from .metrics import TextMetrics
from .prims import Text
from .render_pdf import render_pdf
from .render_png import Rasterizer, render_layer_bbox, render_png
from .render_svg import write_svg

ROOT = pathlib.Path(__file__).resolve().parent.parent
SPECS = ("vertical", "landscape", "square", "a2")
SCALE = {"vertical": 2.0, "landscape": 2.0, "square": 2.0, "a2": 1.0}


def sha256(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def inject_spec(scene, fmt) -> None:
    scene.meta["format_spec"] = {
        "w": fmt.w, "h": fmt.h, "dpi": fmt.dpi,
        "page_mm": fmt.page_mm, "trim_mm": fmt.trim_mm, "bleed_mm": fmt.bleed_mm,
    }


def comparison(a: pathlib.Path, b: pathlib.Path, out: pathlib.Path, fonts: dict,
               label_a: str, label_b: str, brand) -> pathlib.Path:
    ia, ib = Image.open(a).convert("RGB"), Image.open(b).convert("RGB")
    gap, head = 56, 150
    w = ia.width + ib.width + gap
    h = max(ia.height, ib.height) + head
    canvas = Image.new("RGB", (w, h), brand.primary.hex)
    canvas.paste(ia, (0, head))
    canvas.paste(ib, (ia.width + gap, head))
    d = ImageDraw.Draw(canvas)
    f_big = ImageFont.truetype(str(fonts["bold"]), 46)
    f_small = ImageFont.truetype(str(fonts["regular"]), 30)
    d.text((40, 34), label_a, font=f_big, fill=brand.secondary.hex)
    d.text((40, 96), "title / date / qr / logo swapped, layout untouched", font=f_small,
           fill=brand.secondary.over(brand.primary, 0.62).hex)
    x2 = ia.width + gap + 40
    d.text((x2, 34), label_b, font=f_big, fill=brand.accent.hex)
    d.text((x2, 96), "same slots, same baselines, longer title auto-fits", font=f_small,
           fill=brand.secondary.over(brand.primary, 0.62).hex)
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out, format="PNG", optimize=True)
    return out


def measure(scene, fonts: dict) -> dict:
    out = {}
    for lid, slot_name in layout.SLOT_LAYERS.items():
        slot = scene.slots.get(slot_name)
        bbox = render_layer_bbox(scene, fonts, lid)
        if slot is None:
            continue
        out[slot_name] = {
            "layer": lid,
            "slot_px": [round(slot.x, 1), round(slot.y, 1), round(slot.w, 1), round(slot.h, 1)],
            "ink_px": list(bbox) if bbox else None,
            "inside": bool(bbox and slot.contains(bbox, tolerance=2.5)) if bbox else None,
        }
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "deliverables"))
    ap.add_argument("--only", nargs="*", default=None)
    args = ap.parse_args(argv)
    out = pathlib.Path(args.out)
    (out / "png").mkdir(parents=True, exist_ok=True)
    (out / "svg").mkdir(parents=True, exist_ok=True)
    (out / "pdf").mkdir(parents=True, exist_ok=True)
    (out / "previews").mkdir(parents=True, exist_ok=True)

    brand = load_brand()
    copies = load_copy()
    fonts = ensure_weights(verbose=True)
    metrics = TextMetrics(fonts)
    payloads = qr_payloads()
    qr_base = qr.qr_art(payloads["payload"], str(ROOT / "build" / "qr-entry-base.png"),
                        brand.primary, brand.secondary)
    qr_swap = qr.qr_art(payloads["payload_swap"], str(ROOT / "build" / "qr-entry-swap.png"),
                        brand.primary, brand.secondary)

    report = []
    measures = {}
    for key in SPECS:
        if args.only and key not in args.only:
            continue
        fmt = layout.FORMATS[key]
        base = layout.build_scene(key, brand, copies["base"], metrics, variant="base",
                                  qr_image=qr_base, name=f"launch-{key}")
        swap = layout.build_scene(key, brand, copies["swap"], metrics, variant="swap",
                                  qr_image=qr_swap, name=f"launch-{key}-swap")
        for scene in (base, swap):
            inject_spec(scene, fmt)
        suffix = "" if key != "a2" else ""
        write_svg(base, out / "svg" / f"launch-{key}-base.svg")
        write_svg(swap, out / "svg" / f"launch-{key}-swap.svg")
        png_base = render_png(base, fonts, out / "png" / f"launch-{key}{suffix}.png", SCALE[key])
        png_swap = render_png(swap, fonts, out / "png" / f"launch-{key}-swap{suffix}.png", SCALE[key])
        if key == "a2":
            render_pdf(base, fonts, out / "pdf" / "launch-a2-print-cmyk.pdf")
            render_pdf(swap, fonts, out / "pdf" / "launch-a2-print-cmyk-swap.pdf")
        comparison(png_base, png_swap, out / "previews" / f"swap-compare-{key}.png", fonts,
                   "BASE", "SWAP", brand)
        m = measure(base, fonts)
        ms = measure(swap, fonts)
        measures[key] = {"base": m, "swap": ms,
                         "title_fit": {"base": base.meta["fit"]["title"], "swap": swap.meta["fit"]["title"]},
                         "geometry_hash": {"base": base.geometry_hash(ignore=layout.SWAP_LAYERS),
                                           "swap": swap.geometry_hash(ignore=layout.SWAP_LAYERS)},
                         "prims": len(base.prims()), "size": [base.w, base.h]}
        report.append({
            "format": key, "px": [base.w, base.h], "dpi": fmt.dpi,
            "page_mm": fmt.page_mm, "trim_mm": fmt.trim_mm, "bleed_mm": fmt.bleed_mm,
            "layers": len(base.layers), "prims": len(base.prims()),
            "png": png_base.name, "png_bytes": png_base.stat().st_size,
            "sha256": sha256(png_base),
            "title_fit_ratio": base.meta["fit"]["title"]["ratio"],
        })

    for key, branch in (("sketch-a", "A"), ("sketch-b", "B"), ("sketch-c", "C")):
        if args.only and key not in args.only:
            continue
        scene = layout.build_scene(key if key != "sketch-a" else "vertical", brand, copies["base"],
                                   metrics, direction=branch, qr_image=qr_base, name=key)
        inject_spec(scene, layout.FORMATS["vertical"])
        write_svg(scene, out / "svg" / f"{key}.svg")
        png = render_png(scene, fonts, out / "png" / f"{key}.png", 2.0)
        report.append({"format": key, "px": [scene.w, scene.h], "dpi": 96, "layers": len(scene.layers),
                       "prims": len(scene.prims()), "png": png.name, "png_bytes": png.stat().st_size,
                       "sha256": sha256(png)})

    notes = design_notes.build(out / "pdf" / "design-notes.pdf", fonts, brand)

    (out / "checks").mkdir(parents=True, exist_ok=True)
    (out / "checks" / "measurements.json").write_text(json.dumps(measures, indent=2, ensure_ascii=False),
                                                     encoding="utf-8")
    lines = ["ClawForge pid 2686 build report", ""]
    for r in report:
        lines.append(f"{r['format']:10s} {r['px'][0]}x{r['px'][1]} px  layers={r['layers']}  "
                     f"prims={r['prims']}  png={r['png']}  {r['png_bytes'] / 1024:.0f} kB")
    for key, m in measures.items():
        bad = [k for k, v in m["base"].items() if v["inside"] is False]
        bad += [k for k, v in m["swap"].items() if v["inside"] is False]
        lines.append(f"{key}: slots_base={len(m['base'])} slots_swap={len(m['swap'])} "
                     f"outside={bad or 'none'} hash_equal={m['geometry_hash']['base'] == m['geometry_hash']['swap']} "
                     f"title_ratio={m['title_fit']['swap']['ratio']}")
    lines.append("")
    lines.append(f"design-notes.pdf  1 page A4  {notes.stat().st_size / 1024:.1f} kB  bytes={notes.stat().st_size}")
    for row in provenance(fonts):
        lines.append(f"font {row['file']:24s} sha256={row['sha256']}  "
                     f"{row['bytes'] / 1e6:.2f} MB  source={row['source']}")
    (out / "checks" / "build-report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0



if __name__ == "__main__":
    sys.exit(main())