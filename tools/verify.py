"""Print a factual inventory and compliance report for the built deliverables.

    python tools/verify.py
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

from PIL import Image
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "deliverables"
RE_RG = re.compile(rb"(?<![A-Za-z])rg(?![A-Za-z])")
RE_RG_UP = re.compile(rb"(?<![A-Za-z])RG(?![A-Za-z])")
RE_K = re.compile(rb"(?<![A-Za-z])k(?![A-Za-z])")
RE_K_UP = re.compile(rb"(?<![A-Za-z])K(?![A-Za-z])")


def mm(value_pt: float) -> float:
    return round(value_pt / 72.0 * 25.4, 2)


def report_pdf(path: Path) -> None:
    data = path.read_bytes()
    page = PdfReader(str(path)).pages[0]
    media = [float(v) for v in page.mediabox]
    trim = [float(v) for v in page.trimbox]
    print()
    print("== " + path.name + " ==")
    print("size on disk        %s B" % format(len(data), ","))
    print("MediaBox            %.2f x %.2f pt = %s x %s mm" % (media[2] - media[0], media[3] - media[1], mm(media[2] - media[0]), mm(media[3] - media[1])))
    print("TrimBox             %.2f x %.2f pt = %s x %s mm" % (trim[2] - trim[0], trim[3] - trim[1], mm(trim[2] - trim[0]), mm(trim[3] - trim[1])))
    print("TrimBox inset       left %s mm  bottom %s mm" % (mm(trim[0]), mm(trim[1])))
    print("RGB fill ops        %d" % len(RE_RG.findall(data)))
    print("RGB stroke ops      %d" % len(RE_RG_UP.findall(data)))
    print("CMYK fill ops       %d" % len(RE_K.findall(data)))
    print("CMYK stroke ops     %d" % len(RE_K_UP.findall(data)))
    fonts = page.get("/Resources", {}).get("/Font", {})
    for key, ref in fonts.items():
        font = ref.get_object()
        name = str(font.get("/BaseFont"))
        desc = font.get("/FontDescriptor")
        embedded = False
        if desc is not None:
            desc = desc.get_object()
            embedded = "/FontFile2" in desc or "/FontFile3" in desc
        print("font %-8s %-34s embedded=%s" % (key, name, embedded))


def main() -> int:
    print("== deliverables ==")
    total = 0
    for path in sorted(DIST.rglob("*")):
        if not path.is_file():
            continue
        total += 1
        digest = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
        print("%-44s %9s B  sha256:%s" % (path.relative_to(ROOT).as_posix(), format(path.stat().st_size, ","), digest))
    print("files in deliverables/: %d" % total)

    print()
    print("== raster sizes ==")
    for path in sorted((DIST / "png").glob("*.png")):
        with Image.open(path) as im:
            print("%-24s %dx%d px  %s" % (path.name, im.size[0], im.size[1], im.mode))

    for path in sorted((DIST / "pdf").glob("*.pdf")):
        report_pdf(path)

    checks = DIST / "checks" / "measurements.json"
    if checks.is_file():
        data = json.loads(checks.read_text(encoding="utf-8"))
        print()
        print("== replaceable slots, measured on the rendered pixels ==")
        print("%-10s %-8s %-10s %-12s %s" % ("spec", "variant", "slot", "ink px", "inside"))
        for spec, row in data.items():
            for variant in ("base", "swap"):
                for slot, info in row[variant].items():
                    ink = info.get("ink_px")
                    ink_txt = "-" if ink is None else "%dx%d" % (ink[2], ink[3])
                    print("%-10s %-8s %-10s %-12s %s" % (spec, variant, slot, ink_txt, info.get("inside")))
    return 0


if __name__ == "__main__":
    sys.exit(main())

