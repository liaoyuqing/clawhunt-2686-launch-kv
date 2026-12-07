"""Deterministic PDF metadata (reproducible builds).

Every PDF this delivery ships carries the same Info dictionary and the same
/CreationDate and /ModDate, so two builds from the same tree are byte-identical.
The timestamp comes from ``SOURCE_DATE_EPOCH`` when it is set; otherwise the
fixed default below is used (2026-01-01 00:00:00 +08:00).
"""

from __future__ import annotations

import datetime
import os
import pathlib
import re

from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject

DEFAULT_SOURCE_DATE_EPOCH = 1_767_196_800  # 2026-01-01T00:00:00+08:00


def source_date_epoch() -> int:
    raw = os.environ.get("SOURCE_DATE_EPOCH", "").strip()
    if raw:
        try:
            return int(raw)
        except ValueError:
            pass
    return DEFAULT_SOURCE_DATE_EPOCH


def pdf_date(epoch: int | None = None) -> str:
    """PDF date string in the fixed +08:00 zone used by the brand calendar."""
    t = source_date_epoch() if epoch is None else epoch
    moment = datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=t, hours=8)
    return f"D:{moment:%Y%m%d%H%M%S}+08'00'"


def metadata(*, title: str, subject: str, author: str = "ClawForge",
             creator: str = "ClawForge build.py",
             producer: str = "ClawForge build.py (ReportLab)") -> dict[str, str]:
    stamp = pdf_date()
    return {
        "/Title": title,
        "/Author": author,
        "/Subject": subject,
        "/Creator": creator,
        "/Producer": producer,
        "/CreationDate": stamp,
        "/ModDate": stamp,
    }


def stamp(path: str | pathlib.Path, **kw) -> pathlib.Path:
    """Rewrite ``path`` with the deterministic Info dictionary."""
    p = pathlib.Path(path)
    reader = PdfReader(str(p))
    writer = PdfWriter()
    for page in reader.pages:
        _drop_preamble_base14(page)
        writer.add_page(page)
    writer.add_metadata(metadata(**kw))
    tmp = p.with_suffix(p.suffix + ".tmp")
    with open(tmp, "wb") as fh:
        writer.write(fh)
    tmp.replace(p)
    return p


def _drop_preamble_base14(page) -> None:
    """Remove reportlab's unused Helvetica preamble so the file has embedded fonts only."""
    resources = page.get("/Resources")
    resources = resources.get_object() if resources is not None else None
    fonts = resources.get("/Font") if resources is not None else None
    fonts = fonts.get_object() if fonts is not None else None
    if not isinstance(fonts, dict) or "/F1" not in fonts:
        return
    base = fonts["/F1"].get_object().get("/BaseFont")
    if str(base) not in ("/Helvetica", "/Arial"):
        return
    content = page.get_contents().get_data()
    stripped = re.sub(rb"BT /F1 [\d.]+ Tf [\d.]+ TL ET\s*", b"", content, count=1)
    if stripped == content:
        return
    stream = DecodedStreamObject()
    stream.set_data(stripped)
    page.replace_contents(stream)
    del fonts[NameObject("/F1")]
