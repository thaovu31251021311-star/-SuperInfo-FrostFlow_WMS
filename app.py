"""
FrostFlow WMS — Starlette Web Server & REST APIs for Manager Web Dashboard and Staff Mobile App.
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import csv
from datetime import datetime
import html
from io import BytesIO, StringIO
import os
from pathlib import Path
from typing import Optional

from openpyxl import load_workbook
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles
import uvicorn

from excel_export import build_excel_report
from models import FrostFlowStore, ROLE_LABELS, UserAccount
from pdf_export import build_locked_pdf

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"

store = FrostFlowStore()


def _extract_token(request: Request) -> Optional[str]:
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[7:].strip()
    return request.query_params.get("token")


def _current_user(request: Request, touch: bool = True) -> Optional[UserAccount]:
    return store.get_session_user(_extract_token(request), touch=touch)


def _err(msg: str, status_code: int = 400) -> JSONResponse:
    return JSONResponse({"status": "error", "message": msg}, status_code=status_code)


def _sync_base_url(request: Request) -> None:
    proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip() or request.url.scheme
    host = request.headers.get("x-forwarded-host", "").split(",")[0].strip() or request.headers.get("host") or request.url.netloc
    if host:
        store.public_base_url = f"{proto}://{host}".rstrip("/")


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------
async def dashboard_page(request: Request) -> HTMLResponse:
    _sync_base_url(request)
    return HTMLResponse((TEMPLATES_DIR / "dashboard.html").read_text(encoding="utf-8"))


async def mobile_page(request: Request) -> HTMLResponse:
    _sync_base_url(request)
    return HTMLResponse((TEMPLATES_DIR / "mobile.html").read_text(encoding="utf-8"))


async def api_qr_svg(request: Request) -> Response:
    """On-demand QR SVG endpoint so list queries stay <50ms even with 1,000+ lots."""
    _sync_base_url(request)
    from qr_util import generate_qr_svg
    kind = request.query_params.get("type", "lot").strip().lower()
    code = request.query_params.get("code", "").strip()
    target = f"{store.public_base_url}/qr?type={kind}&code={code}" if store.public_base_url else code
    svg = generate_qr_svg(target, 160)
    return Response(content=svg, media_type="image/svg+xml")


async def qr_info_page(request: Request) -> HTMLResponse:
    """Public QR landing card shown when scanning any FrostFlow QR on a phone camera."""
    _sync_base_url(request)
    kind = request.query_params.get("type", "").strip().lower()
    code = request.query_params.get("code", "").strip()
    title = "Thông tin Mã QR — FrostFlow WMS"
    badge = "FROSTFLOW WMS"
    rows: list[tuple[str, str]] = []

    if kind == "bin":
        clean_id = code.replace("QR-BIN-", "").strip().upper()
        if clean_id in store.bins:
            m = store.get_bin_metrics(clean_id)
            title = f"Vị trí Ô kệ {m['id']}"
            badge = f"Khu {m['zone_id']} • Dãy {m['row_num']} • Tầng {m['level_num']}"
            lots_str = ", ".join(f"{l['lot_code']} ({l['sku_name']}, {l['weight_kg']} kg)" for l in m["lots"]) or "Ô trống"
            rows = [
                ("Mã QR vị trí", m["qr_code"]),
                ("Nhiệt độ hiện tại", f"{m['current_temp']}°C"),
                ("Sức chứa", f"{m['used_weight_kg']} / {m['max_weight_kg']} kg ({m['fill_pct']}%)"),
                ("Trạng thái ô", m["status"]),
                ("Lô hàng đang lưu", lots_str),
            ]
    elif kind == "lot":
        lot = next((l for l in store.lots.values() if l.lot_code == code), None)
        asn = next((a for a in store.asns.values() if a.lot_code == code), None)
        if lot:
            sku = store.skus.get(lot.sku_code)
            title = f"Lô hàng {lot.lot_code}"
            badge = f"Tồn kho • {lot.status}"
            rows = [
                ("Mã lô", lot.lot_code),
                ("Sản phẩm (SKU)", f"{lot.sku_code} — {sku.name if sku else lot.sku_code}"),
                ("Vị trí lưu kho", lot.bin_id),
                ("Khối lượng tồn", f"{lot.weight_kg} kg"),
                ("Hạn sử dụng", lot.expiry_date),
                ("Ngày nhập", lot.inbound_date),
            ]
        elif asn:
            sku = store.skus.get(asn.sku_code)
            title = f"Lô nhập {asn.lot_code}"
            badge = f"ASN {asn.asn_code} • {asn.status}"
            rows = [
                ("Mã lô", asn.lot_code),
                ("Mã ASN", asn.asn_code),
                ("Nhà cung cấp", asn.supplier),
                ("Sản phẩm (SKU)", f"{asn.sku_code} — {sku.name if sku else asn.sku_code}"),
                ("Khối lượng", f"{asn.received_weight_kg or asn.expected_weight_kg} kg"),
                ("Nhiệt độ yêu cầu", f"{asn.req_temp_min}~{asn.req_temp_max}°C"),
                ("Hạn sử dụng", asn.expiry_date),
            ]
    elif kind == "order":
        order = next((o for o in store.orders.values() if o.tracking_code == code or o.order_code == code), None)
        if order:
            sku = store.skus.get(order.sku_code)
            title = f"Tem Vận chuyển {order.tracking_code or order.order_code}"
            badge = f"Đơn xuất {order.order_code} • {order.status}"
            rows = [
                ("Mã vận đơn", order.tracking_code or "--"),
                ("Mã đơn xuất", order.order_code),
                ("Khách hàng", order.customer_name),
                ("Sản phẩm (SKU)", f"{order.sku_code} — {sku.name if sku else order.sku_code}"),
                ("Khối lượng xuất", f"{order.requested_weight_kg} kg"),
                ("Trạng thái", order.status),
            ]

    if not rows:
        rows = [("Mã tra cứu", code or "--"), ("Thông báo", "Không tìm thấy dữ liệu hoặc phiên dữ liệu mẫu vừa khởi động lại.")]

    rows_html = "".join(
        f'<div class="kv"><span>{html.escape(k)}</span><strong>{html.escape(v)}</strong></div>'
        for k, v in rows
    )
    page_html = f"""<!DOCTYPE html>
<html lang="vi"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>{html.escape(title)}</title>
<style>
body{{margin:0;padding:20px;font-family:Inter,system-ui,sans-serif;background:#f1f5f9;color:#0f172a;display:flex;justify-content:center;align-items:center;min-height:100vh;box-sizing:border-box;}}
.card{{width:100%;max-width:440px;background:#fff;border:1px solid #e2e8f0;border-radius:16px;padding:22px;box-shadow:0 12px 32px rgba(15,23,42,.08);}}
.badge{{display:inline-block;padding:4px 10px;border-radius:999px;background:#e0f2fe;color:#0e7490;font-size:12px;font-weight:700;margin-bottom:8px;}}
h1{{margin:0 0 14px;font-size:20px;color:#0e7490;}}
.kv{{display:flex;justify-content:space-between;gap:12px;padding:10px 0;border-bottom:1px solid #f1f5f9;font-size:14px;}}
.kv span{{color:#64748b;flex-shrink:0;}}
.kv strong{{text-align:right;word-break:break-word;}}
.btn{{display:block;margin-top:18px;text-align:center;padding:11px;border-radius:10px;background:#0e7490;color:#fff;text-decoration:none;font-weight:700;font-size:14px;}}
</style></head>
<body><div class="card"><div class="badge">{html.escape(badge)}</div><h1>{html.escape(title)}</h1>{rows_html}<a class="btn" href="/">Mở hệ thống FrostFlow WMS</a></div></body></html>"""
    return HTMLResponse(page_html)


# ---------------------------------------------------------------------------
# Auth APIs (FR-MIS-17, NFR-MIS-04, NFR-MIS-08)
# ---------------------------------------------------------------------------
async def api_login(request: Request) -> JSONResponse:
    data = await request.json()
    try:
        sess = store.login(data.get("username", "").strip(), data.get("password", ""))
        u = store.users[sess.user_id]
        return JSONResponse({
            "status": "ok",
            "token": sess.token,
            "user": {
                "id": u.id,
                "username": u.username,
                "full_name": u.full_name,
                "role": u.role,
                "role_label": ROLE_LABELS.get(u.role, u.role),
            },
            "timeout_minutes": store.session_timeout_minutes,
        })
    except PermissionError as exc:
        return _err(str(exc), 403)
    except ValueError as exc:
        return _err(str(exc), 401)


async def api_logout(request: Request) -> JSONResponse:
    tok = _extract_token(request)
    if tok:
        store.logout(tok)
    return JSONResponse({"status": "ok"})


async def api_demo_accounts(request: Request) -> JSONResponse:
    return JSONResponse({
        "accounts": [
            {"username": u.username, "full_name": u.full_name, "role": u.role, "role_label": ROLE_LABELS.get(u.role, u.role)}
            for u in store.users.values()
        ]
    })


# ---------------------------------------------------------------------------
# Dashboard Snapshot & Search
# ---------------------------------------------------------------------------
async def api_dashboard(request: Request) -> JSONResponse:
    _sync_base_url(request)
    is_bg = request.query_params.get("bg") == "1"
    user = _current_user(request, touch=not is_bg)
    if not user:
        return _err("Phiên đăng nhập đã hết hạn hoặc chưa đăng nhập.", 401)
    return JSONResponse(store.get_snapshot(user))


async def api_search_inventory(request: Request) -> JSONResponse:
    user = _current_user(request)
    if not user:
        return _err("Chưa đăng nhập.", 401)
    q = request.query_params.get("q", "")
    zone_id = request.query_params.get("zone_id", "")
    rows = store.search_inventory(q, zone_id)
    store.log_audit(user, "Inventory", "Tra cứu tồn kho (FR-INV-13)", q or "ALL", f"Tìm thấy {len(rows)} bản ghi")
    return JSONResponse({"rows": rows})


async def api_trace_lot(request: Request) -> JSONResponse:
    user = _current_user(request)
    if not user:
        return _err("Chưa đăng nhập.", 401)
    q = request.query_params.get("q", "").strip().lower()
    emp = request.query_params.get("user", "").strip().lower()
    act = request.query_params.get("action", "").strip().lower()
    logs = []
    for entry in store.audit_logs:
        if q and q not in entry.target_id.lower() and q not in entry.detail.lower():
            continue
        if emp and emp not in entry.username.lower():
            continue
        if act and act not in entry.action.lower() and act not in entry.module.lower():
            continue
        logs.append({
            "id": entry.id,
            "timestamp": entry.timestamp,
            "username": entry.username,
            "role": entry.role,
            "module": entry.module,
            "action": entry.action,
            "target_id": entry.target_id,
            "detail": entry.detail,
        })
    return JSONResponse({"logs": logs[:100]})


# ---------------------------------------------------------------------------
# Inbound Module APIs (FR-IN-01 .. FR-IN-13)
# ---------------------------------------------------------------------------
async def api_asn_create(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        return JSONResponse({"status": "ok", "asn": store.create_asn(user, data)})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_asn_import(request: Request) -> JSONResponse:
    """FR-IN-01: Import ASN from CSV or XLSX upload."""
    user = _current_user(request)
    try:
        store.require_roles(user, {"admin", "manager", "receiver"})
        form = await request.form()
        up = form.get("file")
        if not up:
            return _err("Vui lòng chọn tệp CSV hoặc XLSX.")
        content = await up.read()
        fname = (up.filename or "").lower()
        rows_data = []
        if fname.endswith(".csv"):
            reader = csv.DictReader(StringIO(content.decode("utf-8-sig")))
            rows_data = list(reader)
        elif fname.endswith(".xlsx"):
            wb = load_workbook(BytesIO(content))
            ws = wb.active
            headers = [str(c.value).strip() for c in next(ws.iter_rows(min_row=1, max_row=1))]
            for r in ws.iter_rows(min_row=2, values_only=True):
                if any(r):
                    rows_data.append(dict(zip(headers, r)))
        else:
            return _err("Định dạng tệp không hợp lệ. Chỉ hỗ trợ .csv hoặc .xlsx.")

        created = []
        for idx, row in enumerate(rows_data, start=1):
            created.append(store.create_asn(user, {
                "supplier": str(row.get("supplier", "NCC Import")),
                "sku_code": str(row.get("sku_code", "")),
                "expected_weight_kg": float(row.get("expected_weight_kg", 0)),
                "expected_pallets": int(row.get("expected_pallets", 1)),
                "pallet_volume_m3": float(row.get("pallet_volume_m3", 1.5)),
                "expiry_date": str(row.get("expiry_date", "2027-01-30"))[:10],
            }))
        return JSONResponse({"status": "ok", "imported": len(created)})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(f"Lỗi import ASN: {exc}", 400)


async def api_asn_reprint(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        return JSONResponse({"status": "ok", **store.reprint_asn_qr(user, data["asn_id"])})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_asn_match(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        res = store.match_asn_receiving(
            user,
            data["asn_ref"],
            float(data["actual_weight"]),
            data.get("actual_sku", ""),
            data.get("note", ""),
        )
        return JSONResponse({"status": "ok", "asn": res})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_asn_qc(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        res = store.perform_qc(
            user,
            data["asn_id"],
            float(data["core_temp"]),
            bool(data.get("packaging_ok", True)),
            data.get("defect_type", ""),
            data.get("defect_scope", "toan_phan"),
            float(data.get("defect_weight_kg", 0)),
            data.get("defect_note", ""),
        )
        return JSONResponse(res)
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_asn_quarantine_decide(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        return JSONResponse({"status": "ok", "asn": store.decide_quarantine_asn(user, data["asn_id"], data["decision"])})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_putaway_suggest(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        return JSONResponse(store.suggest_and_reserve_putaway(user, data["asn_id"], reserve_top1=bool(data.get("reserve", True))))
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_putaway_release(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        store.release_reservation(user, data["bin_id"])
        return JSONResponse({"status": "ok"})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_putaway_confirm(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        return JSONResponse(store.confirm_putaway_scan(user, data["asn_id"], data["scanned_bin"]))
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_putaway_exception(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        return JSONResponse(store.handle_putaway_exception(user, data["asn_id"], data["decision"], data.get("target_zone_id")))
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


# ---------------------------------------------------------------------------
# Inventory Module APIs (FR-INV-01 .. FR-INV-14)
# ---------------------------------------------------------------------------
async def api_sku_upsert(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        return JSONResponse({"status": "ok", "sku": store.upsert_sku(user, data)})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_sku_toggle(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        return JSONResponse({"status": "ok", "sku": store.toggle_sku_active(user, data["sku_code"])})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_expiry_scan(request: Request) -> JSONResponse:
    user = _current_user(request)
    if not user:
        return _err("Chưa đăng nhập.", 401)
    return JSONResponse({"status": "ok", **store.run_expiry_scan(user)})


async def api_bin_quarantine(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        if data.get("action") == "unquarantine":
            return JSONResponse({"status": "ok", "bin": store.unquarantine_bin(user, data["bin_id"])})
        return JSONResponse({"status": "ok", "bin": store.quarantine_bin(user, data["bin_id"], data.get("reason", ""))})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_transfer_create(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        return JSONResponse({"status": "ok", "transfer": store.create_internal_transfer(user, data["lot_id"], data["to_bin"], bool(data.get("execute_now", False)))})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_transfer_complete(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        return JSONResponse({"status": "ok", "transfer": store.complete_internal_transfer(user, data["transfer_id"], data["scan_from"], data["scan_to"])})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_cycle_generate(request: Request) -> JSONResponse:
    user = _current_user(request)
    try:
        store.require_roles(user, {"admin", "manager", "auditor"})
        return JSONResponse({"status": "ok", "tasks": store.generate_abc_cycle_count(user)})
    except PermissionError as exc:
        return _err(str(exc), 403)


async def api_cycle_submit(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        return JSONResponse({"status": "ok", "task": store.submit_cycle_count(user, data["task_id"], data["scanned_bin"], float(data["actual_weight"]), data.get("reason", ""))})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_cycle_approve(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        return JSONResponse({"status": "ok", "task": store.approve_cycle_count(user, data["task_id"], bool(data["approve"]))})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_disposal_create(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        return JSONResponse({"status": "ok", "disposal": store.create_disposal(user, data["lot_id"], data["reason"], data.get("witnesses", ""))})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_disposal_approve(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        return JSONResponse({"status": "ok", "disposal": store.approve_disposal(user, data["disposal_id"], bool(data["approve"]))})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


# ---------------------------------------------------------------------------
# Outbound Module APIs (FR-OUT-01 .. FR-OUT-09)
# ---------------------------------------------------------------------------
async def api_order_create(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        return JSONResponse({"status": "ok", "order": store.create_outbound_order(user, data)})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_order_wave(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        return JSONResponse({"status": "ok", "wave": store.create_wave(user, data.get("order_ids", []), data.get("criteria", "sku"))})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_order_pick(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        return JSONResponse({"status": "ok", "order": store.scan_pick_lot(user, data["order_id"], data["scanned_lot"])})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_order_pack(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        return JSONResponse({"status": "ok", "order": store.pack_order(user, data["order_id"])})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_order_handover(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        return JSONResponse({"status": "ok", "order": store.handover_order(user, data["order_id"], data["driver_name"], data["signature"], float(data["actual_kg"]))})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_order_ship(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        return JSONResponse({"status": "ok", "order": store.confirm_shipped(user, data["order_id"])})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


# ---------------------------------------------------------------------------
# MIS & Admin APIs
# ---------------------------------------------------------------------------
async def api_putaway_weights(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        store.require_roles(user, {"admin", "manager"})
        w = {k: int(data[k]) for k in ("balance", "door", "level_weight", "same_group")}
        if sum(w.values()) != 100:
            return _err("Tổng 4 trọng số phải bằng 100% (FR-IN-10).")
        store.putaway_weights = w
        store.log_audit(user, "MIS", "Cập nhật trọng số Putaway (FR-IN-10)", "WEIGHTS", str(w))
        return JSONResponse({"status": "ok", "weights": w})
    except PermissionError as exc:
        return _err(str(exc), 403)


async def api_temp_simulate(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        rec = store.simulate_zone_temp(user, data["zone_id"], float(data["temp_c"]), source="admin_demo")
        return JSONResponse({"status": "ok", "record": rec})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_admin_bin_capacity(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        return JSONResponse({"status": "ok", "bin": store.admin_update_bin_capacity(user, data["bin_id"], float(data["max_weight_kg"]), float(data["max_volume_m3"]))})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_admin_bin_create(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        return JSONResponse({"status": "ok", "bin": store.admin_create_bin(user, data["zone_id"], int(data["row_num"]), int(data["level_num"]), int(data["col_num"]), float(data["max_weight_kg"]), float(data["max_volume_m3"]))})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_admin_zone_temp(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        return JSONResponse({"status": "ok", "zone": store.admin_update_zone_temp(user, data["zone_id"], float(data["temp_min"]), float(data["temp_max"]))})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_admin_users(request: Request) -> JSONResponse:
    user = _current_user(request)
    data = await request.json()
    try:
        return JSONResponse({"status": "ok", "result": store.admin_manage_user(user, data)})
    except PermissionError as exc:
        return _err(str(exc), 403)
    except Exception as exc:
        return _err(str(exc), 400)


async def api_ack_alert(request: Request) -> JSONResponse:
    user = _current_user(request)
    if not user:
        return _err("Chưa đăng nhập.", 401)
    data = await request.json()
    aid = data.get("alert_id")
    if aid:
        store.acknowledged_alerts.add(aid)
        store.log_audit(user, "MIS", "Xác nhận cảnh báo", aid, "Đã ghi nhận xử lý cảnh báo")
    return JSONResponse({"status": "ok"})


# ---------------------------------------------------------------------------
# Export Endpoints: Excel (.xlsx) & Read-Only PDF (FR-INV-12/14, FR-OUT-06, FR-MIS-10/13, NFR-MIS-01/03)
# ---------------------------------------------------------------------------
async def api_export_report(request: Request) -> Response:
    user = _current_user(request)
    try:
        store.require_roles(user, {"admin", "manager", "accountant", "director", "packer", "outbound"})
    except PermissionError as exc:
        return _err(str(exc), 403)

    kind = request.query_params.get("kind", "inventory")
    fmt = request.query_params.get("fmt", "xlsx")
    exporter = f"{user.full_name} ({user.username})"
    label_qr = ""

    if kind == "aging":
        min_days = int(request.query_params.get("days", 90))
        rows_obj = store.get_aging_rows(min_days)
        if not rows_obj:
            return _err(f"Không có lô hàng nào lưu kho vượt quá {min_days} ngày.", 400)
        title = f"Báo cáo Tồn kho Cũ (Aging > {min_days} ngày)"
        cols = ["Mã SKU", "Tên hàng", "Mã Lô", "Vị trí", "Ngày nhập", "Số ngày lưu", "Tồn (kg)", "HSD", "Trạng thái"]
        rows = [[r["sku_code"], r["sku_name"], r["lot_code"], r["bin_id"], r["inbound_date"], str(r["days_in_storage"]), str(r["weight_kg"]), r["expiry_date"], r["status"]] for r in rows_obj]
    elif kind == "cycle_count":
        title = "Báo cáo Kiểm kê Luân phiên & Chênh lệch"
        cols = ["Mã phiếu", "Vị trí", "Mã Lô", "Nhóm ABC", "Tồn PM (kg)", "Thực tế (kg)", "Chênh lệch", "Trạng thái"]
        rows = [[t.id, t.bin_id, t.lot_code, t.abc_class, str(t.system_weight_kg), str(t.actual_weight_kg or "-"), str(t.diff_kg), t.status] for t in store.cycle_counts.values()]
    elif kind == "disposal":
        did = request.query_params.get("id", "")
        items = [store.disposals[did]] if did and did in store.disposals else list(store.disposals.values())
        if not items:
            return _err("Chưa có phiếu hủy hàng nào.", 400)
        title = "Biên bản Tiêu hủy Hàng hóa Kho lạnh"
        cols = ["Mã phiếu", "Mã Lô", "Tên hàng", "Vị trí", "KL (kg)", "Hạn dùng", "Lý do", "Trạng thái"]
        rows = [[d.id, d.lot_code, d.sku_name, d.bin_id, str(d.weight_kg), d.expiry_date, d.reason, d.status] for d in items]
    elif kind == "shipping_label":
        oid = request.query_params.get("id", "")
        o = store.orders.get(oid)
        if not o:
            return _err("Không tìm thấy đơn xuất.", 404)
        title = f"Tem nhãn Vận chuyển & Biên bản Bàn giao — {o.order_code}"
        cols = ["Mã đơn", "Mã vận đơn", "Khách hàng", "SKU", "Khối lượng", "Tài xế", "Trạng thái"]
        rows = [[o.order_code, o.tracking_code or "Chưa đóng gói", o.customer_name, o.sku_code, f"{o.requested_weight_kg} kg", o.driver_name or "-", o.status]]
        label_qr = o.tracking_code
    else:
        title = "Báo cáo Tổng hợp Tồn kho & Điểm nghẽn"
        cols = ["Mã Lô", "Tên hàng", "Vị trí", "Tồn (kg)", "Thể tích (m³)", "Ngày nhập", "HSD", "Trạng thái"]
        rows = [[r["lot_code"], r["sku_name"], r["bin_id"], str(r["weight_kg"]), str(r["volume_m3"]), r["inbound_date"], r["expiry_date"], r["status"]] for r in store.search_inventory()]

    store.log_audit(user, "MIS", f"Xuất báo cáo {fmt.upper()} (FR-MIS-13 / NFR-MIS-01)", kind, title)

    if fmt == "pdf":
        data_bytes = build_locked_pdf(
            title, f"Xuất theo yêu cầu lúc {datetime.now().strftime('%H:%M:%S %d/%m/%Y')}",
            cols, rows, exporter, qr_code=label_qr,
        )
        return Response(
            content=data_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="frostflow_{kind}.pdf"'},
        )
    data_bytes = build_excel_report(title, cols, rows, exporter, sheet_name=kind)
    return Response(
        content=data_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="frostflow_{kind}.xlsx"'},
    )


# ---------------------------------------------------------------------------
# Profile & Role Management APIs
# ---------------------------------------------------------------------------

# Permission map per role
ROLE_PERMISSIONS: dict[str, list[str]] = {
    "admin":      ["Toàn quyền hệ thống", "Quản lý tài khoản & RBAC", "Xuất báo cáo", "Cấu hình kho", "Nhập/Xuất/Tồn kho", "Phân tích MIS"],
    "manager":    ["Xem Dashboard & Heatmap", "Nhập/Xuất/Tồn kho", "Xuất báo cáo", "Phân tích MIS", "Phân quyền (trừ Admin)"],
    "inbound":    ["Tiếp nhận ASN", "Kiểm tra QC", "Xác nhận Putaway", "Xem tồn kho"],
    "outbound":   ["Tạo đơn xuất", "Picking theo FEFO", "Đóng gói & Bàn giao", "In tem vận chuyển"],
    "accountant": ["Xem Tồn kho", "Xuất báo cáo", "Lập phiếu hủy hàng", "Xem Audit Trail"],
    "director":   ["Xem Dashboard toàn bộ", "Xuất báo cáo", "Phân tích MIS & Heatmap"],
    "packer":     ["Đóng gói đơn hàng", "In tem nhãn", "Xác nhận bàn giao"],
    "warehouse":  ["Kiểm kê luân phiên", "Điều chuyển hàng hóa", "Xem tồn kho"],
}

async def api_profile(request: Request) -> JSONResponse:
    user = _current_user(request)
    if not user:
        return _err("Chưa đăng nhập.", 401)
    return JSONResponse({
        "id": user.id,
        "username": user.username,
        "full_name": user.full_name,
        "email": user.email,
        "role": user.role,
        "role_label": ROLE_LABELS.get(user.role, user.role),
        "permissions": ROLE_PERMISSIONS.get(user.role, []),
        "is_locked": user.status == "locked",
    })


async def api_profile_update(request: Request) -> JSONResponse:
    user = _current_user(request)
    if not user:
        return _err("Chưa đăng nhập.", 401)
    data = await request.json()
    full_name = data.get("full_name", "").strip()
    email = data.get("email", "").strip()
    if not full_name:
        return _err("Họ tên không được để trống.", 400)
    user.full_name = full_name
    user.email = email
    store.log_audit(user, "MIS", "Cập nhật thông tin cá nhân", user.username, f"Đổi tên → {full_name}")
    return JSONResponse({"status": "ok", "message": "Đã cập nhật thông tin cá nhân."})


async def api_change_password(request: Request) -> JSONResponse:
    from models import verify_password, hash_password
    user = _current_user(request)
    if not user:
        return _err("Chưa đăng nhập.", 401)
    data = await request.json()
    old_pw = data.get("old_password", "")
    new_pw = data.get("new_password", "")
    if not verify_password(old_pw, user.password_hash):
        return _err("Mật khẩu hiện tại không đúng.", 400)
    if len(new_pw) < 6:
        return _err("Mật khẩu mới phải có ít nhất 6 ký tự.", 400)
    user.password_hash = hash_password(new_pw)
    store.log_audit(user, "MIS", "Đổi mật khẩu", user.username, "Mật khẩu đã được cập nhật")
    return JSONResponse({"status": "ok", "message": "Đã đổi mật khẩu thành công."})


async def api_assign_role(request: Request) -> JSONResponse:
    actor = _current_user(request)
    try:
        store.require_roles(actor, {"admin", "manager"})
    except PermissionError as exc:
        return _err(str(exc), 403)
    data = await request.json()
    target_id = data.get("user_id", "")
    new_role = data.get("role", "")
    target = store.users.get(target_id)
    if not target:
        return _err("Không tìm thấy tài khoản.", 404)
    if new_role not in ROLE_PERMISSIONS:
        return _err("Vai trò không hợp lệ.", 400)
    if new_role == "admin" and actor.role != "admin":
        return _err("Chỉ Quản trị viên mới được gán vai trò Admin.", 403)
    old_role = target.role
    target.role = new_role
    store.log_audit(actor, "MIS", "Phân quyền tài khoản", target.username,
                    f"Đổi vai trò {old_role} → {new_role}")
    return JSONResponse({"status": "ok", "message": f"Đã cập nhật vai trò {target.username} → {ROLE_LABELS.get(new_role, new_role)}."})


# ---------------------------------------------------------------------------
# Background Periodic Temp Simulator (FR-MIS-09)
# ---------------------------------------------------------------------------
async def _temp_sim_loop() -> None:
    while True:
        await asyncio.sleep(300)  # every 5 minutes (~288 times/day)
        for zid in list(store.zones.keys()):
            store.simulate_zone_temp(None, zid, None, source="auto_sim")


@asynccontextmanager
async def lifespan(app: Starlette):
    task = asyncio.create_task(_temp_sim_loop())
    try:
        yield
    finally:
        task.cancel()


routes = [
    Route("/", dashboard_page),
    Route("/mobile", mobile_page),
    Route("/qr", qr_info_page),
    Route("/api/qr-svg", api_qr_svg),
    Route("/api/login", api_login, methods=["POST"]),
    Route("/api/logout", api_logout, methods=["POST"]),
    Route("/api/profile", api_profile, methods=["GET"]),
    Route("/api/profile/update", api_profile_update, methods=["POST"]),
    Route("/api/profile/change-password", api_change_password, methods=["POST"]),
    Route("/api/admin/assign-role", api_assign_role, methods=["POST"]),
    Route("/api/demo-accounts", api_demo_accounts),
    Route("/api/dashboard", api_dashboard),
    Route("/api/inventory/search", api_search_inventory),
    Route("/api/audit/trace", api_trace_lot),
    Route("/api/asn/create", api_asn_create, methods=["POST"]),
    Route("/api/asn/import", api_asn_import, methods=["POST"]),
    Route("/api/asn/reprint", api_asn_reprint, methods=["POST"]),
    Route("/api/asn/match", api_asn_match, methods=["POST"]),
    Route("/api/asn/qc", api_asn_qc, methods=["POST"]),
    Route("/api/asn/quarantine-decide", api_asn_quarantine_decide, methods=["POST"]),
    Route("/api/putaway/suggest", api_putaway_suggest, methods=["POST"]),
    Route("/api/putaway/release", api_putaway_release, methods=["POST"]),
    Route("/api/putaway/confirm", api_putaway_confirm, methods=["POST"]),
    Route("/api/putaway/exception", api_putaway_exception, methods=["POST"]),
    Route("/api/sku/upsert", api_sku_upsert, methods=["POST"]),
    Route("/api/sku/toggle", api_sku_toggle, methods=["POST"]),
    Route("/api/inventory/expiry-scan", api_expiry_scan, methods=["POST"]),
    Route("/api/bin/quarantine", api_bin_quarantine, methods=["POST"]),
    Route("/api/transfer/create", api_transfer_create, methods=["POST"]),
    Route("/api/transfer/complete", api_transfer_complete, methods=["POST"]),
    Route("/api/cycle/generate", api_cycle_generate, methods=["POST"]),
    Route("/api/cycle/submit", api_cycle_submit, methods=["POST"]),
    Route("/api/cycle/approve", api_cycle_approve, methods=["POST"]),
    Route("/api/disposal/create", api_disposal_create, methods=["POST"]),
    Route("/api/disposal/approve", api_disposal_approve, methods=["POST"]),
    Route("/api/order/create", api_order_create, methods=["POST"]),
    Route("/api/order/wave", api_order_wave, methods=["POST"]),
    Route("/api/order/pick", api_order_pick, methods=["POST"]),
    Route("/api/order/pack", api_order_pack, methods=["POST"]),
    Route("/api/order/handover", api_order_handover, methods=["POST"]),
    Route("/api/order/ship", api_order_ship, methods=["POST"]),
    Route("/api/mis/weights", api_putaway_weights, methods=["POST"]),
    Route("/api/mis/temp-sim", api_temp_simulate, methods=["POST"]),
    Route("/api/admin/bin-capacity", api_admin_bin_capacity, methods=["POST"]),
    Route("/api/admin/bin-create", api_admin_bin_create, methods=["POST"]),
    Route("/api/admin/zone-temp", api_admin_zone_temp, methods=["POST"]),
    Route("/api/admin/users", api_admin_users, methods=["POST"]),
    Route("/api/alerts/ack", api_ack_alert, methods=["POST"]),
    Route("/api/export", api_export_report),
    Mount("/static", app=StaticFiles(directory=str(STATIC_DIR)), name="static"),
]

middleware = [
    Middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
]
app = Starlette(debug=False, routes=routes, lifespan=lifespan, middleware=middleware)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print("============================================================")
    print(f"  FrostFlow WMS: http://127.0.0.1:{port}")
    print("  Chi truy cap duoc tren may dang chay chuong trinh.")
    print("============================================================")
    uvicorn.run("app:app", host="127.0.0.1", port=port, reload=True)
