"""Gera os ícones PNG, ICO e ICNS a partir do SVG, usando o PySide6 do projeto."""

from __future__ import annotations

import os
import struct
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer


def render_png(renderer: QSvgRenderer, size: int) -> bytes:
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    renderer.render(painter)
    painter.end()
    encoded = QByteArray()
    buffer = QBuffer(encoded)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(buffer, "PNG"):
        raise RuntimeError(f"Não foi possível renderizar o ícone de {size} pixels.")
    return bytes(encoded)


def main() -> None:
    app = QGuiApplication.instance() or QGuiApplication([])
    assets = Path(__file__).resolve().parents[1] / "assets"
    renderer = QSvgRenderer(str(assets / "http-tester.svg"))
    if not renderer.isValid():
        raise ValueError("O SVG do aplicativo é inválido.")
    sizes = (16, 24, 32, 48, 64, 128, 256, 512, 1024)
    pngs = {size: render_png(renderer, size) for size in sizes}
    (assets / "http-tester.png").write_bytes(pngs[512])

    windows_sizes = sizes[:7]
    entries = bytearray()
    image_data = bytearray()
    offset = 6 + 16 * len(windows_sizes)
    for size in windows_sizes:
        png = pngs[size]
        dimension = size if size < 256 else 0
        entries.extend(
            struct.pack("<BBBBHHII", dimension, dimension, 0, 0, 1, 32, len(png), offset)
        )
        image_data.extend(png)
        offset += len(png)
    (assets / "http-tester.ico").write_bytes(
        struct.pack("<HHH", 0, 1, len(windows_sizes)) + entries + image_data
    )

    chunks = bytearray()
    mac_sizes = ((b"ic07", 128), (b"ic08", 256), (b"ic09", 512), (b"ic10", 1024))
    for code, size in mac_sizes:
        png = pngs[size]
        chunks.extend(code + struct.pack(">I", len(png) + 8) + png)
    (assets / "http-tester.icns").write_bytes(
        b"icns" + struct.pack(">I", len(chunks) + 8) + chunks
    )


if __name__ == "__main__":
    main()
