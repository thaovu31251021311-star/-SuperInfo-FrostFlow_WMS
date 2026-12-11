# FEEDBACK – Kiểm tra tự động FrostFlow WMS

> **Copilot: chỉ làm các việc trong mục 2. Không tự sửa mục 3. Nếu mục 2 ghi 'Không có việc cần sửa' thì không thay đổi code.**

- Thời gian kiểm tra: 11/12/2026 08:46 (giờ Việt Nam, UTC+7)
- Commit được kiểm tra: `9fec207e1953abc7bc9f37b77fca740a2c36536a` (11/12/2026 00:05 +07:00), "Accept decimal weights on outbound order forms", repo `anhhao73/FrostFlow_WMS_SuperInfor`, nhánh `main`
- Commit mới so với lần kiểm trước (`28665d2`) chỉ đổi giao diện tạo phiếu xuất (`static/dashboard.js`, `templates/dashboard.html`, `static/i18n-staff.js`), README và thêm test `tests/test_outbound_decimal.cjs`. `models.py`, `app.py` **không đổi**, nên các việc A–E vẫn chưa làm (đã chạy lại để xác nhận).
- Bản Render: https://cold-storage-app-rnop.onrender.com/

## 1. Kết quả

| # | Mã FR/NFR | Hạng mục | Kết quả | Số liệu / ghi chú |
|---|---|---|---|---|
| 1 | – | `python -m pytest -q tests` | ✅ | 47 test đạt, 31 subtest đạt, 0 hỏng (dùng module `qrcode` giả lập, xem mục 4) |
| 2 | FR-MIS-17 | Đăng nhập 11 tài khoản demo | ✅ | 11/11 |
| 3 | FR-IN-01/02 | Tạo ASN (`nhanhang`), sinh mã lô + QR | ✅ | HTTP 200, `ASN-2612-…`, `LOT-2612-…`, có QR |
| 4 | FR-IN-03/04 | Quét mã lô + đối chiếu thực nhận | ✅ | `matched_wait_qc`, khoảng 1,1 ms |
| 5 | FR-IN-05/06 | QC 10°C (SKU-TAO-08, dải 8~12°C) | ✅ | `qc_passed` |
| 6 | FR-IN-06 | QC 18°C (ngoài dải) | ✅ | `quarantined` |
| 7 | FR-IN-09/10/11, NFR-IN-01 | Gợi ý vị trí + giữ chỗ | ✅ | Khoảng 1,5 ms; ô C1-T2-02, điểm 85,2 (cân bằng tải 88 / gần cửa 60 / tầng-khối lượng 100 / cùng nhóm 100) |
| 8 | NFR-IN-06 | Mọi gợi ý đúng vùng nhiệt | ✅ | 4 ô gợi ý đều thuộc khu C |
| 9 | FR-IN-12 | Quét sai ô (C2-T1-02) | ✅ bị chặn | HTTP 400 "Sai vị trí gợi ý!" |
| 10 | FR-IN-12 | Quét ô sai vùng nhiệt (A1-T1-01) | ✅ bị chặn | HTTP 400 "Sai vùng nhiệt độ!" |
| 11 | FR-IN-12, NFR-IN-02 | Quét đúng ô | ✅ | HTTP 200, khoảng 0,8 ms |
| 12 | FR-INV-04/13, NFR-INV-01 | Tra cứu thấy lô mới, tồn tăng đúng | ✅ | Khoảng 0,7 ms; tồn SKU-TAO-08 1100 → 1400 kg (+300) |
| 13 | NFR-IN-04 | Hạn dùng hôm qua | ✅ bị từ chối | HTTP 400 "Hạn sử dụng không được nhỏ hơn ngày hiện tại" |
| 14 | Phân quyền | QC tạo ASN | ✅ | HTTP 403 |
| 15 | FR-MIS-09 | Quản lý (không phải admin) giả lập nhiệt độ | ✅ | HTTP 403 |
| 16 | Phân quyền | `layhang`, `nhanhang`, `donggoi`, `ketoan`, `qc`, `cathang` tạo phiếu xuất | ✅ | Không chạy lại lần này (`app.py`/`models.py` không đổi; lần trước cả 6 HTTP 403). Admin tạo được, không tính là lỗi |
| 17 | NFR-IN-03, FR-IN-11 | 10 yêu cầu gợi ý vị trí song song | ✅ | 4 ô được giữ, cả 4 khác nhau; 6 yêu cầu nhận None (khu C hết ô hợp lệ); chậm nhất khoảng 4 ms |
| 18 | NFR-MIS-05 | 50 yêu cầu quét/tra cứu đồng thời | ✅ | Không có HTTP 5xx (chỉ 200/400 đúng nghiệp vụ); chậm nhất khoảng 14 ms |
| 19 | FR-OUT-01/04 | Tạo phiếu xuất (`xuatkho`) + picking list | ✅ | `SO-2612-…`, 1 dòng lấy hàng. Commit mới cho ô khối lượng nhận số lẻ 0,1 kg trên giao diện; API vốn đã nhận (giao diện chưa chạy thử, xem mục 4) |
| 20 | FR-OUT-02 | Lô gán theo FEFO | ✅ | LOT-2612-04 (HSD 12/12/2026), đúng lô hạn gần nhất của SKU-BO-01 |
| 21 | FR-INV-07 | Quét sai lô khi lấy hàng | ✅ bị chặn | HTTP 400 "SAI LÔ FEFO" |
| 22 | FR-OUT-05, NFR-OUT-01 | Quét đúng lô | ✅ | `picked`, khoảng 1 ms |
| 23 | FR-OUT-06 | Đóng gói (`donggoi`) | ✅ | `packed` |
| 24 | FR-OUT-07 | Biên bản bàn giao + PDF | ✅ | `handed_over`; PDF hợp lệ (khoảng 80 KB) |
| 25 | NFR-OUT-03 | `layhang` bấm "Đã xuất kho" | ✅ | HTTP 403 (`confirm_shipped` chỉ `outbound`, `manager`) |
| 26 | FR-OUT-09 | Xác nhận xuất khi chưa xác nhận in biên bản | ✅ bị chặn | HTTP 400 |
| 27 | FR-OUT-09, FR-INV-04 | Xác nhận xuất kho, tồn giảm đúng | ✅ | `shipped`; SKU-BO-01 2350 → 2300 kg (−50) |
| 28 | FR-OUT-08 | Thông báo đã xuất | ✅ | Có bản ghi thông báo cho đơn vừa xuất |
| 29 | FR-MIS-09/15 | Admin chỉnh khu C lên 20°C | ✅ | Có nhãn "Bất thường nhiệt độ" |
| 30 | FR-MIS-15 | Khu C về 10°C | ✅ | Hết nhãn (1 lần lệch trong 24 giờ, dưới ngưỡng 3) |
| 31 | FR-MIS-15 | Khu đang vượt ngưỡng có nhãn | ✅ | Khu B 4,8°C (dải 0~4°C) có nhãn |
| 32 | NFR-MIS-02 | Dashboard 11 vai trò | ✅ | Tất cả HTTP 200, chậm nhất khoảng 5 ms |
| 33 | FR-MIS-01, NFR-MIS-07 | Heatmap phản ánh giao dịch vừa làm | ✅ | Ô C1-T2-02 có lô vừa cất ở lần đọc kế tiếp |
| 34 | FR-IN-02 | Mã chứng từ theo tháng hiện tại | ✅ | 218 mã LOT/ASN/SO trên dashboard đều `2612` |
| 35 | FR-MIS-05, NFR-INV-03 | Audit log | ✅ | Lô vừa cất: 6 bản ghi; đơn vừa xuất: 9 bản ghi (`/api/audit/trace`); `layhang` xem truy vết → 403 |
| 36 | FR-INV-12 | Báo cáo tồn cũ Excel | ✅ | .xlsx hợp lệ (HTTP 200, khoảng 6,6 KB) |
| 37 | – | Log server | ✅ | Không có traceback, không có HTTP 500 |
| 38 | – | Rà code: mã chứng từ gõ cứng tháng | ✅ | Không có; dùng `warehouse_now().strftime("%y%m")` |
| 39 | FR-IN-09, NFR-IN-06 | Rà code: lọc vùng nhiệt | ✅ | `filter_valid_bins`: `sku.temp_min <= z.temp_min <= z.temp_max <= sku.temp_max`, không có khoảng lệch |
| 40 | – | Rà code: giờ máy chủ ở dữ liệu hiển thị | ✅ | Dùng `warehouse_now()` (UTC+7); `datetime.now()` ở `models.py` dòng 580, 591 chỉ cho phiên đăng nhập |
| 41 | FR-MIS-14/15 | Bottleneck: ngưỡng, không gõ cứng số liệu | ✅ | `{fill_pct: 80, ops_sec: 180, temp_anomalies: 3}` lấy từ `bottleneck_thresholds` |
| 42 | – | Trang chủ Render | ⚠️ Chưa xác minh | WebFetch không được cấp quyền kịp (lần này cũng vậy) |

**Theo đối chiếu FR/NFR 10/12 – trạng thái các việc A–E:**

| Việc | Mã FR/NFR | Trạng thái | Bằng chứng |
|---|---|---|---|
| A. Thêm/sửa/vô hiệu hóa Lô hàng | FR-INV-01, NFR-INV-03 | ❌ Chưa làm | `models.py` chỉ có `upsert_sku`/`toggle_sku_active`; `app.py` không có route sửa/vô hiệu hóa lô; chạy thử `POST /api/lot/update` → 404 |
| B. Cộng QC không đạt nhiệt vào Bottleneck theo khu | FR-MIS-15 | ❌ Chưa làm | Chạy thử: 3 lô SKU-TAO-08 QC 18°C trong 24h → khu C `temp_anomaly_count` = 1 (chỉ từ giả lập), không có `qc_temp_anomaly_count`, không có nhãn (chạy lại 11/12, kết quả như cũ) |
| C. Thời gian nhận hàng tính từ lần quét đầu | FR-MIS-14 | ❌ Chưa làm | `match_asn_receiving` vẫn tính từ `asn.created_at`; không có `first_scan_at`; chạy thử `dock_avg_receiving_sec` = 0,7 giây |
| D. Tự tạo kiểm kê luân phiên đầu ca | FR-INV-05 | ❌ Chưa làm | `lifespan` (`app.py` dòng 984) chỉ chạy `_temp_sim_loop` và `_expiry_scan_loop` |
| E. Mã ô kệ khi cột ≥ 10 | FR-MIS-16 | ❌ Chưa làm | Admin tạo ô khu C hàng 5 tầng 1 cột 10 → mã `C5-T1-010` (chạy lại 11/12, như cũ) |

**Trạng thái các điểm đã báo ở lần trước (FEEDBACK commit `6180671`, 10/12 22:46):**

| Điểm đã báo | Trạng thái |
|---|---|
| Việc A – sửa/vô hiệu hóa Lô hàng (FR-INV-01) | ❌ Còn |
| Việc B – QC không đạt nhiệt vào Bottleneck (FR-MIS-15) | ❌ Còn |
| Việc C – thời gian nhận từ lần quét đầu (FR-MIS-14) | ❌ Còn |
| Việc D – kiểm kê đầu ca tự động (FR-INV-05) | ❌ Còn |
| Việc E – mã ô cột ≥ 10 (FR-MIS-16) | ❌ Còn |
| 3.4 Render chưa kiểm | Còn, chưa xác minh |
| 3.5 Demo cảnh báo nhiệt cần admin giả lập | Còn (ghi chú) |
| 3.6 Dữ liệu lưu trong bộ nhớ | Còn (ghi chú) |
| 3.7 Badge "% đầy" gõ cứng `>= 80` ở giao diện | Còn (ghi chú nhỏ) |

## 2. Việc cần sửa (Copilot làm theo)

### Theo đối chiếu FR/NFR 10/12

> Các việc dưới đây là quyết định nhóm đã chốt sau khi đối chiếu List FR_NFR với code (commit `28665d2`). Làm theo thứ tự A → E. Sau mỗi việc chạy `python -m pytest -q tests`; tất cả test cũ phải vẫn qua (trừ chỗ test cũ phải sửa theo yêu cầu, có ghi rõ).

#### Việc A – Dữ liệu chủ Lô hàng: sửa và vô hiệu hóa/kích hoạt lại (FR-INV-01, ưu tiên 1; NFR-INV-03)

**Hiện tượng.** FR-INV-01 yêu cầu thêm/sửa/vô hiệu hóa (không xóa vật lý) cho cả SKU và Lô hàng. Code chỉ có cho SKU: `upsert_sku` (`models.py` dòng 1287) và `toggle_sku_active` (dòng 1324), route `/api/sku/upsert`, `/api/sku/toggle`. Lô (`InventoryLot`, dòng 180) chỉ sinh ra khi cất hàng; không có cách sửa HSD/nhà cung cấp hay vô hiệu hóa lô. Tái hiện: tìm trong `app.py` route có `lot` → chỉ có `/api/audit/trace`, `/api/disposal/*`, `/api/transfer/*`.

**Sửa.**
1. `models.py`, trong `FrostFlowStore` (đặt sau `toggle_sku_active`), thêm:

```python
def update_lot(self, user: Optional[UserAccount], lot_id: str, data: dict) -> dict:
    """FR-INV-01: Sửa thông tin lô (HSD, nhà cung cấp)."""
    self.require_roles(user, {"admin", "manager"})
    with self._global_lock:
        lt = self.lots.get(lot_id)
        if not lt:
            raise ValueError("Không tìm thấy lô hàng.")
        if lt.status in {"disposed", "deactivated"}:
            raise ValueError("Không sửa được lô đã hủy hoặc đang vô hiệu hóa.")
        changes = []
        if "expiry_date" in data and data["expiry_date"]:
            new_exp = date.fromisoformat(str(data["expiry_date"]))  # ValueError nếu sai định dạng
            if new_exp.isoformat() != lt.expiry_date:
                changes.append(f"HSD {lt.expiry_date} → {new_exp.isoformat()}")
                lt.expiry_date = new_exp.isoformat()
        if "supplier" in data:
            sup = str(data["supplier"]).strip()
            if not sup:
                raise ValueError("Nhà cung cấp không được để trống.")
            if sup != lt.supplier:
                changes.append(f"NCC {lt.supplier} → {sup}")
                lt.supplier = sup
        if not changes:
            return asdict(lt)
        if lt.status in {"normal", "near_expiry", "expired"}:
            lt.status = "normal"  # để run_expiry_scan phân loại lại theo HSD mới
        self.run_expiry_scan(user=None, log_it=False)
        self._refresh_all_bin_statuses()
        self.log_audit(user, "MasterData", "Sửa thông tin lô (FR-INV-01)", lt.lot_code, "; ".join(changes))
        return asdict(lt)

def toggle_lot_active(self, user: Optional[UserAccount], lot_id: str) -> dict:
    """FR-INV-01: Vô hiệu hóa/kích hoạt lại lô, không xóa khỏi self.lots."""
    self.require_roles(user, {"admin", "manager"})
    with self._global_lock:
        lt = self.lots.get(lot_id)
        if not lt:
            raise ValueError("Không tìm thấy lô hàng.")
        if lt.status == "deactivated":
            lt.status = "normal"
            self.run_expiry_scan(user=None, log_it=False)
            action, state = "Kích hoạt lại lô (FR-INV-01)", "Active"
        else:
            if lt.status == "disposed":
                raise ValueError("Lô đã hủy, không thể vô hiệu hóa.")
            busy = [o.order_code for o in self.orders.values()
                    if o.status in {"fefo_assigned", "picked", "packed", "handed_over"}
                    and any(ln.get("lot_id") == lt.id for ln in o.assigned_lots)]
            if busy:
                raise ValueError(f"Lô đang được gán cho đơn xuất chưa xuất: {', '.join(busy)}.")
            lt.status = "deactivated"
            action, state = "Vô hiệu hóa lô (FR-INV-01)", "Inactive (Vô hiệu hóa)"
        self._refresh_all_bin_statuses()
        self.log_audit(user, "MasterData", action, lt.lot_code, f"Chuyển sang {state}")
        return asdict(lt)
```

   Dùng trạng thái riêng `"deactivated"` vì `"inactive"` đang được dùng cho lô hết hàng (`weight_kg <= 0.1`, dòng 1272, 1279). Thêm `"deactivated"` vào mọi tập trạng thái đang loại `"inactive"`: `_bin_active_lots` (dòng 632), `run_expiry_scan` (dòng 1339), `generate_abc_cycle_count` (dòng 1444), `approve_cycle_count` (dòng 1509), các chỗ dòng 2281, 2313. `assign_fefo` (dòng 1633) đã chỉ nhận `normal`/`near_expiry` nên lô `deactivated` tự bị loại khỏi FEFO. Cập nhật chú thích `status` của `InventoryLot` (dòng 192). Nếu nhóm muốn dùng đúng chữ `inactive` thì cũng được, miễn kích hoạt lại không làm sống lại lô hết hàng.
2. `app.py`: thêm `api_lot_update` (đọc `data["lot_id"]`, gọi `store.update_lot(user, data["lot_id"], data)`) và `api_lot_toggle` (gọi `store.toggle_lot_active`), cùng mẫu với `api_sku_toggle` (`PermissionError` → 403, lỗi khác → 400, trả `{"status": "ok", "lot": ...}`). Route: `Route("/api/lot/update", api_lot_update, methods=["POST"])`, `Route("/api/lot/toggle", api_lot_toggle, methods=["POST"])` cạnh `/api/sku/toggle`.
3. Giao diện Tồn kho (`static/dashboard.js`, `renderInventoryRows` dòng 1158; `templates/dashboard.html`): với vai trò `admin`/`manager`, thêm nút "Sửa lô" (hộp thoại nhập HSD, nhà cung cấp → `/api/lot/update`) và nút "Vô hiệu hóa"/"Kích hoạt" (→ `/api/lot/toggle`) trên mỗi dòng lô, giống `toggleSku` (dòng 1238). Thêm bản dịch nếu có i18n. Tra cứu tồn (`/api/inventory/search`) phải vẫn hiện lô vô hiệu hóa (để kích hoạt lại được), kèm trạng thái.

**Kiểm tra.** Thêm `tests/test_lot_master_data.py`:
- Sửa HSD một lô `normal` thành hôm nay + 2 ngày (SKU có `near_expiry_days` 7) → trạng thái `near_expiry`; sửa lại thành hôm nay + 60 ngày → `normal`. Có bản ghi audit "Sửa thông tin lô".
- HSD sai định dạng → `ValueError`.
- Vô hiệu hóa lô → lô vẫn còn trong `store.lots`; tạo đơn xuất cho SKU đó → `assign_fefo` không gán lô này. Kích hoạt lại → được gán lại.
- Lô đang gán vào đơn `fefo_assigned` → vô hiệu hóa bị `ValueError`.
- `picker`/`receiver` gọi `update_lot` hoặc `toggle_lot_active` → `PermissionError` (API trả 403).

#### Việc B – Bất thường nhiệt độ gồm cả nhiệt độ QC (FR-MIS-15, ưu tiên 1)

**Hiện tượng.** `compute_bottlenecks` (`models.py` dòng 1962) chỉ đếm `self.temp_history` của khu (vòng `anomalies_by_zone`, khoảng dòng 1977–1980). Kết quả QC không đạt vì nhiệt lõi (`perform_qc`, dòng 892; `temp_ok` ở dòng 913) không được ghi lại để đếm. Tái hiện (đã chạy): 3 lô SKU-TAO-08 QC 18°C trong 24 giờ → khu C chỉ có `temp_anomaly_count` từ giả lập, không có nhãn "Bất thường nhiệt độ".

**Sửa.**
1. `models.py` `__init__` (cạnh `self.temp_history`): thêm `self.qc_temp_failures: List[dict] = []`.
2. `perform_qc`: ngay sau `temp_ok = ...` (dòng 913) thêm:

```python
if not temp_ok:
    now = warehouse_now()
    self.qc_temp_failures.append({
        "timestamp": now.isoformat(timespec="seconds"),
        "asn_id": asn.id, "lot_code": asn.lot_code, "sku_code": asn.sku_code, "core_temp": core_temp,
    })
    cutoff = now - timedelta(hours=24)
    self.qc_temp_failures[:] = [r for r in self.qc_temp_failures if self._warehouse_timestamp(r["timestamp"]) >= cutoff]
```

3. `compute_bottlenecks`: sau vòng `anomalies_by_zone`, đếm theo khu:

```python
qc_by_zone: Dict[str, int] = {}
for r in self.qc_temp_failures:
    if not (cutoff <= self._warehouse_timestamp(r["timestamp"]) <= now):
        continue
    sku = self.skus.get(r["sku_code"])
    if not sku:
        continue
    for zid, z in self.zones.items():
        if sku.temp_min <= z.temp_min <= z.temp_max <= sku.temp_max:  # cùng điều kiện filter_valid_bins
            qc_by_zone[zid] = qc_by_zone.get(zid, 0) + 1
```

   Trong vòng theo khu: `qc_anomalies = qc_by_zone.get(zone_id, 0)`; đổi điều kiện nhãn thành `if anomalies + qc_anomalies >= th["temp_anomalies"] or temp_out:`; thêm trường `"qc_temp_anomaly_count": qc_anomalies` cạnh `"temp_anomaly_count"` (giữ nguyên `temp_anomaly_count` là số từ cảm biến).
4. `static/dashboard.js` `renderBottlenecks` (dòng 1530) và bảng Bottleneck: hiển thị thêm cột/ô "Lần QC không đạt nhiệt (24h)" từ `qc_temp_anomaly_count` cho từng khu. Thêm bản dịch nếu có i18n.

**Kiểm tra.** Thêm `tests/test_bottleneck_qc_temperature.py` (dùng `patch("models.warehouse_now")` như `tests/test_operational_metrics.py`):
- 3 lô SKU-TAO-08 (8~12°C) QC 18°C trong 24h → khu C `qc_temp_anomaly_count == 3` và có "Bất thường nhiệt độ"; khu A, B không đổi.
- 2 lần QC không đạt nhiệt + 1 lần lệch cảm biến khu C → có nhãn (tổng = 3).
- QC đạt, hoặc QC không đạt chỉ vì bao bì (`packaging_ok=False`, nhiệt trong dải) → không tăng số đếm.
- Dời `now` thêm 25 giờ → số đếm về 0.

#### Việc C – Thời gian nhận hàng tại cửa tính từ lần quét đầu (FR-MIS-14, ưu tiên 1)

**Hiện tượng.** `match_asn_receiving` (`models.py` dòng 863, lệnh ghi mẫu dòng 887–888):

```python
if asn.created_at:
    self._record_operation("receiving", "", datetime.fromisoformat(asn.created_at))
```

tính từ lúc **tạo ASN**, trái tài liệu ("mốc thời gian lấy từ bản ghi nhận hàng"). Chạy thử: tạo ASN rồi đối chiếu ngay → `dock_avg_receiving_sec` = 0,6 giây; ASN tạo hôm trước sẽ ra hàng chục nghìn giây.

**Sửa.**
1. `ASNRecord` (`models.py`, sau `created_at` dòng 176): thêm `first_scan_at: str = ""`.
2. Đặt `first_scan_at` ở bước quét/nhận diện lô (FR-IN-03), **không thêm bước bắt buộc mới**. Cách gọn nhất: thêm hàm `mark_asn_scanned(user, asn_ref)` (quyền `admin`, `manager`, `receiver`; tìm ASN như `match_asn_receiving`; chỉ ghi `first_scan_at = warehouse_now().isoformat(timespec="seconds")` nếu đang rỗng; ghi `log_audit` "Quét mã lô tại cửa nhận (FR-IN-03)"; trả thông tin ASN) và route `POST /api/asn/scan`. Giao diện desktop (`static/dashboard.js`, ô `#match-ref` dòng 899–925) và mobile (`static/mobile.js`, dòng 92 và 339) gọi `/api/asn/scan` khi mã được quét vào ô (sự kiện Enter/`change` của ô mã — Enter vẫn không tự gửi đối chiếu). Đồng thời, trong `match_asn_receiving`, nếu `first_scan_at` còn rỗng thì **không** tự đặt (để ASN không quét thì không vào trung bình).
3. Thay đoạn ghi mẫu trong `match_asn_receiving` bằng:

```python
if asn.first_scan_at:
    self._record_operation("receiving", "", datetime.fromisoformat(asn.first_scan_at))
```

4. Giữ mức toàn kho/cửa nhận (`dock_avg_receiving_sec`), không gán theo khu. Sửa nhãn ở `static/dashboard.js` dòng 1533 `'TB chờ hàng về (tạo ASN → đối chiếu): {duration}'` thành ví dụ `'TB nhận hàng tại cửa (quét → đối chiếu): {duration}'`, và bản dịch tương ứng (`static/i18n-overview.js`).

**Kiểm tra.**
- Sửa `tests/test_operational_metrics.py::test_completed_operations_use_actual_elapsed_time_and_month`: gọi `store.mark_asn_scanned(...)` trước bước dời 13 giây để vẫn ra 13 giây.
- Thêm test: ASN tạo lúc T, quét lúc T + 5 giờ, đối chiếu lúc T + 5 giờ 3 phút → `dock_avg_receiving_sec == 180` (vài phút, không phải 5 giờ). Đối chiếu không quét → không có mẫu `receiving`. Quét 2 lần → `first_scan_at` giữ lần đầu. `qc` gọi quét → `PermissionError`.

#### Việc D – Kiểm kê luân phiên tự động đầu ca (FR-INV-05, ưu tiên 2)

**Hiện tượng.** Chỉ có nút "Tạo ngay" gọi `/api/cycle/generate` → `generate_abc_cycle_count` (`models.py` dòng 1438). `lifespan` (`app.py` dòng 984) chỉ chạy `_temp_sim_loop` và `_expiry_scan_loop`; không có lịch đầu ca.

**Sửa.** `app.py`:

```python
CYCLE_COUNT_SHIFT_TIMES = (time(6, 0), time(14, 0), time(22, 0))  # giờ kho UTC+7, cấu hình một chỗ

def next_shift_start(now: datetime) -> datetime:
    for day_offset in (0, 1):
        d = now.date() + timedelta(days=day_offset)
        for t in sorted(CYCLE_COUNT_SHIFT_TIMES):
            candidate = datetime.combine(d, t, tzinfo=now.tzinfo)
            if candidate > now:
                return candidate
    raise RuntimeError("unreachable")

async def _cycle_count_shift_loop() -> None:
    while True:
        now = warehouse_now()
        await asyncio.sleep((next_shift_start(now) - now).total_seconds())
        try:
            created = store.generate_abc_cycle_count(user=None)
            store.log_audit(None, "Inventory", "Tự tạo kiểm kê luân phiên đầu ca (FR-INV-05)", "CYCLE_COUNT", f"Sinh {len(created)} nhiệm vụ kiểm đếm")
        except Exception:
            logger.exception("FR-INV-05: lỗi tạo kiểm kê đầu ca; sẽ thử lại ở ca kế tiếp.")
```

   Thêm `asyncio.create_task(_cycle_count_shift_loop())` vào danh sách `tasks` trong `lifespan`. `log_audit(None, ...)` sẽ ghi người thực hiện là `system` (dòng 402). `generate_abc_cycle_count` đã lọc lô đang có nhiệm vụ `pending`/`pending_approval` nên không tạo trùng.

**Kiểm tra.** Thêm test cho `next_shift_start`: 05:59 → 06:00 cùng ngày; 06:00 → 14:00; 13:00 → 14:00; 22:30 → 06:00 ngày hôm sau (tz UTC+7). Thêm test gọi `generate_abc_cycle_count(None)` hai lần liên tiếp → lần 2 không tạo lại nhiệm vụ cho lô đang chờ đếm.

#### Việc E – Mã ô kệ khi số cột ≥ 10 (FR-MIS-16, lỗi nhỏ)

**Hiện tượng.** `admin_create_bin` (`models.py` dòng 2210): `bid = f"{zone_id}{row_num}-T{level_num}-0{col_num}"`. Chạy thử: admin tạo ô khu C hàng 5 tầng 1 cột 10 → `C5-T1-010`.

**Sửa.**

```python
# trước
bid = f"{zone_id}{row_num}-T{level_num}-0{col_num}"
# sau
bid = f"{zone_id}{row_num}-T{level_num}-{col_num:02d}"
```

**Kiểm tra.** Thêm test: cột 1 → mã kết thúc `-01`; cột 10 → `-10`; mã các ô có sẵn trong dữ liệu mẫu không đổi. `tests/test_bin_adjacency.py` vẫn qua.

## 3. Cần nhóm quyết định / tự kiểm tra (Copilot KHÔNG tự sửa)

### Theo đối chiếu FR/NFR 10/12

1. Ngưỡng 180 giây và 3 lần/24 giờ của Bottleneck chưa có trong tài liệu; nhóm sẽ bổ sung vào mô tả FR-MIS-15.
2. NFR-OUT-03 chỉ quy định quyền xác nhận "Đã xuất kho" (`confirm_shipped`: `outbound`, `manager`) — code đã khớp (chạy thử `layhang` → 403). `create_outbound_order` cho cả `admin`; tài liệu không cấm, nhóm tự quyết, Copilot không sửa.
3. Các điểm chấp nhận cho bản demo, chỉ cần chuẩn bị trả lời khi được hỏi:
   - FR-IN-03 chỉ quét bằng máy quét/nhập tay, không dùng camera.
   - FR-MIS-12 số liệu các tháng trước là dữ liệu mẫu.
   - NFR-MIS-01 PDF khóa bằng cách vẽ thành ảnh, không đặt mật khẩu.
   - NFR-MIS-04 thời gian 15 phút chỉ cấu hình trong code.

### Khác

4. **Render chưa được kiểm.** Nhóm tự mở https://cold-storage-app-rnop.onrender.com/ và kiểm tra bản live có đúng commit `9fec207`, biến `FROSTFLOW_DEMO_PASSWORD` đã đặt, `FROSTFLOW_PUBLIC_DEMO_LOGIN` đúng ý muốn.
5. **Demo cảnh báo nhiệt (FR-MIS-15).** Sau khi khởi động không khu nào có nhãn. Muốn demo: đăng nhập `admin`, giả lập nhiệt (ví dụ khu B 4,8°C). Sau khi làm việc B có thể demo thêm bằng 3 lần QC không đạt nhiệt.
6. **Dữ liệu lưu trong bộ nhớ.** Mỗi lần Render khởi động lại, dữ liệu về dữ liệu mẫu.
7. **Ghi chú nhỏ:** màu badge "% đầy" trên thẻ khu Heatmap (`static/dashboard.js` khoảng dòng 639) và mobile (`static/mobile.js` khoảng dòng 231) gõ cứng `>= 80`. Cùng ngưỡng đã chốt nên hiện không sai.

## 4. Ghi chú

- Kiểm tra chạy trên bản sao cục bộ với server `127.0.0.1:8000`; không ghi dữ liệu lên Render.
- Máy kiểm tra không có thư viện `qrcode` và không cài được gói; dùng module `qrcode` giả lập đặt ngoài repo, nên chưa kiểm được mã QR thật quét được hay không.
- Mật khẩu demo là chuỗi ngẫu nhiên tạo riêng cho lần chạy, không ghi lại.
- Không chạy các test giao diện `tests/*.cjs` (Playwright, cần mạng ngoài), kể cả `tests/test_outbound_decimal.cjs` mới. Nhóm tự chạy, ví dụ `FROSTFLOW_TEST_PORT=8381 node tests/test_receiving_scanner.cjs`.
- Render: chỉ được xem trang chủ, lần này không truy cập được.
- Chưa kiểm: máy quét và máy in thật, hiển thị trên điện thoại thật.
