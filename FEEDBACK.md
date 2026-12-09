# FEEDBACK – Kiểm tra tự động FrostFlow WMS

> **Copilot: chỉ làm các việc trong mục 2. Không tự sửa mục 3. Nếu mục 2 ghi 'Không có việc cần sửa' thì không thay đổi code.**

- Thời gian kiểm tra: 09/12/2026 13:54 (giờ Việt Nam, UTC+7)
- Commit được kiểm tra: `bb00728e0dfc665851790b7987d3dbdfd4a039d0` (09/12/2026 12:41 +07:00), "Use warehouse dates in the UI and start zone B in range", repo `anhhao73/FrostFlow_WMS_SuperInfor`, nhánh `main`
- Thay đổi so với lần kiểm trước (`db2aa79`): `models.py` (nhiệt độ ban đầu khu B 4,8 → 2,0°C), `static/i18n.js` (đồng hồ và ngày theo `Asia/Ho_Chi_Minh`, thêm `warehouseDateAfter`), `static/dashboard.js` (ngày hết hạn mặc định của form ASN dùng `warehouseDateAfter(90)`)
- Bản Render: https://cold-storage-app-rnop.onrender.com/

## 1. Kết quả

| # | Hạng mục | Kết quả | Số liệu / ghi chú |
|---|---|---|---|
| 1 | `python -m pytest -q tests` | ❌ | 35 test đạt, 20 subtest đạt, **1 hỏng**: `tests/test_operational_metrics.py::OperationalMetricsTest::test_temperature_recovers_and_old_reading_leaves_window`. Lỗi đầu tiên: `AssertionError: 'Bất thường nhiệt độ' not found in []` (dòng 114). Xem mục 2.1. Dùng module `qrcode` giả lập (xem mục 4) |
| 2 | Đăng nhập 11 tài khoản demo (`/api/login`) | ✅ | 11/11 |
| 3 | Tạo ASN bằng tài khoản nhận hàng | ✅ | HTTP 200, `ASN-2612-…`, `LOT-2612-…` |
| 4 | Đối chiếu thực nhận | ✅ | `matched_wait_qc` |
| 5 | QC đạt (10°C, SKU-TAO-08, dải 8~12°C) | ✅ | `qc_passed` |
| 6 | Gợi ý vị trí | ✅ | Phản hồi khoảng 2 ms; ô đầu C1-T2-02, điểm 88,3 (cân bằng tải 95,8 / gần cửa 60 / tầng-khối lượng 100 / cùng nhóm 100) |
| 7 | Quét sai ô (C1-T1-01, cùng khu C) | ✅ bị chặn | HTTP 400 "Sai vị trí gợi ý!" |
| 8 | Quét ô sai vùng nhiệt (A1-T1-01) | ✅ bị chặn | HTTP 400 "CHẶN THAO TÁC (FR-IN-12): Sai vùng nhiệt độ!" |
| 9 | Quét đúng ô | ✅ | HTTP 200 |
| 10 | Tra cứu tồn thấy lô mới | ✅ | 1 dòng, khoảng 1 ms |
| 11 | Hạn dùng ở quá khứ | ✅ bị từ chối | HTTP 400 (NFR-IN-04) |
| 12 | Vai trò QC tạo ASN | ✅ | HTTP 403 |
| 13 | Quản lý (không phải admin) giả lập nhiệt độ | ✅ | HTTP 403 |
| 14 | 10 yêu cầu gợi ý vị trí song song | ✅ | Tất cả HTTP 200; 4 ô được giữ, cả 4 khác nhau; 6 yêu cầu nhận None (khu C hết ô hợp lệ, hợp lệ); chậm nhất khoảng 10 ms |
| 15 | Tạo đơn xuất | ✅ | `SO-2612-…` |
| 16 | Lô gán theo FEFO | ✅ | Gán LOT-2612-04 (HSD 11/12/2026), đúng lô hạn dùng gần nhất của SKU-BO-01 |
| 17 | Quét sai lô khi lấy hàng | ✅ bị chặn | HTTP 400 "SAI LÔ FEFO" |
| 18 | Quét đúng lô | ✅ | HTTP 200, đơn sang `picked` |
| 19 | Admin chỉnh khu C lên 20°C | ✅ | Có nhãn "Bất thường nhiệt độ" |
| 20 | Admin chỉnh khu C về 10°C | ✅ | Hết nhãn (1 lần lệch trong 24 giờ, dưới ngưỡng 3) |
| 21 | Khu đang vượt ngưỡng có nhãn | ✅ | Lúc khởi động không còn khu nào vượt ngưỡng (khu B = 2,0°C). Admin đặt khu B = 4,8°C (dải 0~4°C) thì có nhãn |
| 22 | Dashboard cho 11 vai trò | ✅ | Tất cả HTTP 200, chậm nhất khoảng 7 ms |
| 23 | Heatmap | ✅ | 3 khu, 28 ô, ô nào cũng có `fill_pct` |
| 24 | Bottleneck | ✅ | Số liệu tính từ mẫu thao tác 24 giờ, không gõ cứng |
| 25 | Mã chứng từ theo tháng hiện tại | ✅ | Lô/ASN/đơn mới đều dùng `2612`; mọi mã LOT/ASN/SO trên dashboard đều là `2612` |
| 26 | Log server | ✅ | Không có traceback, không có HTTP 500 |
| 27 | Rà code: mã chứng từ gõ cứng tháng | ✅ | Không có; mã lấy theo `warehouse_now().strftime("%y%m")` |
| 28 | Rà code: lọc vị trí theo vùng nhiệt | ✅ | Không đổi so với lần trước; không có khoảng lệch |
| 29 | Rà code: số liệu Bottleneck gõ cứng | ✅ | Không có; chỉ ngưỡng nằm trong `bottleneck_thresholds` |
| 30 | Rà code: giờ máy chủ ở dữ liệu hiển thị | ✅ | Server dùng `warehouse_now()` (UTC+7); `datetime.now()` ở `models.py` dòng 591, 602 chỉ dùng cho phiên đăng nhập. Trình duyệt: đồng hồ và ngày mặc định form ASN đã theo `Asia/Ho_Chi_Minh` |
| 31 | Trang chủ Render | ⚠️ Chưa xác minh | WebFetch không được cấp quyền kịp |

**Trạng thái các lỗi/điểm đã báo ở lần trước (FEEDBACK commit `db2aa79`):**

| Điểm đã báo | Trạng thái |
|---|---|
| Mục 2 lần trước: "Không có việc cần sửa" | – |
| 3.1 Khu B lệch nhiệt ngay khi khởi động (4,8°C) | ✅ Nhóm đã đổi về 2,0°C. Nhưng test cũ chưa cập nhật theo, xem mục 2.1 |
| 3.2 Đồng hồ dashboard theo giờ trình duyệt | ✅ Đã sửa (`timeZone: 'Asia/Ho_Chi_Minh'`) |
| 3.3 Ngày hết hạn mặc định form ASN tính theo UTC | ✅ Đã sửa (`warehouseDateAfter(90)`) |
| 3.4 Định nghĩa thời gian nhận hàng tại dock | Còn, chờ nhóm quyết định |
| 3.5 Ngưỡng Bottleneck | Còn, chờ nhóm xác nhận |
| 3.6 Render chưa kiểm | Còn, chưa xác minh |
| 3.7 Dữ liệu lưu trong bộ nhớ | Còn (ghi chú) |

## 2. Việc cần sửa (Copilot làm theo)

### 2.1. Test `test_temperature_recovers_and_old_reading_leaves_window` hỏng vì khu B không còn lệch nhiệt lúc khởi động

- **Hiện tượng:** chạy `python -m pytest -q tests` → 1 test hỏng:
  `tests/test_operational_metrics.py::OperationalMetricsTest::test_temperature_recovers_and_old_reading_leaves_window`,
  lỗi `AssertionError: 'Bất thường nhiệt độ' not found in []` ở dòng 114.
- **Nguyên nhân:** commit `bb00728` đổi `current_temp` ban đầu của khu B từ 4,8 thành 2,0°C (`models.py` dòng 454). Test vẫn giả định khu B đang vượt ngưỡng ngay khi khởi động. Code ứng dụng đúng; chỉ test cần cập nhật.
- **File:** `tests/test_operational_metrics.py`, hàm `test_temperature_recovers_and_old_reading_leaves_window`, dòng 114.
- **Sửa (chỉ sửa test, không sửa `models.py`):** đặt khu B vượt ngưỡng trước khi kiểm tra nhãn.

  Trước:
  ```python
          self.assertNotIn("Bất thường nhiệt độ", self.zone("C")["bottleneck_types"])
          self.assertIn("Bất thường nhiệt độ", self.zone("B")["bottleneck_types"])
          for temperature in (20,10,20,10):
  ```
  Sau:
  ```python
          self.assertNotIn("Bất thường nhiệt độ", self.zone("C")["bottleneck_types"])
          store.simulate_zone_temp(admin, "B", 4.8)
          self.assertIn("Bất thường nhiệt độ", self.zone("B")["bottleneck_types"])
          for temperature in (20,10,20,10):
  ```
- **Kiểm tra lại:** `python -m pytest -q tests` phải đạt toàn bộ (36 test, 20 subtest, 0 hỏng). Đã thử sửa đúng như trên trên một bản sao: 36/36 đạt.

## 3. Cần nhóm quyết định / tự kiểm tra (Copilot KHÔNG tự sửa)

1. **Demo cảnh báo nhiệt.** Vì khu B giờ bắt đầu trong dải, sau khi khởi động sẽ không có khu nào có nhãn "Bất thường nhiệt độ". Muốn demo cảnh báo, admin dùng chức năng giả lập nhiệt độ (ví dụ đặt khu B 4,8°C).
2. **Định nghĩa "thời gian nhận hàng tại dock".** Đang tính từ lúc tạo ASN đến lúc đối chiếu thực nhận (`match_asn_receiving`). Nếu ASN được tạo trước khi xe đến, số liệu không phản ánh thời gian nhận tại cửa. Nhóm cần xác nhận.
3. **Ngưỡng Bottleneck.** Hiện tại: lấp đầy ≥ 80%, thời gian thao tác > 180 giây, lệch nhiệt ≥ 3 lần trong 24 giờ. Nhóm xác nhận khớp tài liệu FR-MIS-14/15.
4. **Render chưa được kiểm.** Nhóm tự mở https://cold-storage-app-rnop.onrender.com/ và kiểm tra:
   - Bản live có đúng commit `bb00728` không.
   - Biến môi trường `FROSTFLOW_DEMO_PASSWORD` đã đặt chưa.
   - `FROSTFLOW_PUBLIC_DEMO_LOGIN` đã đặt theo ý muốn chưa (đăng nhập một chạm chỉ bật khi biến này bằng `1` và đã có mật khẩu demo).
5. **Dữ liệu lưu trong bộ nhớ.** Mỗi lần Render khởi động lại, dữ liệu trở về dữ liệu mẫu.

## 4. Ghi chú

- Kiểm tra chạy trên một bản sao cục bộ (`git clone`) với server `127.0.0.1:8000`. Không ghi dữ liệu nào lên Render.
- Máy kiểm tra không có thư viện `qrcode` và không cài được gói. Dùng module `qrcode` giả lập đặt ngoài repo (không tạo mã QR thật), nên chưa kiểm tra được mã QR quét được hay không.
- Mật khẩu demo là chuỗi ngẫu nhiên tạo riêng cho lần chạy này, không ghi lại.
- Render: chỉ định xem trang chủ, lần này không truy cập được.
- Phần JavaScript mới (`warehouseDateAfter`) chỉ được rà bằng đọc code, chưa chạy trong trình duyệt.
- Chưa kiểm: giao diện trình duyệt, xuất PDF/Excel qua API, máy quét và máy in thật.
