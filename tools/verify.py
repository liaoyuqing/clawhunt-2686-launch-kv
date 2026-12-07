"""Print a factual inventory and compliance report for the built deliverables.

    python tools/verify.py

Exits non-zero when one of the asserted properties does not hold, so the same
command doubles as a machine check next to ``pytest``.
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

EXPECTED = ["png/launch-vertical.png", "png/launch-vertical-swap.png",
            "png/launch-landscape.png", "png/launch-landscape-swap.png",
            "png/launch-square.png", "png/launch-square-swap.png",
            "png/launch-a2.png", "png/launch-a2-swap.png",
            "png/sketch-a.png", "png/sketch-b.png", "png/sketch-c.png",
            "pdf/launch-a2-print-cmyk.pdf", "pdf/launch-a2-print-cmyk-swap.pdf",
            "pdf/design-notes.pdf",
            "previews/swap-compare-vertical.png", "previews/swap-compare-landscape.png",
            "previews/swap-compare-square.png", "previews/swap-compare-a2.png",
            "svg/launch-vertical-base.svg", "svg/launch-vertical-swap.svg",
            "svg/launch-landscape-base.svg", "svg/launch-landscape-swap.svg",
            "svg/launch-square-base.svg", "svg/launch-square-swap.svg",
            "svg/launch-a2-base.svg", "svg/launch-a2-swap.svg",
            "svg/sketch-a.svg", "svg/sketch-b.svg", "svg/sketch-c.svg",
            "checks/build-report.txt", "checks/measurements.json"]

PROBLEMS: list[str] = []


def need(condition: bool, message: str) -> None:
    if not condition:
        PROBLEMS.append(message)


def mm(value_pt: float) -> float:
    return round(value_pt / 72.0 * 25.4, 2)


def raster_images(path: Path) -> int:
    """Count image XObjects reachable from every page (0 = fully vector)."""
    total = 0
    for page in PdfReader(str(path)).pages:
        resources = page.get("/Resources")
        if resources is None:
            continue
        xobjects = resources.get_object().get("/XObject")
        if xobjects is None:
            continue
        if hasattr(xobjects, "get_object"):
            xobjects = xobjects.get_object()
        for ref in xobjects.values():
            obj = ref.get_object()
            if str(obj.get("/Subtype")) == "/Image":
                total += 1
    return total


def fitz_images(path: Path) -> int | None:
    try:
        import fitz  # type: ignore
    except Exception:
        return None
    with fitz.open(str(path)) as doc:
        return sum(len(page.get_images(full=True)) for page in doc)


def report_pdf(path: Path) -> None:
    data = path.read_bytes()
    reader = PdfReader(str(path))
    page = reader.pages[0]
    media = [float(v) for v in page.mediabox]
    trim = [float(v) for v in page.trimbox]
    print()
    print("== " + path.name + " ==")
    print("pages               %d" % len(reader.pages))
    print("size on disk        %s B" % format(len(data), ","))
    print("MediaBox            %.2f x %.2f pt = %s x %s mm" % (media[2] - media[0], media[3] - media[1], mm(media[2] - media[0]), mm(media[3] - media[1])))
    print("TrimBox             %.2f x %.2f pt = %s x %s mm" % (trim[2] - trim[0], trim[3] - trim[1], mm(trim[2] - trim[0]), mm(trim[3] - trim[1])))
    print("TrimBox inset       left %s mm  bottom %s mm" % (mm(trim[0]), mm(trim[1])))
    print("RGB fill ops        %d" % len(RE_RG.findall(data)))
    print("RGB stroke ops      %d" % len(RE_RG_UP.findall(data)))
    print("CMYK fill ops       %d" % len(RE_K.findall(data)))
    print("CMYK stroke ops     %d" % len(RE_K_UP.findall(data)))
    images = raster_images(path)
    fitz_count = fitz_images(path)
    print("raster images       %d (pypdf)%s" % (images, "" if fitz_count is None else "  %d (fitz)" % fitz_count))
    need(len(RE_RG.findall(data)) == 0 and len(RE_RG_UP.findall(data)) == 0,
         path.name + ": RGB operator present")
    need(images == 0, path.name + ": %d raster image(s) embedded" % images)
    need(fitz_count in (None, 0), path.name + ": fitz sees %s raster image(s)" % fitz_count)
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
        need(embedded, "%s: font %s not embedded" % (path.name, name))


def report_design_notes(path: Path) -> None:
    sys.path.insert(0, str(ROOT))
    from src.design_notes import DIRECTIONS

    reader = PdfReader(str(path))
    text = "".join(page.extract_text() or "" for page in reader.pages)
    media = [float(v) for v in reader.pages[0].mediabox]
    print()
    print("== " + path.name + " ==")
    print("pages               %d" % len(reader.pages))
    print("size on disk        %s B" % format(path.stat().st_size, ","))
    print("page size           %s x %s mm (A4 = 210.0 x 297.0)" % (mm(media[2] - media[0]), mm(media[3] - media[1])))
    print("direction paragraphs %s chars" % " / ".join(str(len(body)) for _, body in DIRECTIONS))
    need(len(reader.pages) == 1, "design-notes.pdf is not a single page")
    need(abs(mm(media[2] - media[0]) - 210.0) < 0.3 and abs(mm(media[3] - media[1]) - 297.0) < 0.3,
         "design-notes.pdf is not A4")
    need(all(60 <= len(body) <= 100 for _, body in DIRECTIONS),
         "a direction paragraph is outside 60-100 characters")
    for _, body in DIRECTIONS:
        need(body[:10] in text, "design-notes.pdf text does not contain: " + body[:10])
    need("选定 A" in text or "选定A" in text, "design-notes.pdf misses the selection rationale")


def main() -> int:
    print("== deliverables ==")
    total = 0
    for path in sorted(DIST.rglob("*")):
        if not path.is_file():
            continue
        total += 1
        digest = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
        print("%-44s %9s B  sha256:%s" % (path.relative_to(ROOT).as_posix(), format(path.stat().st_size, ","), digest))
    present = {path.relative_to(DIST).as_posix() for path in DIST.rglob("*") if path.is_file()}
    print("files in deliverables/: %d (expected %d)" % (total, len(EXPECTED)))
    missing = [name for name in EXPECTED if name not in present]
    extra = sorted(present - set(EXPECTED))
    print("missing: %s   unexpected: %s" % (missing or "none", extra or "none"))
    need(not missing, "missing deliverables: " + ", ".join(missing))
    need(total == len(EXPECTED), "deliverables/ holds %d files, expected %d" % (total, len(EXPECTED)))

    print()
    print("== raster sizes ==")
    for path in sorted((DIST / "png").glob("*.png")):
        with Image.open(path) as im:
            print("%-24s %dx%d px  %s" % (path.name, im.size[0], im.size[1], im.mode))

    for path in sorted((DIST / "pdf").glob("*.pdf")):
        if path.name == "design-notes.pdf":
            report_design_notes(path)
        else:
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
                    need(info.get("inside") is not False, "%s/%s/%s outside its slot" % (spec, variant, slot))

    font_lines = [line for line in (DIST / "checks" / "build-report.txt").read_text(encoding="utf-8").splitlines()
                  if line.startswith("font ")]
    if font_lines:
        print()
        print("== font provenance ==")
        for line in font_lines:
            print(line)

    print()
    if PROBLEMS:
        print("FAILED %d check(s):" % len(PROBLEMS))
        for problem in PROBLEMS:
            print(" - " + problem)
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())