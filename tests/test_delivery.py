"""Acceptance checks for the pid 2686 delivery.

Run from the repository root::

    python -m pytest tests -q

The suite reads the built artefacts in ``deliverables/`` and re-derives the scenes in
memory, so a green run proves both the shipped files and the generator agree.
"""

from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src import layout  # noqa: E402
from src import qr  # noqa: E402
from src.brand import Ink, load_brand, load_copy, qr_payloads  # noqa: E402
from src.field import _arc  # noqa: E402
from src.fonts import ensure_weights  # noqa: E402
from src.metrics import TextMetrics  # noqa: E402
from src.prims import Circle, Img, Line, Poly, Rect, Text  # noqa: E402

DIST = ROOT / "deliverables"
SPECS = ("vertical", "landscape", "square", "a2")
EXPECTED_PX = {"vertical": (1080, 1920), "landscape": (1920, 1080), "square": (1080, 1080)}


@pytest.fixture(scope="session")
def brand():
    return load_brand()


@pytest.fixture(scope="session")
def copies():
    return load_copy()


@pytest.fixture(scope="session")
def fonts():
    return ensure_weights()


@pytest.fixture(scope="session")
def metrics(fonts):
    return TextMetrics(fonts)


@pytest.fixture(scope="session")
def scenes(brand, copies, metrics):
    out = {}
    for key in SPECS:
        for variant in ("base", "swap"):
            out[(key, variant)] = layout.build_scene(
                key, brand, copies[variant], metrics, variant=variant,
                name=f"launch-{key}-{variant}")
    return out


def test_deliverable_png_sizes():
    for key in SPECS:
        path = DIST / "png" / f"launch-{key}.png"
        assert path.is_file(), f"missing {path}"
        with Image.open(path) as im:
            if key == "a2":
                assert im.size == (5031, 7087), im.size
            else:
                assert im.size == EXPECTED_PX[key], im.size


def test_a2_is_300dpi_426x600mm():
    fmt = layout.FORMATS["a2"]
    assert fmt.dpi == 300
    assert fmt.bleed_mm == 3.0
    width_mm = fmt.w / fmt.dpi * 25.4
    height_mm = fmt.h / fmt.dpi * 25.4
    assert abs(width_mm - 426.0) < 0.6, width_mm
    assert abs(height_mm - 600.0) < 0.6, height_mm
    assert abs(fmt.bleed_px - 35.43) < 0.1, fmt.bleed_px


def test_screen_formats_are_100_percent_of_spec():
    assert layout.FORMATS["vertical"].w == 1080 and layout.FORMATS["vertical"].h == 1920
    assert layout.FORMATS["landscape"].w == 1920 and layout.FORMATS["landscape"].h == 1080
    assert layout.FORMATS["square"].w == 1080 and layout.FORMATS["square"].h == 1080


def test_every_layer_is_present_in_every_scene(scenes):
    ids = [lid for lid, _ in layout.LAYERS]
    assert "layer-title" in ids and "layer-date" in ids and "layer-qr" in ids and "layer-logo" in ids
    for (key, variant), scene in scenes.items():
        got = [layer.lid for layer in scene.layers]
        assert got == ids, (key, variant, got)


def test_swap_keeps_non_replaceable_geometry_identical(scenes):
    for key in SPECS:
        base = scenes[(key, "base")]
        swap = scenes[(key, "swap")]
        ignore = layout.SWAP_LAYERS
        assert base.geometry_hash(ignore=ignore) == swap.geometry_hash(ignore=ignore), key
        assert base.w == swap.w and base.h == swap.h


def test_swap_title_auto_fits_inside_its_slot(scenes):
    for key in SPECS:
        swap = scenes[(key, "swap")]
        fit = swap.meta["fit"]["title"]
        assert 0.60 <= fit["ratio"] < 1.0, (key, fit)
    vertical = scenes[("vertical", "swap")]
    assert vertical.meta["fit"]["title"]["used"] < vertical.meta["fit"]["title"]["nominal"]


def test_replaceable_layers_are_the_only_ones_that_differ(scenes):
    base = scenes[("vertical", "base")]
    swap = scenes[("vertical", "swap")]
    for layer in base.layers:
        same = layer.describe() == swap.layer(layer.lid).describe()
        if layer.lid in layout.SWAP_LAYERS:
            continue
        assert same, f"{layer.lid} changed although it is not a replaceable layer"


def test_measured_ink_stays_inside_reserved_slots():
    path = DIST / "checks" / "measurements.json"
    assert path.is_file()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert set(data) == set(SPECS)
    for key, row in data.items():
        for variant in ("base", "swap"):
            for slot, info in row[variant].items():
                assert info["inside"] is not False, (key, variant, slot, info)


def test_svg_declares_named_layers_for_every_spec():
    files = sorted((DIST / "svg").glob("*.svg"))
    assert len(files) >= 8
    ns = "{http://www.w3.org/2000/svg}"
    for path in files:
        root_el = ET.parse(path).getroot()
        ids = [g.get("id") for g in root_el.findall(f"{ns}g")]
        for required in ("layer-title", "layer-date", "layer-qr", "layer-logo"):
            assert required in ids, (path.name, required)
        assert root_el.get("width") and root_el.get("height")


def test_svg_text_is_real_text_not_outlines():
    svg = (DIST / "svg" / "launch-vertical-base.svg").read_text(encoding="utf-8")
    assert "会员空间平台" in svg
    assert "扫码进入会员端" in svg
    assert svg.count("<text") >= 6
    assert "font-family=\"Noto Sans SC\"" in svg


def test_pdf_boxes_match_the_print_spec():
    from pypdf import PdfReader

    path = DIST / "pdf" / "launch-a2-print-cmyk.pdf"
    assert path.is_file()
    page = PdfReader(str(path)).pages[0]
    media = [float(v) for v in page.mediabox]
    trim = [float(v) for v in page.trimbox]
    assert abs((media[2] - media[0]) / 72 * 25.4 - 426.0) < 0.2
    assert abs((media[3] - media[1]) / 72 * 25.4 - 600.0) < 0.2
    assert abs((trim[2] - trim[0]) / 72 * 25.4 - 420.0) < 0.2
    assert abs((trim[3] - trim[1]) / 72 * 25.4 - 594.0) < 0.2
    assert abs(trim[0] / 72 * 25.4 - 3.0) < 0.2


def test_pdf_is_cmyk_only():
    data = (DIST / "pdf" / "launch-a2-print-cmyk.pdf").read_bytes()
    assert not re.search(rb"(?<![A-Za-z])rg(?![A-Za-z])", data), "RGB fill operator found"
    assert not re.search(rb"(?<![A-Za-z])RG(?![A-Za-z])", data), "RGB stroke operator found"
    assert re.search(rb"(?<![A-Za-z])k(?![A-Za-z])", data), "no CMYK fill operator"


def test_pdf_embeds_every_font():
    from pypdf import PdfReader

    page = PdfReader(str(DIST / "pdf" / "launch-a2-print-cmyk.pdf")).pages[0]
    fonts = (page.get("/Resources", {}).get("/Font", {}) or {})
    assert fonts, "no fonts declared"
    for key, ref in fonts.items():
        font = ref.get_object()
        descriptor = font.get("/FontDescriptor")
        assert descriptor is not None, f"{key} has no descriptor"
        desc = descriptor.get_object()
        assert "/FontFile2" in desc or "/FontFile3" in desc, f"{key} not embedded"


def test_background_covers_full_page_including_bleed(scenes):
    for key in SPECS:
        scene = scenes[(key, "base")]
        plate = scene.layer("layer-background").prims[0]
        assert isinstance(plate, Rect)
        assert (plate.x, plate.y, plate.w, plate.h) == (0, 0, scene.w, scene.h)
        assert plate.fill is not None


def test_print_marks_stay_inside_the_bleed_band(scenes):
    scene = scenes[("a2", "base")]
    band = scene.meta.get("format_spec", {})
    marks = scene.layer("layer-print-marks").prims
    assert marks, "no printer marks"
    bleed = layout.FORMATS["a2"].bleed_px
    for prim in marks:
        if isinstance(prim, Line):
            for x, y in ((prim.x1, prim.y1), (prim.x2, prim.y2)):
                inside_x = x <= bleed + 0.5 or x >= scene.w - bleed - 0.5
                inside_y = y <= bleed + 0.5 or y >= scene.h - bleed - 0.5
                assert inside_x or inside_y, (x, y)


def test_only_the_qr_layer_holds_raster_images(scenes):
    for (key, variant), scene in scenes.items():
        for layer in scene.layers:
            imgs = [p for p in layer.prims if isinstance(p, Img)]
            if imgs:
                assert layer.lid == "layer-qr", (key, variant, layer.lid)


def test_copy_follows_the_brief(copies):
    base = copies["base"]
    assert base.title_1 + base.title_2 == "会员空间平台正式上线"
    assert len(base.subtitle) <= 24, len(base.subtitle)
    assert base.date == "YYYY.MM.DD"
    assert base.cta == "扫码进入会员端"
    assert copies["swap"].title_1 + copies["swap"].title_2 != base.title_1 + base.title_2
    assert copies["swap"].date != base.date


def test_qr_payloads_are_distinct():
    payloads = qr_payloads()
    assert payloads["payload"] != payloads["payload_swap"]
    assert payloads["payload"].startswith("MEMBER-SPACE-PLATFORM/")


def test_qr_asset_is_a_scannable_symbol(tmp_path, brand):
    payloads = qr_payloads()
    rows = qr.module_rows(payloads["payload"], border=2)
    assert len(rows) >= 21
    assert all(len(row) == len(rows) for row in rows)
    png = qr.make_qr(payloads["payload"], str(tmp_path / "qr.png"),
                     brand.primary, brand.secondary, px=1024, border=2)
    with Image.open(png) as im:
        assert im.size == (1024, 1024)
        assert len(im.convert("RGB").getcolors(maxcolors=1 << 20) or []) <= 2


def _segment_distance(rgb, a, b) -> float:
    ax, ay, az = a
    bx, by, bz = b
    px, py, pz = rgb
    dx, dy, dz = bx - ax, by - ay, bz - az
    denom = dx * dx + dy * dy + dz * dz
    t = 0.0 if denom == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy + (pz - az) * dz) / denom))
    cx, cy, cz = ax + t * dx, ay + t * dy, az + t * dz
    return ((px - cx) ** 2 + (py - cy) ** 2 + (pz - cz) ** 2) ** 0.5


def test_every_colour_is_a_mix_of_the_three_brand_inks(scenes, brand):
    inks = {str(brand.primary.rgb): brand.primary.rgb, str(brand.secondary.rgb): brand.secondary.rgb,
            str(brand.accent.rgb): brand.accent.rgb}
    assert len(inks) == 3
    segments = ((brand.primary.rgb, brand.secondary.rgb), (brand.primary.rgb, brand.accent.rgb),
                (brand.secondary.rgb, brand.accent.rgb), (brand.secondary.rgb, brand.primary.rgb),
                (brand.accent.rgb, brand.primary.rgb), (brand.accent.rgb, brand.secondary.rgb))
    for scene in scenes.values():
        for layer in scene.layers:
            if layer.lid == "layer-print-marks":
                continue  # registration marks are 100 % of all four inks by design
            for prim in layer.prims:
                for ink in (getattr(prim, "fill", None), getattr(prim, "stroke", None),
                            getattr(prim, "ink", None)):
                    if ink is None:
                        continue
                    worst = min(_segment_distance(ink.rgb, a, b) for a, b in segments)
                    assert worst <= 1.6, f"{ink.name} {ink.rgb} is not a mix of the brand inks"


def test_all_inks_stay_under_the_300_percent_ink_limit(scenes):
    seen = {}
    for scene in scenes.values():
        for layer in scene.layers:
            if layer.lid == "layer-print-marks":
                continue
            for prim in layer.prims:
                for ink in (getattr(prim, "fill", None), getattr(prim, "stroke", None),
                            getattr(prim, "ink", None)):
                    if ink is not None:
                        seen[ink.name] = ink.total_ink()
    assert seen
    for name, total in seen.items():
        assert total <= 3.0001, f"{name} needs {total:.2f} of ink"


def test_no_foreign_brand_names_in_copy(copies):
    banned = ("apple", "nike", "adidas", "google", "microsoft", "meta", "amazon", "starbucks",
              "腾讯", "阿里", "淘宝", "支付宝", "微信", "抖音", "京东", "美团", "百度", "字节")
    text = " ".join(getattr(copies[v], field) for v in ("base", "swap")
                    for field in ("title_1", "title_2", "subtitle", "date", "cta", "logo_text",
                                  "eyebrow", "footer")).lower()
    for word in banned:
        assert word not in text, word


def test_no_photographic_assets_in_the_repository():
    photos = [p for p in ROOT.rglob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".heic", ".webp")]
    assert photos == [], photos


def test_every_text_box_sits_inside_the_canvas(scenes, metrics, fonts):
    for (key, variant), scene in scenes.items():
        for layer in scene.layers:
            for prim in layer.prims:
                if not isinstance(prim, Text):
                    continue
                box = metrics.box(prim.s, prim.x, prim.y, prim.size, prim.weight, prim.anchor,
                                  prim.tracking)
                assert box[0] >= -2, (key, variant, prim.s, box)
                assert box[0] + box[2] <= scene.w + 2, (key, variant, prim.s, box)
                assert box[1] >= -2, (key, variant, prim.s, box)
                assert box[1] + box[3] <= scene.h + 2, (key, variant, prim.s, box)


def test_three_sketch_directions_exist_and_differ():
    names = ["sketch-a.png", "sketch-b.png", "sketch-c.png"]
    sizes = []
    for name in names:
        path = DIST / "png" / name
        assert path.is_file(), name
        sizes.append(path.stat().st_size)
    assert len(set(sizes)) == 3, "the three sketches look identical in weight"

def test_print_pdf_carries_no_raster_images():
    """The QR is redrawn as CMYK squares, so the print masters stay vector."""
    for name in ("launch-a2-print-cmyk.pdf", "launch-a2-print-cmyk-swap.pdf"):
        path = DIST / "pdf" / name
        assert path.is_file(), name
        from pypdf import PdfReader

        count = 0
        for page in PdfReader(str(path)).pages:
            xobjects = (page.get("/Resources", {}) or {}).get("/XObject") or {}
            if hasattr(xobjects, "get_object"):
                xobjects = xobjects.get_object()
            for ref in xobjects.values():
                if str(ref.get_object().get("/Subtype")) == "/Image":
                    count += 1
        assert count == 0, (name, count)


def test_print_pdf_qr_is_pure_k_vector():
    from src.qr import module_rows

    rows = module_rows(qr_payloads()["payload"])
    assert len(rows) >= 21 and all(isinstance(c, bool) for row in rows for c in row)
    data = (DIST / "pdf" / "launch-a2-print-cmyk.pdf").read_bytes()
    assert b"0 0 0 1 k" in data, "vector QR squares are not drawn in 100 % K"


def test_the_one_page_design_note_ships_with_the_artwork():
    from pypdf import PdfReader

    from src.design_notes import DIRECTIONS

    path = DIST / "pdf" / "design-notes.pdf"
    assert path.is_file()
    reader = PdfReader(str(path))
    assert len(reader.pages) == 1
    media = [float(v) for v in reader.pages[0].mediabox]
    assert abs((media[2] - media[0]) / 72 * 25.4 - 210.0) < 0.3
    assert abs((media[3] - media[1]) / 72 * 25.4 - 297.0) < 0.3
    assert len(DIRECTIONS) == 3
    for name, body in DIRECTIONS:
        assert 60 <= len(body) <= 100, (name, len(body))
    text = "".join(page.extract_text() or "" for page in reader.pages)
    for _, body in DIRECTIONS:
        assert body[:10] in text
    assert "选定 A" in text or "选定A" in text


def test_deliverables_folder_holds_the_full_manifest():
    from tools.verify import EXPECTED

    present = {p.relative_to(DIST).as_posix() for p in DIST.rglob("*") if p.is_file()}
    assert present == set(EXPECTED), (sorted(present - set(EXPECTED)), sorted(set(EXPECTED) - present))
    assert len(EXPECTED) == 31
