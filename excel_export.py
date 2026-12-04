"""
Excel (.xlsx) export utilities using openpyxl (FR-INV-12, FR-MIS-10, FR-MIS-13, NFR-MIS-01, NFR-MIS-03).
"""
from __future__ import annotations

from datetime import datetime
from io import BytesIO
from typing import List, Dict, Any

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment


def build_excel_report(
    title: str,
    headers: List[str],
    rows: List[List[Any]],
    exported_by: str,
    sheet_name: str = "Report",
) -> bytes:
    """Create a formatted .xlsx workbook with Timestamp and Exporter metadata."""
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name[:31]

    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ws.append([f"FROSTFLOW WMS — {title}"])
    ws.append([f"Thời gian xuất (Timestamp): {ts}", f"Người xuất: {exported_by}"])
    ws.append([])

    ws["A1"].font = Font(bold=True, size=14, color="0F172A")
    ws["A2"].font = Font(italic=True, size=10, color="475569")
    ws["B2"].font = Font(italic=True, size=10, color="475569")

    ws.append(headers)
    header_row = 4
    header_fill = PatternFill(start_color="0F4C81", end_color="0F4C81", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=header_row, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for row in rows:
        ws.append(row)

    for col in ws.columns:
        max_len = 0
        col_letter = col[0].column_letter
        for cell in col:
            val = str(cell.value or "")
            if len(val) > max_len:
                max_len = len(val)
        ws.column_dimensions[col_letter].width = min(max(max_len + 4, 14), 45)

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
