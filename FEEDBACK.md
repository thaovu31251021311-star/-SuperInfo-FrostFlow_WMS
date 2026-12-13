# FEEDBACK – Kiểm tra tự động FrostFlow WMS

> **Copilot: chỉ làm các việc trong mục 2. Không tự sửa mục 3. Nếu mục 2 ghi 'Không có việc cần sửa' thì không thay đổi code.**

- Thời gian kiểm tra: 13/12/2026 13:46 (giờ Việt Nam, UTC+7)
- Commit được kiểm tra: `f5992a144adfec666cb6a22476c5402d5add9f75` (13/12/2026 12:07 +07:00), "Validate ASN weight and expiry before saving a new SKU", repo `anhhao73/FrostFlow_WMS_SuperInfor`, nhánh `main`
- Có 1 commit mới so với lần kiểm trước (`6726774`), chỉ đổi giao diện, không đổi `models.py`/`app.py`:
  - `f5992a1` (12:07) – FR-IN-01, NFR-IN-04: form tạo ASN (`static/dashboard.js`, handler `submit` của `#asn-form`) kiểm khối lượng > 0 và hạn dùng ≥ ngày kho (`warehouseDateAfter(0)`, giờ VN) **trước** khi tạo SKU mới (`/api/sku/upsert`), giữ nội dung form để sửa; thêm `#asn-error` trong `templates/dashboard.html`, nhãn 5 ngôn ngữ ở `static/i18n-workflows.js`, test `tests/test_asn_custom_sku_validation.cjs`.
  - Đã chạy lại toàn bộ test Python, **lần này chạy được cả 30 test giao diện `tests/*.cjs`** (Playwright có sẵn trên máy), và toàn bộ luồng qua API.
- Bản Render: https://cold-storage-app-rnop.onrender.com/

## 1. Kết quả

| # | Mã FR/NFR | Hạng mục | Kết quả | Số liệu / ghi chú |
|---|---|---|---|---|
| 1 | FR-IN-10 | `python -m pytest -q tests` (môi trường sạch, không đặt biến demo) | ✅ | **74 đạt, 0 hỏng**, 41 subtest đạt. Dùng module `qrcode` giả lập (mục 4) |
| 1b | Giao diện (FR-IN-01, FR-IN-10, FR-MIS-07/08, FR-INV-01…) | 30 test Playwright `tests/*.cjs` (mỗi test một server mới, `FROSTFLOW_PUBLIC_DEMO_LOGIN=1`) | ✅ | **30/30 đạt**, log server không có traceback |
| 2 | FR-MIS-17 | Đăng nhập 11 tài khoản demo | ✅ | 11/11 |
| 3 | FR-IN-01/02 | Tạo ASN (`nhanhang`), sinh mã lô + QR | ✅ | HTTP 200, `ASN-2612-…`, `LOT-2612-…` |
| 4 | FR-IN-03 | Quét mã lô tại cửa nhận (`/api/asn/scan`) | ✅ | HTTP 200, khoảng 1,6 ms; `qc` quét → 403 |
| 5 | FR-IN-04 | Đối chiếu thực nhận | ✅ | HTTP 200, khoảng 1,3 ms |
| 6 | FR-IN-05/06 | QC 10°C (SKU-TAO-08, dải 8~12°C) | ✅ | `qc_passed` |
| 7 | FR-IN-06 | QC 18°C (ngoài dải) | ✅ | `quarantined` |
| 8 | FR-IN-09/10/11, NFR-IN-01 | Gợi ý vị trí + giữ chỗ | ✅ | Khoảng 17 ms (lần gọi đầu); ô C1-T2-02 được giữ, tổng điểm 85,2 (balance 88 / door 60 / level_weight 100 / same_group 100) |
| 9 | NFR-IN-06 | Mọi gợi ý đúng vùng nhiệt | ✅ | Các ô gợi ý đều thuộc khu C |
| 10 | FR-IN-12 | Quét sai ô | ✅ bị chặn | HTTP 400 "Sai vị trí gợi ý!" |
| 11 | FR-IN-12 | Quét ô sai vùng nhiệt (A1-T1-01) | ✅ bị chặn | HTTP 400 "Sai vùng nhiệt độ!" |
| 12 | FR-IN-12, NFR-IN-02 | Quét đúng ô | ✅ | HTTP 200, khoảng 1,4 ms |
| 13 | FR-INV-04/13, NFR-INV-01 | Tra cứu thấy lô mới, tồn tăng đúng | ✅ | SKU-TAO-08 1100 → 1400 kg (+300) |
| 14 | NFR-IN-04 | Hạn dùng hôm qua | ✅ bị từ chối | HTTP 400 "Hạn sử dụng không được nhỏ hơn ngày hiện tại" |
| 15 | Phân quyền | QC tạo ASN | ✅ | HTTP 403 |
| 16 | FR-MIS-09 | Quản lý (không phải admin) giả lập nhiệt độ | ✅ | HTTP 403 |
| 17 | Phân quyền | `layhang`, `nhanhang`, `donggoi`, `ketoan`, `qc`, `cathang` tạo phiếu xuất | ✅ | Cả 6 HTTP 403. Admin tạo được, không tính là lỗi |
| 18 | NFR-IN-03, FR-IN-11 | 10 yêu cầu gợi ý vị trí song song | ✅ | 4 ô được giữ, cả 4 khác nhau; 6 yêu cầu còn lại nhận `no_space` (khu C hết ô hợp lệ); chậm nhất khoảng 7,8 ms |
| 19 | NFR-MIS-05 | 50 yêu cầu quét/tra cứu đồng thời | ✅ | Tất cả HTTP 200, không có 5xx; chậm nhất khoảng 23 ms |
| 20 | FR-OUT-01/04 | Tạo phiếu xuất (`xuatkho`) + picking list | ✅ | `SO-2612-…`, 1 dòng lấy hàng |
| 21 | FR-OUT-02 | Lô gán theo FEFO | ✅ | LOT-2612-04 (HSD 15/12/2026), lô hạn gần nhất còn dùng được của SKU-BO-01 |
| 22 | FR-INV-07 | Quét sai lô khi lấy hàng | ✅ bị chặn | HTTP 400 "SAI LÔ FEFO (FR-INV-07)" khi quét LOT-2612-01 thay cho LOT-2612-04 |
| 23 | FR-OUT-05, NFR-OUT-01 | Quét đúng lô | ✅ | `picked`, khoảng 1,1 ms |
| 24 | FR-OUT-06 | Đóng gói (`donggoi`) | ✅ | `packed` |
| 25 | FR-OUT-07 | Biên bản bàn giao + PDF | ✅ | `handed_over`; PDF hợp lệ (khoảng 80 KB) |
| 26 | NFR-OUT-03 | `layhang` bấm "Đã xuất kho" | ✅ | HTTP 403 |
| 27 | FR-OUT-09 | Xác nhận xuất khi chưa xác nhận in biên bản | ✅ bị chặn | HTTP 400 |
| 28 | FR-OUT-09, FR-INV-04 | Xác nhận xuất kho, tồn giảm đúng | ✅ | `shipped`; SKU-BO-01 2350 → 2300 kg (−50) |
| 29 | FR-OUT-08 | Thông báo đã xuất | ✅ | Có bản ghi thông báo cho đơn vừa xuất |
| 30 | FR-MIS-09/15 | Admin chỉnh khu C lên 20°C | ✅ | Có nhãn "Bất thường nhiệt độ" |
| 31 | FR-MIS-15 | Khu C về 10°C | ✅ | Hết nhãn (`temp_anomaly_count` 1 + `qc_temp_anomaly_count` 1 = 2 lần trong 24 giờ, dưới ngưỡng 3) |
| 32 | FR-MIS-15 | Khu đang vượt ngưỡng có nhãn | ✅ | Khu B 4,8°C (dải 0~4°C) có nhãn |
| 33 | NFR-MIS-02 | Dashboard 11 vai trò | ✅ | Tất cả HTTP 200, chậm nhất khoảng 18 ms |
| 34 | FR-MIS-01, NFR-MIS-07 | Heatmap phản ánh giao dịch vừa làm | ✅ | Ô C1-T2-02 có lô vừa cất ở lần đọc kế tiếp |
| 35 | FR-IN-02 | Mã chứng từ theo tháng hiện tại | ✅ | Mọi mã LOT/ASN/SO trên dashboard đều `2612` |
| 36 | FR-MIS-05, NFR-INV-03 | Audit log | ✅ | Truy vết lô vừa cất có 8 bản ghi (tạo ASN → quét → đối chiếu → QC → giữ chỗ → chặn sai vùng → cất → tra cứu); `layhang` xem truy vết → 403 |
| 37 | FR-INV-12 | Báo cáo tồn cũ Excel | ✅ | .xlsx hợp lệ (HTTP 200, khoảng 6,5 KB) |
| 38 | – | Log server | ✅ | Không có traceback, không có HTTP 500 |
| 39 | – | Rà code: mã chứng từ gõ cứng tháng | ✅ | Không có; dùng `warehouse_now().strftime("%y%m")` |
| 40 | FR-IN-09, NFR-IN-06 | Rà code: lọc vùng nhiệt | ✅ | `filter_valid_bins`: `sku.temp_min <= z.temp_min <= z.temp_max <= sku.temp_max`, không có khoảng lệch |
| 41 | – | Rà code: giờ máy chủ ở dữ liệu hiển thị | ✅ | `datetime.now()` chỉ còn ở thời gian phiên đăng nhập (`models.py` dòng 587, 598, không hiển thị); 2 commit mới chỉ đổi giao diện |
| 42 | FR-MIS-14/15 | Bottleneck: ngưỡng, không gõ cứng số liệu | ✅ | `{fill_pct: 80, ops_sec: 180, temp_anomalies: 3}` lấy từ `bottleneck_thresholds` |
| 43 | – | Trang chủ Render | ⚠️ Chưa xác minh | WebFetch không được cấp quyền mở trang trong lượt chạy tự động (lần này cũng vậy) |
| 44 | FR-INV-04 | Lô còn 0,1 kg không bị ẩn sớm (commit `0097e53`) | ✅ | `test_decimal_residual_stock.py` đạt; đọc code: `scan_pick_lot`/điều chỉnh tồn chỉ đặt `inactive` khi `weight_kg == 0.0` (đã `round(...,1)` trước đó) |
| 45 | FR-IN-13 | Xử lý ngoại lệ cất hàng (commit `9e48cfa`) | ✅ | ASN đang cách ly → 400 "Lô hàng không hợp lệ để cất hàng"; phương án lạ → 400; `cathang` → 403; "Chờ" (`quanly`) → `waiting`, ô đang giữ (C1-T2-02) được nhả (`reserved_lot` rỗng); "Chuyển khu" sang khu A sai vùng → `no_space`, `exception_decision` vẫn trống. `_global_lock` là `RLock` nên gọi lồng `suggest_and_reserve_putaway` không bị treo |
| 46 | FR-MIS-01 (cảnh báo quá tải) | Cảnh báo quá tải hiện lại sau khi khu hồi phục (commit `820279c`) | ✅ | Kiểm qua `tests/test_zone_capacity.py` và đọc code `_reset_overload_ack_if_recovered` (gọi trong `_refresh_all_bin_statuses`, `admin_create_bin`; khôi phục khi `confirm_shipped` lỗi) |
| 47 | FR-IN-10 | Kiểm tra trọng số điểm gợi ý (commit `b90ac2f`) | ✅ | Qua API: `quanly` gửi `101/-1/0/0`, `40.5/25/20/15`, `40/25/20/14` → cả 3 HTTP 400; `cathang` → 403; `40/25/20/15` → 200 (không chạy lại qua API lần này; `test_putaway_weights.py` đạt) |
| 48 | FR-MIS-05, NFR-INV-03 | Lọc audit theo mã NV (commit `0334533`) | ✅ | Qua API (`quanly`): lọc lô vừa cất theo `nhanhang` → 3 dòng, theo mã `U03` → đúng 3 dòng đó, mỗi dòng có `user_id`; `test_audit_actor_trace.py` đạt (mã `U040` không khớp `U04`, nhật ký và tồn không đổi) |
| 49 | FR-MIS-07/08 | Cấu hình sức chứa/dải nhiệt hiện số đang lưu (commit `6726774`) | ✅ (qua API + đọc code) | `admin` đổi dải khu B 0~4 → 0~4,5°C → 200, dashboard trả `temp_min 0 / temp_max 4.5` (dữ liệu `adminConfigFields` đọc); dải hai đầu bằng nhau (3~3) → 400; `quanly` → 403. Đọc diff: chỉ ghi lại giá trị đã lưu khi người dùng chưa sửa hoặc đổi ô/khu được chọn, nên không ghi đè bản nháp. Không chạy `test_admin_config_drafts.cjs` (mục 4) |
| 50 | FR-IN-01 | Nhập khối lượng lẻ ở form ASN (commit `62b9b55`) | ✅ | `test_asn_create_decimal_ui.cjs` đạt (desktop + mobile: 0,5 kg tạo đúng 1 phiếu có QR; trống/âm bị chặn, 0 bị từ chối); `_prepare_asn` vẫn chặn ≤ 0 ở server |
| 51 | FR-IN-01, NFR-IN-04 | Kiểm khối lượng/hạn dùng trước khi tạo SKU mới ở form ASN (commit `f5992a1`) | ✅ | `test_asn_custom_sku_validation.cjs` đạt (desktop tiếng Việt, mobile tiếng Hàn): 0 kg và hạn hôm qua bị từ chối trước khi ghi SKU/phiếu, giữ nội dung; 0,5 kg + hạn hôm nay tạo 1 SKU + 1 phiếu. Đọc code: `warehouseDateAfter` (`static/i18n.js`) nạp trước `dashboard.js`; server vẫn chặn hạn quá khứ (API → 400 "Hạn sử dụng không được nhỏ hơn ngày hiện tại (NFR-IN-04).") |
| 52 | FR-MIS-07/08 | `test_admin_config_drafts.cjs` (commit `6726774`) | ✅ | Đạt (trước đây chỉ kiểm qua đọc code) |

**Theo đối chiếu FR/NFR 10/12 – trạng thái các việc A–E:**

| Việc | Mã FR/NFR | Trạng thái | Bằng chứng |
|---|---|---|---|
| A. Sửa/vô hiệu hóa Lô hàng | FR-INV-01, NFR-INV-03 | ✅ Đạt (khác hướng dẫn) | Commit `d239319`: `update_lot_master` (sửa HSD/NCC, kiểm tra định dạng và HSD ≥ ngày nhập) và `set_lot_allocation` (cờ `allocation_disabled` = "Ngừng cấp phát cho đơn mới", không xóa lô); API `/api/lot/update`, `/api/lot/allocation`; nút trên màn Tồn kho. Chạy thử lại 13/12 13:46: sửa HSD +2 ngày → `near_expiry`; HSD sai → 400; `layhang` → 403; ngừng cấp phát (`quanly`) → 200, lô vẫn còn trong dữ liệu; audit có "Sửa thông tin lô", "Đổi trạng thái cấp phát lô" |
| B. Cộng QC không đạt nhiệt vào Bottleneck | FR-MIS-15 | ✅ Đạt (khác hướng dẫn ở trường hợp nhiều khu, xem mục 3) | Commit `8aca2e6`: `perform_qc` ghi `qc_temp_failures`; `compute_bottlenecks` trả `qc_temp_anomaly_count`, so tổng với ngưỡng 3. Chạy thử lại 13/12 13:46: thêm 3 lô SKU-TAO-08 QC 18°C → khu C `qc_temp_anomaly_count` = 4 (gồm 1 lần trước đó), có nhãn "Bất thường nhiệt độ". Màn Bottleneck hiển thị số này |
| C. Thời gian nhận hàng từ lần quét đầu | FR-MIS-14 | ✅ Đạt | `ASNRecord.first_scan_at`, `mark_asn_scanned`, `/api/asn/scan` (gọi khi quét/nhập mã ở desktop và mobile, không tự đối chiếu). Test ASN chờ 5 giờ + thao tác 3 phút → 180 giây |
| D. Tự tạo kiểm kê luân phiên đầu ca | FR-INV-05 | ✅ Đạt | `CYCLE_COUNT_SHIFT_TIMES = (06:00, 14:00, 22:00)`, `next_cycle_count_shift`, `_cycle_count_shift_loop` trong `lifespan`, `generate_shift_cycle_count` ghi audit người thực hiện hệ thống, không chạy trùng ca; `tests/test_cycle_shift.py` đạt |
| E. Mã ô kệ khi cột ≥ 10 | FR-MIS-16 | ✅ Đạt | `admin_create_bin` dùng `{col_num:02d}`. Chạy thử: cột 10 → `C5-T1-10`; mã ô có sẵn không đổi |

**Trạng thái các điểm đã báo ở các lần trước (FEEDBACK commit `47aed0d`, 13/12 08:46 và trước đó):**

| Điểm đã báo | Mã FR/NFR | Trạng thái |
|---|---|---|
| 2.1 Test trọng số gợi ý hỏng khi không đặt biến demo | FR-IN-10 | ✅ Đã sửa ở `b7400500` (báo 12/12 13:46). Lần 13/12 13:46 `env -u FROSTFLOW_DEMO_PASSWORD -u FROSTFLOW_PUBLIC_DEMO_LOGIN python -m pytest -q tests` → 74/74 đạt |
| 3.7 Render chưa kiểm | – | Còn, chưa xác minh |
| 3.8 Lịch kiểm kê khi Render ngủ | FR-INV-05 | Còn (ghi chú) |
| 3.10 Dữ liệu lưu trong bộ nhớ | – | Còn (ghi chú) |
| 3.11 Badge "% đầy" gõ cứng `>= 80` ở giao diện | – | Còn (ghi chú nhỏ; `static/dashboard.js` nay ở dòng 657) |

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

7. **Render chưa được kiểm.** Nhóm tự mở https://cold-storage-app-rnop.onrender.com/ và kiểm tra bản live đúng commit `f5992a1`, biến `FROSTFLOW_DEMO_PASSWORD` đã đặt, `FROSTFLOW_PUBLIC_DEMO_LOGIN` đúng ý muốn.
8. **Lịch kiểm kê đầu ca (FR-INV-05)** chỉ chạy khi tiến trình đang hoạt động; Render Free ngủ thì không bảo đảm đúng giờ (README đã ghi).
9. **Demo cảnh báo nhiệt (FR-MIS-15).** Sau khi khởi động không khu nào có nhãn. Muốn demo: `admin` giả lập nhiệt (ví dụ khu B 4,8°C), hoặc làm 3 lần QC không đạt nhiệt cho một SKU kho mát.
10. **Dữ liệu lưu trong bộ nhớ.** Mỗi lần Render khởi động lại, dữ liệu về dữ liệu mẫu.
11. **Ghi chú nhỏ (FR-IN-01, commit `f5992a1`):** việc kiểm khối lượng/hạn dùng trước khi tạo SKU mới chỉ nằm ở form web; gọi thẳng API vẫn là 2 yêu cầu riêng (`/api/sku/upsert` rồi `/api/asn/create`), nên SKU có thể được tạo dù phiếu bị server từ chối. README của nhóm đã ghi rõ "không phải giao dịch gộp"; chấp nhận cho demo, không cần sửa.
12. **Ghi chú nhỏ:** màu badge "% đầy" trên thẻ khu Heatmap (`static/dashboard.js` dòng 657) và mobile (`static/mobile.js` dòng 231) gõ cứng `>= 80`. Cùng ngưỡng đã chốt nên hiện không sai.

## 4. Ghi chú

- Kiểm tra chạy trên bản sao cục bộ với server `127.0.0.1:8000`; không ghi dữ liệu lên Render.
- Máy kiểm tra không có thư viện `qrcode` và không cài được gói; dùng module `qrcode` giả lập đặt ngoài repo, nên chưa kiểm được mã QR thật quét được hay không.
- Mật khẩu demo là chuỗi ngẫu nhiên tạo riêng cho lần chạy, không ghi lại.
- Lần này chạy được 30 test giao diện `tests/*.cjs` bằng Playwright/Chromium có sẵn (mỗi test một server mới với `FROSTFLOW_PUBLIC_DEMO_LOGIN=1`); trang tải phông Google bị chặn mạng nhưng không làm hỏng test. Giao diện chỉ kiểm qua các test này, không kiểm bằng tay.
- Vòng lặp kiểm kê đầu ca không chờ được tới giờ ca thật; chỉ kiểm qua test đơn vị và đọc code.
- Render: chỉ được xem trang chủ; lần này WebFetch vẫn không được cấp quyền trong lượt chạy tự động.
- Không kiểm riêng qua API trường hợp lấy hàng để lô còn đúng 0,1 kg, và trường hợp cảnh báo quá tải hiện lại (commit `820279c`); chỉ dựa vào test đơn vị và đọc code.
- Chưa kiểm: máy quét và máy in thật, hiển thị trên điện thoại thật.
