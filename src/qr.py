"""QR entry graphic - a real, scannable symbol in brand ink."""

from __future__ import annotations

import pathlib
from dataclasses import dataclass

import qrcode
from PIL import Image


@dataclass(frozen=True)
class QrArt:
    """A rendered QR bitmap plus the module matrix the print renderer draws."""

    path: str
    rows: tuple[tuple[bool, ...], ...]
    quiet: int

    @property
    def modules(self) -> int:
        return len(self.rows)


def _code(payload: str, border: int) -> qrcode.QRCode:
    qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M,
                       box_size=16, border=border)
    qr.add_data(payload)
    qr.make(fit=True)
    return qr


def make_qr(payload: str, path: str, ink, paper, px: int = 1024, border: int = 2) -> pathlib.Path:
    qr = _code(payload, border)
    img = qr.make_image(fill_color=ink.hex, back_color=paper.hex).convert("RGB")
    img = img.resize((px, px), Image.NEAREST)
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    img.save(p, format="PNG", optimize=True)
    return p


def module_rows(payload: str, border: int = 2) -> tuple[tuple[bool, ...], ...]:
    """Dark/light grid of the symbol, quiet zone excluded (see ``quiet``)."""
    qr = _code(payload, border)
    return tuple(tuple(bool(cell) for cell in row) for row in qr.modules)


def qr_art(payload: str, path: str, ink, paper, px: int = 1024,
           border: int = 2) -> QrArt:
    """Render the PNG for screen use and keep the matrix for the print PDF."""
    p = make_qr(payload, path, ink, paper, px=px, border=border)
    return QrArt(str(p), module_rows(payload, border), border)


def decode_check(path: str) -> str | None:
    """Read the payload back if a decoder is available, else None."""
    try:
        from pyzbar.pyzbar import decode  # type: ignore
    except Exception:
        return None
    from PIL import Image

    codes = decode(Image.open(path))
    return codes[0].data.decode("utf-8") if codes else None
