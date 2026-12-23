"""Generate printable QR codes locally, without external services or packages."""
from __future__ import annotations

import struct
import zlib

from .vendor.qrcodegen import QrCode


def _chunk(kind: bytes, payload: bytes) -> bytes:
    return (struct.pack(">I", len(payload)) + kind + payload
            + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF))


def render_qr_png(url: str) -> bytes:
    """Return a high-resolution black-and-white PNG with a QR quiet zone."""
    matrix = QrCode.encode_text(url, QrCode.Ecc.QUARTILE)
    size = matrix.get_size()
    scale, border = 16, 4
    width = (size + 2 * border) * scale
    quiet = b"\xff" * (border * scale)
    blank = b"\x00" + b"\xff" * width  # PNG filter byte, grayscale pixels
    rows = bytearray(blank * (border * scale))
    for y in range(size):
        modules = b"".join(b"\x00" * scale if matrix.get_module(x, y)
                           else b"\xff" * scale for x in range(size))
        row = b"\x00" + quiet + modules + quiet
        rows.extend(row * scale)
    rows.extend(blank * (border * scale))
    return (b"\x89PNG\r\n\x1a\n"
            + _chunk(b"IHDR", struct.pack(">IIBBBBB", width, width, 8, 0, 0, 0, 0))
            + _chunk(b"IDAT", zlib.compress(rows, 9))
            + _chunk(b"IEND", b""))
