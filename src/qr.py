"""QR entry graphic - a real, scannable symbol in brand ink."""

from __future__ import annotations

import pathlib

import qrcode
from PIL import Image


def make_qr(payload: str, path: str, ink, paper, px: int = 1024, border: int = 2) -> pathlib.Path:
    qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M,
                       box_size=16, border=border)
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color=ink.hex, back_color=paper.hex).convert("RGB")
    img = img.resize((px, px), Image.NEAREST)
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    img.save(p, format="PNG", optimize=True)
    return p


def decode_check(path: str) -> str | None:
    """Read the payload back if a decoder is available, else None."""
    try:
        from pyzbar.pyzbar import decode  # type: ignore
    except Exception:
        return None
    from PIL import Image

    codes = decode(Image.open(path))
    return codes[0].data.decode("utf-8") if codes else None

