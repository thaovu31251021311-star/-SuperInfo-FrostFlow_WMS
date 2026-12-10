# FEEDBACK – Kiểm tra tự động FrostFlow WMS

> **Copilot: chỉ làm các việc trong mục 2. Không tự sửa mục 3. Nếu mục 2 ghi 'Không có việc cần sửa' thì không thay đổi code.**

- Thời gian kiểm tra: 10/12/2026 18:46 (giờ Việt Nam, UTC+7)
- Commit được kiểm tra: `28665d27da8bed63d6d719cc333b13b82c98965e` (10/12/2026 15:03 +07:00), "Check lot expiry at FEFO allocation, picking and shipment", repo `anhhao73/FrostFlow_WMS_SuperInfor`, nhánh `main`
- Thay đổi so với lần kiểm trước (`bd84355`): `models.py` thêm `_outbound_lot_status` (lô có HSD < ngày kho hiện tại được coi là `expired` ngay, không chờ lượt quét hạn dùng); áp dụng ở `assign_fefo`, `_scan_pick_lot` và kiểm tra trước khi trừ tồn ở `_confirm_shipped`. HSD in trên tem vẫn tính hết ngày (lô hết hạn hôm nay vẫn xuất được). Thêm `tests/test_fefo_expiry_rollover.py` (4 test), sửa nhãn/bản dịch nhỏ ở `static/`, `templates/`. Không đổi phần liên quan việc A, C, D.
- Bản Render: https://cold-storage-app-rnop.onrender.com/

## 1. Kết quả

| # | Mã FR/NFR | Hạng mục | Kết quả | Số liệu / ghi chú |
|---|---|---|---|---|
| 1 | – | `python -m pytest -q tests` | ✅ | 47 test đạt, 31 subtest đạt, 0 hỏng (dùng module `qrcode` giả lập, xem mục 4) |
| 2 | FR-MIS-17 | Đăng nhập 11 tài khoản demo (`/api/login`) | ✅ | 11/11 |
| 3 | FR-IN-01/02 | Tạo ASN (`nhanhang`), sinh mã lô + QR | ✅ | HTTP 200, `ASN-2612-…`, `LOT-2612-…`, có `qr_svg` |
| 4 | FR-IN-03/04 | Quét mã lô + đối chiếu thực nhận | ✅ | `matched_wait_qc`, khoảng 1 ms. Quét và đối chiếu vẫn là cùng một lệnh `/api/asn/match` (xem việc A) |
| 4b | FR-IN-03/04 | Máy quét gõ mã + Enter không tự gửi phiếu (mới ở commit này) | ✅ (rà code) | `keydown` Enter trên `#match-ref`/`#m-match-ref` bị `preventDefault`; ô khối lượng để trống, phải tự nhập. Chưa chạy `tests/test_receiving_scanner.cjs` (xem mục 4) |
| 5 | FR-IN-05/06 | QC 10°C (SKU-TAO-08, dải 8~12°C) | ✅ | `qc_passed` |
| 6 | FR-IN-06 | QC 18°C (ngoài dải) | ✅ | `quarantined` |
| 7 | FR-IN-09/10/11, NFR-IN-01 | Gợi ý vị trí + giữ chỗ | ✅ | Khoảng 2 ms; ô C1-T2-02, điểm 85,2 (cân bằng tải 88 / gần cửa 60 / tầng-khối lượng 100 / cùng nhóm 100) |
| 8 | NFR-IN-06 | Mọi gợi ý đúng vùng nhiệt | ✅ | 4 ô gợi ý đều thuộc khu C |
| 9 | FR-IN-12 | Quét sai ô (C2-T1-02, cùng khu C) | ✅ bị chặn | HTTP 400 "Sai vị trí gợi ý!" |
| 10 | FR-IN-12 | Quét ô sai vùng nhiệt (A1-T1-01) | ✅ bị chặn | HTTP 400 "CHẶN THAO TÁC (FR-IN-12): Sai vùng nhiệt độ!" |
| 11 | FR-IN-12, NFR-IN-02 | Quét đúng ô | ✅ | HTTP 200, khoảng 1 ms |
| 12 | FR-INV-04/13, NFR-INV-01 | Tra cứu thấy lô mới, tồn tăng đúng | ✅ | Khoảng 1 ms; tồn SKU-TAO-08 1100 → 1400 kg (+300) |
| 13 | NFR-IN-04 | Hạn dùng hôm qua | ✅ bị từ chối | HTTP 400 "Hạn sử dụng không được nhỏ hơn ngày hiện tại" |
| 14 | Phân quyền | QC tạo ASN | ✅ | HTTP 403 |
| 15 | FR-MIS-09 | Quản lý (không phải admin) giả lập nhiệt độ | ✅ | HTTP 403 |
| 16 | NFR-OUT-03 | `layhang`, `nhanhang`, `donggoi`, `ketoan`, `qc`, `cathang` tạo phiếu xuất | ✅ | Cả 6 HTTP 403 |
| 17 | NFR-IN-03, FR-IN-11 | 10 yêu cầu gợi ý vị trí song song | ✅ | 4 ô được giữ, cả 4 khác nhau; 6 yêu cầu nhận None (khu C hết ô hợp lệ, hợp lệ); chậm nhất khoảng 7 ms |
| 18 | NFR-MIS-05 | 50 yêu cầu quét/tra cứu đồng thời | ✅ | Không có HTTP 5xx (mã 200/400 đúng nghiệp vụ); chậm nhất khoảng 20 ms |
| 19 | FR-OUT-01/04 | Tạo phiếu xuất (`xuatkho`) + picking list | ✅ | `SO-2612-…`, 1 dòng picking |
| 20 | FR-OUT-02 | Lô gán theo FEFO | ✅ | LOT-2612-04 (HSD 12/12/2026), đúng lô hạn dùng gần nhất của SKU-BO-01 |
| 21 | FR-INV-07 | Quét sai lô khi lấy hàng | ✅ bị chặn | HTTP 400 "SAI LÔ FEFO" |
| 22 | FR-OUT-05, NFR-OUT-01 | Quét đúng lô | ✅ | Đơn sang `picked`, khoảng 1 ms |
| 23 | FR-OUT-06 | Đóng gói (`donggoi`) | ✅ | Có mã vận đơn `AWB-…` |
| 24 | FR-OUT-07 | Ký biên bản bàn giao + tải PDF biên bản | ✅ | `handed_over`; PDF hợp lệ (khoảng 79 KB) |
| 25 | NFR-OUT-03 | `layhang` xác nhận xuất kho | ✅ | HTTP 403 |
| 26 | FR-OUT-09 | Xác nhận xuất khi chưa xác nhận đã in biên bản | ✅ bị chặn | HTTP 400 |
| 27 | FR-OUT-09, FR-INV-04 | Xác nhận xuất kho, tồn giảm đúng | ✅ | `shipped`; tồn SKU-BO-01 2350 → 2300 kg (−50) |
| 28 | FR-OUT-08 | Thông báo đã xuất cho khách | ✅ | Có bản ghi Email/SMS cho đơn vừa xuất |
| 29 | FR-MIS-09/15 | Admin chỉnh khu C lên 20°C | ✅ | Có nhãn "Bất thường nhiệt độ" |
| 30 | FR-MIS-15 | Admin chỉnh khu C về 10°C | ✅ | Hết nhãn (1 lần lệch trong 24 giờ, dưới ngưỡng 3) |
| 31 | FR-MIS-15 | Khu đang vượt ngưỡng có nhãn | ✅ | Khu B đặt 4,8°C (dải 0~4°C) thì có nhãn |
| 32 | NFR-MIS-02 | Dashboard 11 vai trò | ✅ | Tất cả HTTP 200, chậm nhất khoảng 4 ms |
| 33 | FR-MIS-01, NFR-MIS-07 | Heatmap phản ánh giao dịch vừa làm | ✅ | Ô C1-T2-02 chứa lô vừa cất (300 kg, 12%) ngay ở lần đọc kế tiếp |
| 34 | FR-MIS-14/15 | Bottleneck (việc B) | ✅ | 3 khu, ngưỡng `{fill_pct: 80, ops_sec: 180, temp_anomalies: 3}`. Rà code: `get_zone_fill_pct` dùng max(Σ khối lượng/Σ tải, Σ thể tích/Σ thể tích tối đa) trên ô đã cấu hình, cùng cách Heatmap; dấu `>=` cho lấp đầy; thời gian theo khu chỉ dùng mẫu `putaway` và `pick`; không có chỗ nào khác gõ cứng 80/180/3 cho phân loại bottleneck |
| 35 | FR-MIS-14 | Thời gian nhận hàng tại cửa (việc A) | ❌ chưa làm | Không có `/api/asn/scan`, không có `first_scanned_at`. `dock_avg_receiving_sec` = 0,0 giây trong lần chạy (ASN tạo rồi đối chiếu ngay), chứng tỏ vẫn tính từ lúc tạo ASN |
| 36 | FR-MIS-15, FR-IN-05/06 | Đếm QC ngoài dải ở cửa nhận (việc D) | ❌ chưa làm | `compute_bottlenecks` chỉ trả `dock_avg_receiving_sec`, `thresholds`, `zones`; không có `dock_qc_temp_anomaly_count`. Lần QC 18°C không được đếm ở đâu |
| 37 | FR-MIS-16 | Mã ô khi số cột ≥ 10 (việc C) | ❌ chưa làm | `admin_create_bin` vẫn dùng `-0{col_num}` → cột 10 thành `-010` |
| 38 | FR-IN-02 | Mã chứng từ theo tháng hiện tại | ✅ | 213 mã LOT/ASN/SO trên dashboard đều là `2612` |
| 39 | FR-MIS-05, NFR-INV-03 | Audit log ghi các thao tác vừa làm | ✅ | Truy vết lô vừa cất: 6 bản ghi; đơn vừa xuất: 9 bản ghi qua `/api/audit/trace` |
| 40 | FR-MIS-05 | `layhang` xem truy vết toàn kho | ✅ | HTTP 403 |
| 41 | FR-INV-12 | Báo cáo tồn cũ Excel (`/api/export?kind=aging&days=30`) | ✅ | File .xlsx mở được, sheet "Tuổi tồn kho", 7 dòng |
| 42 | – | Log server | ✅ | Không có traceback, không có HTTP 500 |
| 43 | – | Rà code: mã chứng từ gõ cứng tháng | ✅ | Không có; mã lấy theo `warehouse_now().strftime("%y%m")` |
| 44 | FR-IN-09, NFR-IN-06 | Rà code: lọc vị trí theo vùng nhiệt | ✅ | `filter_valid_bins` yêu cầu `sku.temp_min <= zone.temp_min <= zone.temp_max <= sku.temp_max`, không có khoảng lệch |
| 45 | – | Rà code: giờ máy chủ ở dữ liệu hiển thị | ✅ | Server dùng `warehouse_now()` (UTC+7); `datetime.now()` ở `models.py` dòng 580, 591 chỉ dùng cho phiên đăng nhập |
| 46 | – | Trang chủ Render | ⚠️ Chưa xác minh | WebFetch không được cấp quyền kịp |
| 47 | FR-OUT-02, FR-INV-07, FR-OUT-09 | Lô quá HSD bị loại khi gán FEFO, lấy hàng, chốt xuất (mới ở commit này) | ✅ | Rà code `_outbound_lot_status` + 4 test `tests/test_fefo_expiry_rollover.py` đạt (lô hết hạn sau nửa đêm không được gán, không lấy được, không trừ tồn/không gửi thông báo; HSD hôm nay vẫn hợp lệ). Chạy thử API: FEFO vẫn gán đúng LOT-2612-04 (HSD 12/12/2026) |

**Trạng thái các lỗi/điểm đã báo ở lần trước (FEEDBACK commit `702201c`, kiểm `bd84355`):**

| Điểm đã báo | Trạng thái |
|---|---|
| Việc A – thời gian nhận hàng từ lần quét đầu (FR-MIS-14, FR-IN-03/04) | Còn, chưa làm (commit `28665d2` không đụng tới) |
| Việc D – đếm QC ngoài dải ở cửa nhận (FR-MIS-15, FR-IN-05/06) | Còn, chưa làm |
| Việc C – mã ô cột ≥ 10 (FR-MIS-16) | Còn, chưa làm |
| 3.1 Demo cảnh báo nhiệt cần admin giả lập | Còn (ghi chú cho nhóm) |
| 3.3 Ngưỡng Bottleneck | Đã chốt giữ nguyên: lấp đầy ≥ 80%, 180 giây, 3 lần/24 giờ (việc B, đã khớp) |
| 3.4 Quyền tạo phiếu xuất của admin (NFR-OUT-03) | Đã chốt giữ nguyên: `create_outbound_order` cho `admin`; `confirm_shipped` chỉ `outbound`, `manager`. Không sửa |
| 3.5 Render chưa kiểm | Còn, chưa xác minh |
| 3.6 Dữ liệu lưu trong bộ nhớ | Còn (ghi chú) |

## 2. Việc cần sửa (Copilot làm theo)

> **Yêu cầu của nhóm (chốt 10/12).** Ba việc dưới đây là quyết định nhóm đã chốt sau khi đối chiếu List FR_NFR, không phải lỗi kiểm tra tự động tìm ra. Làm theo thứ tự A → D → C. Mỗi việc làm xong phải chạy lại `python -m pytest -q tests` và tất cả test cũ vẫn qua (trừ chỗ test cũ phải sửa theo đúng yêu cầu, có ghi rõ bên dưới).

### Việc A – Thời gian nhận hàng tại cửa tính từ lần quét đầu tiên (FR-MIS-14, FR-IN-03/04)

**Hiện tượng.** `match_asn_receiving` (`models.py`, khoảng dòng 863–890, lệnh ghi mẫu ở dòng 888) gọi:

```python
if asn.created_at:
    self._record_operation("receiving", "", datetime.fromisoformat(asn.created_at))
```

nên `dock_avg_receiving_sec` tính từ lúc **tạo ASN** (khai báo trước) đến lúc đối chiếu, không phải thời gian nhận hàng tại cửa. Tái hiện: tạo ASN rồi đối chiếu ngay → `dock_avg_receiving_sec` ≈ 0–1 giây; tạo ASN hôm trước, hôm sau mới đối chiếu → ra hàng chục nghìn giây. Ngoài ra quét mã lô (FR-IN-03) và đối chiếu (FR-IN-04) đang là cùng một lệnh `/api/asn/match`.

**Sửa.**
1. `models.py`, dataclass `ASNRecord`: thêm trường `first_scanned_at: str = ""` (sau `created_at`).
2. `models.py`: thêm hàm mới, ví dụ:

```python
def scan_asn(self, user: Optional[UserAccount], asn_id_or_lot: str) -> dict:
    """FR-IN-03: Quét mã lô/ASN tại cửa nhận; ghi lần quét đầu tiên."""
    self.require_roles(user, {"admin", "manager", "receiver"})
    ref = _extract_qr_identifier(asn_id_or_lot)
    with self._global_lock:
        asn = self.asns.get(ref) or next((a for a in self.asns.values() if a.lot_code == ref or a.asn_code == ref), None)
        if not asn:
            raise ValueError("Không tìm thấy mã lô/ASN trên hệ thống (FR-IN-03).")
        if asn.status == "putaway_done":
            raise ValueError("Lô đã cất hàng, không thể quét nhận lại.")
        if not asn.first_scanned_at:
            asn.first_scanned_at = warehouse_now().isoformat(timespec="seconds")
            self.log_audit(user, "Inbound", "Quét mã lô tại cửa nhận (FR-IN-03)", asn.lot_code, f"Lần quét đầu {asn.first_scanned_at}")
        return asdict(asn)
```

   Chỉ ghi lần đầu; các lần quét sau không đổi `first_scanned_at`. Trả thông tin ASN (SKU, khối lượng dự kiến, NCC…) để nhân viên nhập khối lượng.
3. `match_asn_receiving`: thay đoạn `if asn.created_at: ...` bằng

```python
if asn.first_scanned_at:
    self._record_operation("receiving", "", datetime.fromisoformat(asn.first_scanned_at))
```

   ASN chưa quét (không có `first_scanned_at`) vẫn đối chiếu bình thường nhưng **không** ghi mẫu thời gian, nên không vào trung bình.
4. `app.py`: thêm `async def api_asn_scan(request)` (đọc `data["asn_ref"]`, gọi `store.scan_asn`, `PermissionError` → 403, lỗi khác → 400, trả `{"status": "ok", "asn": ...}`) và route `Route("/api/asn/scan", api_asn_scan, methods=["POST"])` cạnh `/api/asn/match`.
5. Giao diện desktop (`templates/dashboard.html`, `static/dashboard.js`) và mobile (`templates/mobile.html`, `static/mobile.js`): luồng là **quét/nhập mã → gọi `/api/asn/scan` → hiện thông tin ASN → nhập khối lượng → bấm đối chiếu (`/api/asn/match`)**. Giữ việc chặn Enter ở ô mã (không tự gửi đối chiếu), nhưng có thể dùng Enter/nút "Quét" để gọi `/api/asn/scan`. Hàng đợi offline của mobile giữ như cũ.
6. `static/dashboard.js` dòng khoảng 1526: đổi nhãn `'TB chờ hàng về (tạo ASN → đối chiếu): {duration}'` thành nhãn đúng định nghĩa mới, ví dụ `'TB nhận hàng tại cửa (quét → đối chiếu): {duration}'` (cập nhật cả bản dịch trong `static/i18n-overview.js` dòng khoảng 148). Chỉ số hiển thị ở mức toàn kho/cửa nhận, không gán theo khu.

**Kiểm tra.**
- Sửa test cũ `tests/test_operational_metrics.py::test_completed_operations_use_actual_elapsed_time_and_month`: trước khi `self.now += timedelta(seconds=13)` thêm `store.scan_asn(self.roles["receiver"], asn["id"])` để vẫn ra 13 giây.
- Thêm test mới (ví dụ `tests/test_dock_receiving_scan.py`): (1) quét → `now += 20s` → đối chiếu → đúng 1 mẫu `receiving`, `dock_avg_receiving_sec == 20`; (2) đối chiếu không quét → không có mẫu `receiving`, `dock_avg_receiving_sec` là `None`; (3) quét 2 lần cách nhau 10s → `first_scanned_at` giữ lần đầu; (4) `qc` gọi `scan_asn` → `PermissionError`.
- Tất cả test cũ vẫn qua.

### Việc D – Đếm nhiệt độ QC ngoài dải ở cửa nhận (FR-MIS-15, FR-IN-05/06)

**Hiện tượng.** `compute_bottlenecks` (`models.py`, khoảng dòng 1962–2018) chỉ đếm `temp_history` của từng khu; kết quả QC (`perform_qc`, khoảng dòng 892) không được đếm ở đâu. Tái hiện: 3 lần QC 18°C cho SKU-TAO-08 (dải 8~12°C) → `bottlenecks` không có số đếm nào thay đổi.

**Nhóm chốt:** lần QC có nhiệt độ lõi ngoài dải chuẩn của SKU được đếm **riêng ở mức cửa nhận/toàn kho**; **không** cộng vào `temp_anomaly_count` của khu A/B/C nào và không thêm nhãn "Bất thường nhiệt độ" cho khu.

**Sửa.**
1. `models.py` `__init__` (cạnh `self.temp_history`, khoảng dòng 361): thêm `self.qc_temp_history: List[dict] = []`.
2. `perform_qc`: ngay sau khi tính `temp_ok`, ghi một bản ghi và cắt cửa sổ 24 giờ:

```python
now = warehouse_now()
self.qc_temp_history.insert(0, {
    "timestamp": now.isoformat(timespec="seconds"),
    "asn_id": asn.id, "lot_code": asn.lot_code, "sku_code": asn.sku_code,
    "core_temp": core_temp, "in_range": temp_ok,
})
cutoff = now - timedelta(hours=24)
self.qc_temp_history[:] = [r for r in self.qc_temp_history if self._warehouse_timestamp(r["timestamp"]) >= cutoff]
```

3. `compute_bottlenecks`: đếm `dock_qc = sum(1 for r in self.qc_temp_history if not r["in_range"] and cutoff <= self._warehouse_timestamp(r["timestamp"]) <= now)`; thêm vào dict trả về, cạnh `dock_avg_receiving_sec`:

```python
"dock_qc_temp_anomaly_count": dock_qc,
"dock_bottleneck_types": ["Bất thường nhiệt độ tại cửa nhận"] if dock_qc >= th["temp_anomalies"] else [],
```

   Không đổi cách tính `temp_anomaly_count`/`bottleneck_types` của các khu.
4. `static/dashboard.js` `renderBottlenecks` (cạnh `dock-time-label`) và phần Dashboard tương ứng: hiển thị số lần QC ngoài dải 24 giờ ở cửa nhận và nhãn "Bất thường nhiệt độ tại cửa nhận" (badge đỏ) khi `dock_bottleneck_types` không rỗng. Thêm bản dịch nếu có i18n.

**Kiểm tra.** Thêm test mới (ví dụ `tests/test_dock_qc_temperature.py`, dùng `patch("models.warehouse_now")` như `test_operational_metrics.py`):
- 3 lần QC ngoài dải trong 24 giờ → `dock_qc_temp_anomaly_count == 3` và `"Bất thường nhiệt độ tại cửa nhận" in dock_bottleneck_types`.
- `temp_anomaly_count` của mọi khu không đổi so với trước khi QC; không khu nào bị thêm nhãn "Bất thường nhiệt độ".
- QC đạt không làm tăng số đếm.
- Bản ghi QC ngoài dải cũ hơn 24 giờ (dời `now` thêm 25 giờ) không được đếm.
- Tất cả test cũ vẫn qua.

### Việc C – Mã ô kệ khi số cột ≥ 10 (FR-MIS-16)

**Hiện tượng.** `admin_create_bin` (`models.py`, khoảng dòng 2205–2210):

```python
bid = f"{zone_id}{row_num}-T{level_num}-0{col_num}"
```

Tạo ô cột 10 → mã `…-010` thay vì `…-10`.

**Sửa.**

```python
bid = f"{zone_id}{row_num}-T{level_num}-{col_num:02d}"
```

**Kiểm tra.** Thêm test: tạo ô cột 1 → mã kết thúc `-01`; cột 10 → `-10`; mã các ô có sẵn trong dữ liệu mẫu không đổi. Tất cả test cũ (kể cả `tests/test_bin_adjacency.py`) vẫn qua.

## 3. Cần nhóm quyết định / tự kiểm tra (Copilot KHÔNG tự sửa)

1. **Render chưa được kiểm.** Nhóm tự mở https://cold-storage-app-rnop.onrender.com/ và kiểm tra:
   - Bản live có đúng commit `28665d2` không.
   - Biến môi trường `FROSTFLOW_DEMO_PASSWORD` đã đặt chưa.
   - `FROSTFLOW_PUBLIC_DEMO_LOGIN` đã đặt theo ý muốn chưa.
2. **Demo cảnh báo nhiệt (FR-MIS-15).** Sau khi khởi động không khu nào có nhãn "Bất thường nhiệt độ". Muốn demo, đăng nhập `admin` và dùng chức năng giả lập nhiệt độ (ví dụ đặt khu B 4,8°C).
3. **Dữ liệu lưu trong bộ nhớ.** Mỗi lần Render khởi động lại, dữ liệu trở về dữ liệu mẫu.
4. **Ghi chú nhỏ (ngoài phân loại bottleneck):** màu badge "% đầy" trên thẻ khu Heatmap (`static/dashboard.js` khoảng dòng 639) và tóm tắt khu trên mobile (`static/mobile.js` khoảng dòng 231) gõ cứng `>= 80`. Cùng giá trị ngưỡng 80% đã chốt nên hiện không sai; nếu sau này đổi `bottleneck_thresholds["fill_pct"]` thì nhóm cân nhắc đọc từ `bottlenecks.thresholds`.

Các điểm đã chốt, không còn chờ quyết định: quyền tạo phiếu xuất của `admin` (giữ nguyên), ngưỡng Bottleneck (giữ 80% với `>=`, 180 giây, 3 lần/24 giờ), định nghĩa thời gian nhận hàng (việc A), cách tính nhiệt độ QC (việc D), mã ô cột ≥ 10 (việc C).

## 4. Ghi chú

- Kiểm tra chạy trên bản sao cục bộ (`git clone`) với server `127.0.0.1:8000`. Không ghi dữ liệu nào lên Render.
- Máy kiểm tra không có thư viện `qrcode` và không cài được gói. Dùng module `qrcode` giả lập đặt ngoài repo (không tạo mã QR thật), nên chưa kiểm tra được mã QR quét được hay không.
- Mật khẩu demo là chuỗi ngẫu nhiên tạo riêng cho lần chạy này, không ghi lại.
- Không chạy các test giao diện `tests/*.cjs` (Playwright) vì môi trường kiểm tra chặn mạng ngoài. Thay đổi giao diện của commit `bd84355` (Enter ở ô mã không tự gửi, bỏ 600 kg mặc định) và nhãn mới ở `28665d2` chỉ được kiểm bằng đọc code. Nhóm tự chạy: `FROSTFLOW_TEST_PORT=8381 node tests/test_receiving_scanner.cjs`.
- Render: chỉ được xem trang chủ, lần này không truy cập được.
- Chưa kiểm: máy quét và máy in thật, hiển thị trên điện thoại thật.
