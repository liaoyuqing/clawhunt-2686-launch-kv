"""Reproducibility evidence: two clean builds must be byte-identical.

The review gate asks for proof, not prose: this test builds the whole delivery
twice into separate temporary folders and compares sha256 of the print masters,
the one-page design note and the four launch PNGs.  It also pins the Info
dictionary dates, because /CreationDate is the classic source of drift.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARTEFACTS = (
    "pdf/launch-a2-print-cmyk.pdf",
    "pdf/launch-a2-print-cmyk-swap.pdf",
    "pdf/design-notes.pdf",
    "png/launch-vertical.png",
    "png/launch-landscape.png",
    "png/launch-square.png",
    "png/launch-a2.png",
)
FIXED_DATE = "D:20260101000000+08'00'"


def _build(out: Path) -> None:
    env = dict(os.environ)
    env.pop("SOURCE_DATE_EPOCH", None)  # the default constant must be enough
    subprocess.run([sys.executable, "-m", "src.build", "--out", str(out)],
                   cwd=ROOT, env=env, check=True, capture_output=True)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_two_clean_builds_are_byte_identical(tmp_path):
    first, second = tmp_path / "first", tmp_path / "second"
    _build(first)
    _build(second)
    for rel in ARTEFACTS:
        assert _sha(first / rel) == _sha(second / rel), rel

    from pypdf import PdfReader

    for rel in ("pdf/launch-a2-print-cmyk.pdf", "pdf/design-notes.pdf"):
        info = PdfReader(str(first / rel)).metadata
        assert info["/CreationDate"] == FIXED_DATE
        assert info["/ModDate"] == FIXED_DATE
        assert info["/Producer"] == "ClawForge build.py (ReportLab)"
        assert info["/Creator"] == "ClawForge build.py"
        assert info["/Author"] == "ClawForge"

    # Fonts are embedded in a fixed weight order, so the subset list is stable.
    page = PdfReader(str(first / "pdf/design-notes.pdf")).pages[0]
    fonts = page["/Resources"]["/Font"]
    subset_names = [str(v.get_object()["/BaseFont"]) for v in fonts.values()]
    assert any(n.endswith("+NotoSansSC-Regular") for n in subset_names)
    assert any(n.endswith("+NotoSansSC-Bold") for n in subset_names)
    assert not any("Helvetica" in n for n in subset_names)
