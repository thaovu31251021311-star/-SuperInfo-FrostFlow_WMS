"""
Read-only PDF export utilities using Pillow (FR-OUT-06, FR-INV-14, FR-MIS-10, FR-MIS-13, NFR-MIS-01).
Renders Vietnamese Unicode text onto locked image-based PDF pages with Timestamp & Audit watermark.
"""
from __future__ import annotations

from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import List
from PIL import Image, ImageDraw, ImageFont

from qr_util import generate_qr_image


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\segoeuib.ttf"]
        if bold
        else [r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\tahoma.ttf"]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def build_locked_pdf(
    title: str,
    subtitle: str,
    columns: List[str],
    rows: List[List[str]],
    exported_by: str,
    footer_note: str = "Tài liệu chỉ đọc (Read-only locked PDF) — Hệ thống Quản lý Kho lạnh FrostFlow WMS",
    *,
    qr_code: str = "",
) -> bytes:
    """Render structured report/label/certificate into a multi-page non-editable PDF."""
    width, height = 1240, 1754  # A4 @ 150 DPI
    margin = 60
    font_h1 = _load_font(28, bold=True)
    font_h2 = _load_font(17, bold=False)
    font_th = _load_font(16, bold=True)
    font_td = _load_font(15, bold=False)
    font_small = _load_font(13, bold=False)

    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    rows_per_page = 26
    chunks = [rows[i : i + rows_per_page] for i in range(0, max(1, len(rows)), rows_per_page)]
    pages: List[Image.Image] = []

    col_count = max(1, len(columns))
    table_w = width - 2 * margin
    col_w = table_w / col_count

    for p_idx, chunk in enumerate(chunks, start=1):
        img = Image.new("RGB", (width, height), "#FFFFFF")
        draw = ImageDraw.Draw(img)

        # Top header bar
        draw.rectangle([0, 0, width, 130], fill="#0F2942")
        draw.text((margin, 28), f"FROSTFLOW WMS — {title}", fill="#FFFFFF", font=font_h1)
        draw.text((margin, 74), subtitle, fill="#CBD5E1", font=font_h2)

        # Timestamp & Audit seal
        draw.rectangle([margin, 150, width - margin, 200], fill="#F1F5F9", outline="#CBD5E1")
        draw.text(
            (margin + 14, 165),
            f"Timestamp: {ts}   |   Người xuất: {exported_by}   |   Trang {p_idx}/{len(chunks)}   |   [KHÓA CHỈNH SỬA]",
            fill="#1E293B",
            font=font_small,
        )

        # Table header
        y = 225
        draw.rectangle([margin, y, width - margin, y + 42], fill="#1E3A5F")
        for c_idx, col_name in enumerate(columns):
            x = margin + c_idx * col_w + 10
            draw.text((x, y + 11), str(col_name)[:28], fill="#FFFFFF", font=font_th)
        y += 42

        # Rows
        for r_idx, row in enumerate(chunk):
            bg = "#FFFFFF" if r_idx % 2 == 0 else "#F8FAFC"
            draw.rectangle([margin, y, width - margin, y + 46], fill=bg, outline="#E2E8F0")
            for c_idx in range(col_count):
                val = str(row[c_idx]) if c_idx < len(row) else ""
                x = margin + c_idx * col_w + 10
                draw.text((x, y + 13), val[:34], fill="#0F172A", font=font_td)
            y += 46

        if qr_code and p_idx == 1:
            qr_image = generate_qr_image(qr_code)
            img.paste(qr_image, (margin, y + 16))

        # Footer watermark
        draw.line([margin, height - 80, width - margin, height - 80], fill="#CBD5E1", width=1)
        draw.text((margin, height - 62), footer_note, fill="#64748B", font=font_small)
        pages.append(img)

    buf = BytesIO()
    pages[0].save(buf, format="PDF", save_all=True, append_images=pages[1:])
    return buf.getvalue()
