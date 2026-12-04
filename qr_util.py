"""Generate scannable QR codes for FrostFlow labels."""
from __future__ import annotations

from functools import lru_cache

import qrcode
from PIL.Image import Image


def _make_qr(code: str, box_size: int = 1) -> qrcode.QRCode:
    qr = qrcode.QRCode(
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=box_size,
        border=4,
    )
    qr.add_data(code)
    qr.make(fit=True)
    return qr


@lru_cache(maxsize=1024)
def generate_qr_svg(code: str, size: int = 112) -> str:
    """Render a QR code with an opaque, four-module quiet zone."""
    matrix = _make_qr(code).get_matrix()
    side = len(matrix)
    path = "".join(
        f"M{x} {y}h1v1h-1z"
        for y, row in enumerate(matrix)
        for x, dark in enumerate(row)
        if dark
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 {side} {side}" shape-rendering="crispEdges" role="img" aria-label="Mã QR">'
        f'<rect width="{side}" height="{side}" fill="#fff"/>'
        f'<path d="{path}" fill="#000"/></svg>'
    )


def generate_qr_image(code: str, box_size: int = 6) -> Image:
    """Render a QR code for use in a printable label."""
    return _make_qr(code, box_size).make_image().get_image()
