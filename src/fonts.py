"""Font resolution and weight instancing.

The artwork uses Noto Sans SC (SIL OFL 1.1) - a commercial-use open-source CJK
sans, as required by the launch-material base specification.  The two
static weights used by the artwork (400/700) are committed under ``fonts/``
together with the OFL licence, so a clone builds without any system font.  If a
machine only has the variable font, the build instantiates 400/700 once and
reuses them from the ``build/fonts`` cache.
"""

from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "build" / "fonts"
LAST_SOURCE: dict[str, str] = {}

WEIGHTS = {"regular": 400, "bold": 700}
VARIABLE_NAMES = ("NotoSansSC-VF.ttf", "SourceHanSansCN-VF.ttf", "NotoSansCJKsc-VF.otf")
STATIC_NAMES = {
    "regular": ("NotoSansSC-Regular.ttf", "NotoSansSC-Regular.otf"),
    "bold": ("NotoSansSC-Bold.ttf", "NotoSansSC-Bold.otf"),
}


def _candidate_dirs() -> list[Path]:
    dirs: list[Path] = []
    override = os.environ.get("NOTO_SC_DIR")
    if override:
        dirs.append(Path(override))
    dirs.append(ROOT / "fonts")
    windir = os.environ.get("WINDIR")
    if windir:
        dirs.append(Path(windir) / "Fonts")
    local = os.environ.get("LOCALAPPDATA")
    if local:
        dirs.append(Path(local) / "Microsoft" / "Windows" / "Fonts")
    return dirs


def find_source_font() -> Path:
    override = os.environ.get("NOTO_SC_FONT")
    if override:
        path = Path(override)
        if path.is_file():
            return path
        if path.is_dir():
            for name in VARIABLE_NAMES + STATIC_NAMES["regular"] + STATIC_NAMES["bold"]:
                if (path / name).is_file():
                    return path / name
    for directory in _candidate_dirs():
        for name in VARIABLE_NAMES + STATIC_NAMES["regular"] + STATIC_NAMES["bold"]:
            candidate = directory / name
            if candidate.is_file():
                return candidate
    raise FileNotFoundError(
        "Noto Sans SC was not found. Install it (SIL OFL 1.1) or point NOTO_SC_FONT "
        "at a NotoSansSC-VF.ttf / NotoSansSC-*.ttf file."
    )


def _has_variable_axis(path: Path, tag: str = "wght") -> bool:
    font = TTFont(str(path), lazy=True)
    try:
        if "fvar" not in font:
            return False
        return any(axis.axisTag == tag for axis in font["fvar"].axes)
    finally:
        font.close()


def _relabel(font: TTFont, weight: str) -> None:
    """Fix the name table of a variable-font instance.

    The variable source carries the default instance name (Thin), so an
    instance saved as-is would still call itself Thin in a print PDF.  Only
    the subfamily / full / PostScript names change: the family stays Noto Sans
    SC, as the licence and the brand spec require.
    """
    label = "Bold" if weight == "bold" else "Regular"
    full = "Noto Sans SC Bold" if weight == "bold" else "Noto Sans SC"
    ps = "NotoSansSC-Bold" if weight == "bold" else "NotoSansSC-Regular"
    values = {2: label, 4: full, 6: ps, 16: "Noto Sans SC", 17: label}
    names = font["name"]
    for name_id, value in values.items():
        for rec in [r for r in names.names if r.nameID == name_id]:
            names.setName(value, name_id, rec.platformID, rec.platEncID, rec.langID)


def ensure_weights(verbose: bool = False) -> dict[str, Path]:
    """Return ``{"regular": path, "bold": path}``.

    When the repository ships the two static instances under ``fonts/`` those
    files are used as-is, so the build never depends on a system installation.
    A machine that only has the variable font still works: the 400/700 instances
    are generated once into ``build/fonts`` and reused from there.
    """
    source = find_source_font()
    LAST_SOURCE.clear()
    out: dict[str, Path] = {}
    variable = _has_variable_axis(source)
    repo_fonts = (ROOT / "fonts").resolve()
    if not variable:
        # Static install (the repository's fonts/ directory): reuse the file if
        # its name matches, otherwise the same face serves both weights.
        for weight in WEIGHTS:
            fallback = [source.parent / n for n in STATIC_NAMES[weight]]
            chosen = next((p for p in fallback if p.is_file()), None)
            if chosen is None:
                chosen = source if weight == "regular" else out["regular"]
            out[weight] = chosen
            LAST_SOURCE[weight] = "repo" if chosen.resolve().parent == repo_fonts else "static"
        return out
    CACHE.mkdir(parents=True, exist_ok=True)
    for weight, value in WEIGHTS.items():
        target = CACHE / f"NotoSansSC-{weight.capitalize()}.ttf"
        if target.is_file() and target.stat().st_mtime >= source.stat().st_mtime:
            out[weight] = target
            LAST_SOURCE[weight] = "cache"
            continue
        if verbose:
            print(f"instance {source.name} wght={value} -> {target.name}", flush=True)
        font = TTFont(str(source))
        instance = instantiateVariableFont(font, {"wght": value})
        _relabel(instance, weight)
        instance.save(str(target))
        font.close()
        out[weight] = target
        LAST_SOURCE[weight] = "instanced"
    return out


def provenance(fonts: dict[str, Path]) -> list[dict]:
    """Name, SHA-256, size and where each weight came from, for the build log."""
    rows = []
    for weight in ("regular", "bold"):
        path = fonts[weight]
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        rows.append({"weight": weight, "file": path.name, "sha256": digest,
                     "bytes": path.stat().st_size, "source": LAST_SOURCE.get(weight, "?")})
    return rows


if __name__ == "__main__":
    paths = ensure_weights(verbose=True)
    for name, path in paths.items():
        print(f"{name}: {path} ({path.stat().st_size / 1e6:.1f} MB)")
    sys.exit(0)
