# FEEDBACK – Kiểm tra tự động FrostFlow WMS

> **Copilot: chỉ làm các việc trong mục 2. Không tự sửa mục 3. Nếu mục 2 ghi 'Không có việc cần sửa' thì không thay đổi code.**

- Thời gian kiểm tra: 12/12/2026 03:46 (giờ Việt Nam, UTC+7)
- Commit được kiểm tra: `0097e5329c581b619e1a8d37e75ef27f001e2acc` (12/12/2026 00:06 +07:00), "Keep the last 0.1 kg of a lot active until stock is zero", repo `anhhao73/FrostFlow_WMS_SuperInfor`, nhánh `main`
- Có 1 commit mới so với lần kiểm trước (`13709a0`): `0097e53` – lô chỉ chuyển `inactive` khi tồn bằng đúng 0 kg (trước đây lô còn 0,1 kg bị ẩn sớm), áp dụng cho lấy hàng và điều chỉnh tồn (FR-INV-04), thêm `tests/test_decimal_residual_stock.py`. Đã đọc diff `models.py` và chạy lại toàn bộ luồng.
- Bản Render: https://cold-storage-app-rnop.onrender.com/

## 1. Kết quả

| # | Mã FR/NFR | Hạng mục | Kết quả | Số liệu / ghi chú |
|---|---|---|---|---|
| 1 | – | `python -m pytest -q tests` | ✅ | 66 test đạt, 36 subtest đạt, 0 hỏng (có thêm `test_decimal_residual_stock.py`; dùng module `qrcode` giả lập, xem mục 4) |
| 2 | FR-MIS-17 | Đăng nhập 11 tài khoản demo | ✅ | 11/11 |
| 3 | FR-IN-01/02 | Tạo ASN (`nhanhang`), sinh mã lô + QR | ✅ | HTTP 200, `ASN-2612-…`, `LOT-2612-…` |
| 4 | FR-IN-03 | Quét mã lô tại cửa nhận (`/api/asn/scan`) | ✅ | HTTP 200, khoảng 0,9 ms, ghi `first_scan_at` (+07:00); `qc` quét → 403 |
| 5 | FR-IN-04 | Đối chiếu thực nhận | ✅ | `matched_wait_qc`, khoảng 0,7 ms |
| 6 | FR-IN-05/06 | QC 10°C (SKU-TAO-08, dải 8~12°C) | ✅ | `qc_passed` |
| 7 | FR-IN-06 | QC 18°C (ngoài dải) | ✅ | `quarantined` |
| 8 | FR-IN-09/10/11, NFR-IN-01 | Gợi ý vị trí + giữ chỗ | ✅ | Khoảng 1,4 ms; ô C1-T2-02, điểm 85,0 (cân bằng tải 87,5 / gần cửa 60 / tầng-khối lượng 100 / cùng nhóm 100). Mở lại gợi ý cho cùng lô: vẫn C1-T2-02 |
| 9 | NFR-IN-06 | Mọi gợi ý đúng vùng nhiệt | ✅ | Các ô gợi ý đều thuộc khu C |
| 10 | FR-IN-12 | Quét sai ô | ✅ bị chặn | HTTP 400 "Sai vị trí gợi ý!" |
| 11 | FR-IN-12 | Quét ô sai vùng nhiệt (A1-T1-01) | ✅ bị chặn | HTTP 400 "Sai vùng nhiệt độ!" |
| 12 | FR-IN-12, NFR-IN-02 | Quét đúng ô | ✅ | HTTP 200, khoảng 0,8 ms |
| 13 | FR-INV-04/13, NFR-INV-01 | Tra cứu thấy lô mới, tồn tăng đúng | ✅ | Khoảng 0,7 ms; SKU-TAO-08 1100 → 1400 kg (+300) |
| 14 | NFR-IN-04 | Hạn dùng hôm qua | ✅ bị từ chối | HTTP 400 "Hạn sử dụng không được nhỏ hơn ngày hiện tại" |
| 15 | Phân quyền | QC tạo ASN | ✅ | HTTP 403 |
| 16 | FR-MIS-09 | Quản lý (không phải admin) giả lập nhiệt độ | ✅ | HTTP 403 |
| 17 | Phân quyền | `layhang`, `nhanhang`, `donggoi`, `ketoan`, `qc`, `cathang` tạo phiếu xuất | ✅ | Cả 6 HTTP 403. Admin tạo được, không tính là lỗi |
| 18 | NFR-IN-03, FR-IN-11 | 10 yêu cầu gợi ý vị trí song song | ✅ | 4 ô được giữ, cả 4 khác nhau; còn lại nhận `no_space` (khu C hết ô hợp lệ); chậm nhất khoảng 6 ms. Lần 2 (sau khi admin thêm 2 ô C5): 2 ô mới được giữ, khác nhau |
| 19 | NFR-MIS-05 | 50 yêu cầu quét/tra cứu đồng thời | ✅ | Tất cả HTTP 200, không có 5xx; chậm nhất khoảng 21 ms |
| 20 | FR-OUT-01/04 | Tạo phiếu xuất (`xuatkho`) + picking list | ✅ | `SO-2612-…`, 1 dòng lấy hàng |
| 21 | FR-OUT-02 | Lô gán theo FEFO | ✅ | LOT-2612-04 (HSD 14/12/2026), lô hạn gần nhất còn dùng được của SKU-BO-01 |
| 22 | FR-INV-07 | Quét sai lô khi lấy hàng | ✅ bị chặn | HTTP 400 (quét lô hết hạn LOT-2612-10 → "đã hết hạn"; quét lô ngừng cấp phát → "đang ngừng cấp phát") |
| 23 | FR-OUT-05, NFR-OUT-01 | Quét đúng lô | ✅ | `picked`, khoảng 0,7 ms |
| 24 | FR-OUT-06 | Đóng gói (`donggoi`) | ✅ | `packed` |
| 25 | FR-OUT-07 | Biên bản bàn giao + PDF | ✅ | `handed_over`; PDF hợp lệ (khoảng 81 KB) |
| 26 | NFR-OUT-03 | `layhang` bấm "Đã xuất kho" | ✅ | HTTP 403 |
| 27 | FR-OUT-09 | Xác nhận xuất khi chưa xác nhận in biên bản | ✅ bị chặn | HTTP 400 |
| 28 | FR-OUT-09, FR-INV-04 | Xác nhận xuất kho, tồn giảm đúng | ✅ | `shipped`; SKU-BO-01 2350 → 2300 kg (−50) |
| 29 | FR-OUT-08 | Thông báo đã xuất | ✅ | Có bản ghi thông báo cho đơn vừa xuất |
| 30 | FR-MIS-09/15 | Admin chỉnh khu C lên 20°C | ✅ | Có nhãn "Bất thường nhiệt độ" |
| 31 | FR-MIS-15 | Khu C về 10°C | ✅ | Hết nhãn (cảm biến 1 + QC 1 = 2 lần trong 24 giờ, dưới ngưỡng 3) |
| 32 | FR-MIS-15 | Khu đang vượt ngưỡng có nhãn | ✅ | Khu B 4,8°C (dải 0~4°C) có nhãn |
| 33 | NFR-MIS-02 | Dashboard 11 vai trò | ✅ | Tất cả HTTP 200, chậm nhất khoảng 5 ms |
| 34 | FR-MIS-01, NFR-MIS-07 | Heatmap phản ánh giao dịch vừa làm | ✅ | Ô C1-T2-02 có lô vừa cất ở lần đọc kế tiếp |
| 35 | FR-IN-02 | Mã chứng từ theo tháng hiện tại | ✅ | 221 mã LOT/ASN/SO trên dashboard đều `2612` |
| 36 | FR-MIS-05, NFR-INV-03 | Audit log | ✅ | Lô vừa cất: 8 bản ghi; `layhang` xem truy vết → 403 |
| 37 | FR-INV-12 | Báo cáo tồn cũ Excel | ✅ | .xlsx hợp lệ (HTTP 200, khoảng 5,6 KB) |
| 38 | – | Log server | ✅ | Không có traceback, không có HTTP 500 |
| 39 | – | Rà code: mã chứng từ gõ cứng tháng | ✅ | Không có; dùng `warehouse_now().strftime("%y%m")` |
| 40 | FR-IN-09, NFR-IN-06 | Rà code: lọc vùng nhiệt | ✅ | `filter_valid_bins`: `sku.temp_min <= z.temp_min <= z.temp_max <= sku.temp_max`, không có khoảng lệch |
| 41 | – | Rà code: giờ máy chủ ở dữ liệu hiển thị | ✅ | `datetime.now()` chỉ còn ở thời gian phiên đăng nhập (`models.py` dòng 587, 598, không hiển thị); commit mới không thêm chỗ dùng giờ máy chủ |
| 42 | FR-MIS-14/15 | Bottleneck: ngưỡng, không gõ cứng số liệu | ✅ | `{fill_pct: 80, ops_sec: 180, temp_anomalies: 3}` lấy từ `bottleneck_thresholds` |
| 43 | – | Trang chủ Render | ⚠️ Chưa xác minh | WebFetch không được cấp quyền mở trang trong lượt chạy tự động |
| 44 | FR-INV-04 | Lô còn 0,1 kg không bị ẩn sớm (commit `0097e53`) | ✅ | `test_decimal_residual_stock.py` đạt; đọc code: `scan_pick_lot`/điều chỉnh tồn chỉ đặt `inactive` khi `weight_kg == 0.0` (đã `round(...,1)` trước đó) |

**Theo đối chiếu FR/NFR 10/12 – trạng thái các việc A–E:**

| Việc | Mã FR/NFR | Trạng thái | Bằng chứng |
|---|---|---|---|
| A. Sửa/vô hiệu hóa Lô hàng | FR-INV-01, NFR-INV-03 | ✅ Đạt (khác hướng dẫn) | Commit `d239319`: `update_lot_master` (sửa HSD/NCC, kiểm tra định dạng và HSD ≥ ngày nhập) và `set_lot_allocation` (cờ `allocation_disabled` = "Ngừng cấp phát cho đơn mới", không xóa lô); API `/api/lot/update`, `/api/lot/allocation`; nút trên màn Tồn kho. Chạy thử lại 12/12: sửa HSD +2 ngày → `near_expiry`, +60 ngày → `normal`; HSD sai → 400; ngừng cấp phát LOT-2612-14 (lô hạn gần nhất SKU-TAO-08) → vẫn tra cứu được, FEFO gán lô kế tiếp; lô đang gán đơn → 400; `cathang`/`layhang` → 403; audit có "Sửa thông tin lô", "Đổi trạng thái cấp phát lô" |
| B. Cộng QC không đạt nhiệt vào Bottleneck | FR-MIS-15 | ✅ Đạt (khác hướng dẫn ở trường hợp nhiều khu, xem mục 3) | Commit `8aca2e6`: `perform_qc` ghi `qc_temp_failures`; `compute_bottlenecks` trả `qc_temp_anomaly_count`, so tổng với ngưỡng 3. Chạy thử: 3 lô SKU-TAO-08 QC 18°C → khu C `qc_temp_anomaly_count` = 4, có nhãn "Bất thường nhiệt độ". Màn Bottleneck hiển thị số này |
| C. Thời gian nhận hàng từ lần quét đầu | FR-MIS-14 | ✅ Đạt | `ASNRecord.first_scan_at`, `mark_asn_scanned`, `/api/asn/scan` (gọi khi quét/nhập mã ở desktop và mobile, không tự đối chiếu). Chạy thử: quét rồi đối chiếu ngay → `dock_avg_receiving_sec` ≈ 0 giây; test ASN chờ 5 giờ + thao tác 3 phút → 180 giây |
| D. Tự tạo kiểm kê luân phiên đầu ca | FR-INV-05 | ✅ Đạt | `CYCLE_COUNT_SHIFT_TIMES = (06:00, 14:00, 22:00)`, `next_cycle_count_shift`, `_cycle_count_shift_loop` trong `lifespan`, `generate_shift_cycle_count` ghi audit người thực hiện hệ thống, không chạy trùng ca; `tests/test_cycle_shift.py` đạt |
| E. Mã ô kệ khi cột ≥ 10 | FR-MIS-16 | ✅ Đạt | `admin_create_bin` dùng `{col_num:02d}`. Chạy thử: cột 10 → `C5-T1-10`, cột 1 → `C5-T1-01`; mã ô có sẵn không đổi |

**Trạng thái các điểm đã báo ở lần trước (FEEDBACK commit `129700e`, 11/12 22:46):**

| Điểm đã báo | Trạng thái |
|---|---|
| Mục 2: không có việc cần sửa | Giữ nguyên, các việc A–E vẫn đạt |
| 3.7 Render chưa kiểm | Còn, chưa xác minh |
| 3.8 Lịch kiểm kê khi Render ngủ | Còn (ghi chú) |
| 3.10 Dữ liệu lưu trong bộ nhớ | Còn (ghi chú) |
| 3.11 Badge "% đầy" gõ cứng `>= 80` ở giao diện | Còn (ghi chú nhỏ) |

## 2. Việc cần sửa (Copilot làm theo)

Không có việc cần sửa. Không thay đổi code.

## 3. Cần nhóm quyết định / tự kiểm tra (Copilot KHÔNG tự sửa)

### Theo đối chiếu FR/NFR 10/12

1. Ngưỡng 180 giây và 3 lần/24 giờ của Bottleneck chưa có trong tài liệu; nhóm sẽ bổ sung vào mô tả FR-MIS-15.
2. NFR-OUT-03 chỉ quy định quyền xác nhận "Đã xuất kho" (`confirm_shipped`: `outbound`, `manager`) — code đã khớp (chạy thử `layhang` → 403). `create_outbound_order` cho cả `admin`; tài liệu không cấm, nhóm tự quyết, Copilot không sửa.
3. Các điểm chấp nhận cho bản demo, chỉ cần chuẩn bị trả lời khi được hỏi:
   - FR-IN-03 chỉ quét bằng máy quét/nhập tay, không dùng camera.
   - FR-MIS-12 số liệu các tháng trước là dữ liệu mẫu.
   - NFR-MIS-01 PDF khóa bằng cách vẽ thành ảnh, không đặt mật khẩu.
   - NFR-MIS-04 thời gian 15 phút chỉ cấu hình trong code.
4. **Việc B làm khác hướng dẫn ở một điểm:** khi dải nhiệt của SKU khớp nhiều khu (hoặc không khớp khu nào), lần QC lệch nhiệt **không** cộng cho khu nào mà hiện riêng ở cửa nhận (`dock_unattributed_qc_temp_count`). Hướng dẫn đã chốt là "khớp nhiều khu thì cộng cho từng khu". Với 11 SKU mẫu, mỗi SKU chỉ khớp đúng một khu nên kết quả demo không khác; chỉ khác khi admin tạo SKU có dải nhiệt rộng. Nhóm quyết định giữ cách này (và ghi vào mô tả FR-MIS-15) hay đổi lại.
5. **Việc A dùng "Ngừng cấp phát cho đơn mới" thay cho trạng thái `inactive`.** Lô vẫn giữ trạng thái vật lý, số kg và chỗ trên kệ, chỉ không được FEFO chọn. Đáp ứng "vô hiệu hóa, không xóa vật lý" của FR-INV-01; khi thuyết trình nên giải thích đây là cách vô hiệu hóa lô. Số "khả dụng" trên tổng quan nay đã loại lô ngừng cấp phát và trừ phần đã giữ cho đơn (commit `677cba7`).
6. **Việc C:** nút chọn lô trong danh sách chỉ điền mã, không ghi mốc quét, nên lượt nhận làm bằng nút này không vào số trung bình. Khi demo FR-MIS-14, quét hoặc gõ mã vào ô rồi bấm Enter/chuyển ô.

### Khác

7. **Render chưa được kiểm.** Nhóm tự mở https://cold-storage-app-rnop.onrender.com/ và kiểm tra bản live đúng commit `0097e53`, biến `FROSTFLOW_DEMO_PASSWORD` đã đặt, `FROSTFLOW_PUBLIC_DEMO_LOGIN` đúng ý muốn.
8. **Lịch kiểm kê đầu ca (FR-INV-05)** chỉ chạy khi tiến trình đang hoạt động; Render Free ngủ thì không bảo đảm đúng giờ (README đã ghi).
9. **Demo cảnh báo nhiệt (FR-MIS-15).** Sau khi khởi động không khu nào có nhãn. Muốn demo: `admin` giả lập nhiệt (ví dụ khu B 4,8°C), hoặc làm 3 lần QC không đạt nhiệt cho một SKU kho mát.
10. **Dữ liệu lưu trong bộ nhớ.** Mỗi lần Render khởi động lại, dữ liệu về dữ liệu mẫu.
11. **Ghi chú nhỏ:** màu badge "% đầy" trên thẻ khu Heatmap (`static/dashboard.js` dòng 655) và mobile (`static/mobile.js` dòng 231) gõ cứng `>= 80`. Cùng ngưỡng đã chốt nên hiện không sai.

## 4. Ghi chú

- Kiểm tra chạy trên bản sao cục bộ với server `127.0.0.1:8000`; không ghi dữ liệu lên Render.
- Máy kiểm tra không có thư viện `qrcode` và không cài được gói; dùng module `qrcode` giả lập đặt ngoài repo, nên chưa kiểm được mã QR thật quét được hay không.
- Mật khẩu demo là chuỗi ngẫu nhiên tạo riêng cho lần chạy, không ghi lại.
- Không chạy các test giao diện `tests/*.cjs` (Playwright, cần mạng ngoài), kể cả `test_decimal_residual_stock.cjs` mới. Nút "Sửa thông tin lô"/"Ngừng cấp phát" và hiển thị số QC lệch nhiệt trên màn Bottleneck chỉ kiểm qua đọc code và API. Nhóm tự chạy, ví dụ `FROSTFLOW_TEST_PORT=8381 node tests/test_lot_master_ui.cjs`.
- Vòng lặp kiểm kê đầu ca không chờ được tới giờ ca thật; chỉ kiểm qua test đơn vị và đọc code.
- Render: chỉ được xem trang chủ; lần này WebFetch không được cấp quyền trong lượt chạy tự động.
- Không kiểm riêng qua API trường hợp lấy hàng để lô còn đúng 0,1 kg; chỉ dựa vào test đơn vị và đọc code.
- Chưa kiểm: máy quét và máy in thật, hiển thị trên điện thoại thật.
