# FEEDBACK – Kiểm tra tự động FrostFlow WMS

> **Copilot: chỉ làm các việc trong mục 2. Không tự sửa mục 3. Nếu mục 2 ghi 'Không có việc cần sửa' thì không thay đổi code.**

- Thời gian kiểm tra: 09/12/2026 19:01 (giờ Việt Nam, UTC+7)
- Commit được kiểm tra: `361e7d4564b1646cdb710d0de4f080fe5d7adfe4` (09/12/2026 15:09 +07:00), "Document warehouse clock and decouple alert tests from seed temperatures", repo `anhhao73/FrostFlow_WMS_SuperInfor`, nhánh `main`
- Thay đổi so với lần kiểm trước (`bb00728`): `tests/test_operational_metrics.py` (đặt khu B 4,8°C trước khi kiểm tra nhãn, đúng như mục 2.1 lần trước), `tests/test_heatmap_localization.cjs`, `README.md`, `README_FEEDBACK.md`. Không đổi code ứng dụng.
- Bản Render: https://cold-storage-app-rnop.onrender.com/

## 1. Kết quả

| # | Mã FR/NFR | Hạng mục | Kết quả | Số liệu / ghi chú |
|---|---|---|---|---|
| 1 | – | `python -m pytest -q tests` | ✅ | 36 test đạt, 20 subtest đạt, 0 hỏng (dùng module `qrcode` giả lập, xem mục 4) |
| 2 | FR-MIS-17 | Đăng nhập 11 tài khoản demo (`/api/login`) | ✅ | 11/11 |
| 3 | FR-IN-01/02 | Tạo ASN (`nhanhang`), sinh mã lô + QR | ✅ | HTTP 200, `ASN-2612-…`, `LOT-2612-…`, có `qr_svg` |
| 4 | FR-IN-03/04 | Quét mã lô + đối chiếu thực nhận | ✅ | `matched_wait_qc`, khoảng 1 ms |
| 5 | FR-IN-05/06 | QC 10°C (SKU-TAO-08, dải 8~12°C) | ✅ | `qc_passed` |
| 6 | FR-IN-06 | QC 18°C (ngoài dải) | ✅ | `quarantined` |
| 7 | FR-IN-09/10/11, NFR-IN-01 | Gợi ý vị trí + giữ chỗ | ✅ | Khoảng 2 ms; ô C1-T2-02, điểm 85,2 (cân bằng tải 88 / gần cửa 60 / tầng-khối lượng 100 / cùng nhóm 100) |
| 8 | NFR-IN-06 | Mọi gợi ý đúng vùng nhiệt | ✅ | 4 ô gợi ý đều thuộc khu C |
| 9 | FR-IN-12 | Quét sai ô (C1-T1-01, cùng khu C) | ✅ bị chặn | HTTP 400 "Sai vị trí gợi ý!" |
| 10 | FR-IN-12 | Quét ô sai vùng nhiệt (A1-T1-01) | ✅ bị chặn | HTTP 400 "CHẶN THAO TÁC (FR-IN-12): Sai vùng nhiệt độ!" |
| 11 | FR-IN-12, NFR-IN-02 | Quét đúng ô | ✅ | HTTP 200, khoảng 1 ms |
| 12 | FR-INV-04/13, NFR-INV-01 | Tra cứu thấy lô mới, tồn tăng đúng | ✅ | 1 dòng, khoảng 1 ms; tồn SKU-TAO-08 1100 → 1400 kg (+300) |
| 13 | NFR-IN-04 | Hạn dùng hôm qua | ✅ bị từ chối | HTTP 400 "Hạn sử dụng không được nhỏ hơn ngày hiện tại" |
| 14 | Phân quyền | QC tạo ASN | ✅ | HTTP 403 |
| 15 | FR-MIS-09 | Quản lý (không phải admin) giả lập nhiệt độ | ✅ | HTTP 403 |
| 16 | NFR-OUT-03 | `layhang`, `nhanhang`, `donggoi`, `ketoan` tạo phiếu xuất | ✅ | Cả 4 HTTP 403 |
| 17 | NFR-IN-03, FR-IN-11 | 10 yêu cầu gợi ý vị trí song song | ✅ | 4 ô được giữ, cả 4 khác nhau; 6 yêu cầu nhận None (khu C hết ô hợp lệ, hợp lệ); chậm nhất khoảng 6 ms |
| 18 | NFR-MIS-05 | 50 yêu cầu quét/tra cứu đồng thời | ✅ | Không có HTTP 5xx (mã 200/400 đúng nghiệp vụ); chậm nhất khoảng 18 ms |
| 19 | FR-OUT-01/04 | Tạo phiếu xuất (`xuatkho`) + picking list | ✅ | `SO-2612-…`, 1 dòng picking |
| 20 | FR-OUT-02 | Lô gán theo FEFO | ✅ | LOT-2612-04 (HSD 11/12/2026), đúng lô hạn dùng gần nhất của SKU-BO-01 |
| 21 | FR-INV-07 | Quét sai lô khi lấy hàng | ✅ bị chặn | HTTP 400 "SAI LÔ FEFO" |
| 22 | FR-OUT-05, NFR-OUT-01 | Quét đúng lô | ✅ | Đơn sang `picked`, khoảng 1 ms |
| 23 | FR-OUT-06 | Đóng gói (`donggoi`) | ✅ | Có mã vận đơn `AWB-…` |
| 24 | FR-OUT-07 | Ký biên bản bàn giao + tải PDF biên bản | ✅ | `handed_over`; PDF hợp lệ (khoảng 80 KB) |
| 25 | NFR-OUT-03 | `layhang` xác nhận xuất kho | ✅ | HTTP 403 |
| 26 | FR-OUT-09 | Xác nhận xuất khi chưa xác nhận đã in biên bản | ✅ bị chặn | HTTP 400 |
| 27 | FR-OUT-09, FR-INV-04 | Xác nhận xuất kho, tồn giảm đúng | ✅ | `shipped`; tồn SKU-BO-01 2350 → 2300 kg (−50) |
| 28 | FR-OUT-08 | Thông báo đã xuất cho khách | ✅ | Có bản ghi Email/SMS cho đơn vừa xuất |
| 29 | FR-MIS-09/15 | Admin chỉnh khu C lên 20°C | ✅ | Có nhãn "Bất thường nhiệt độ" |
| 30 | FR-MIS-15 | Admin chỉnh khu C về 10°C | ✅ | Hết nhãn (1 lần lệch trong 24 giờ, dưới ngưỡng 3) |
| 31 | FR-MIS-15 | Khu đang vượt ngưỡng có nhãn | ✅ | Khu B đặt 4,8°C (dải 0~4°C) thì có nhãn |
| 32 | NFR-MIS-02 | Dashboard 11 vai trò | ✅ | Tất cả HTTP 200, chậm nhất khoảng 8 ms |
| 33 | FR-MIS-01, NFR-MIS-07 | Heatmap phản ánh giao dịch vừa làm | ✅ | 3 khu, 28 ô; ô C1-T2-02 chứa lô vừa cất ngay ở lần đọc kế tiếp (12% lấp đầy) |
| 34 | FR-MIS-14/15 | Bottleneck | ✅ | Trả dữ liệu cho 3 khu, tính từ mẫu 24 giờ |
| 35 | FR-IN-02 | Mã chứng từ theo tháng hiện tại | ✅ | 51 mã LOT/ASN/SO trên dashboard đều là `2612` |
| 36 | FR-MIS-05, NFR-INV-03 | Audit log ghi các thao tác vừa làm | ✅ | 16 bản ghi cho lô/đơn vừa tạo (ASN, đối chiếu, QC, giữ chỗ, chặn sai vùng, biến động tồn, xuất kho…) |
| 37 | FR-MIS-05 | `layhang` xem truy vết toàn kho | ✅ | HTTP 403 |
| 38 | FR-INV-12 | Báo cáo tồn cũ Excel (`/api/export?kind=aging&days=30`) | ✅ | File .xlsx mở được, sheet "Tuổi tồn kho", 7 dòng |
| 39 | – | Log server | ✅ | Không có traceback, không có HTTP 500 |
| 40 | – | Rà code: mã chứng từ gõ cứng tháng | ✅ | Không có; mã lấy theo `warehouse_now().strftime("%y%m")` |
| 41 | FR-IN-09, NFR-IN-06 | Rà code: lọc vị trí theo vùng nhiệt | ✅ | `filter_valid_bins` yêu cầu `sku.temp_min <= zone.temp_min <= zone.temp_max <= sku.temp_max`, không có khoảng lệch |
| 42 | FR-MIS-14 | Rà code: số liệu Bottleneck gõ cứng | ✅ | Không có; chỉ ngưỡng nằm trong `bottleneck_thresholds` |
| 43 | – | Rà code: giờ máy chủ ở dữ liệu hiển thị | ✅ | Server dùng `warehouse_now()` (UTC+7); `datetime.now()` ở `models.py` dòng 591, 602 chỉ dùng cho phiên đăng nhập. Trình duyệt dùng `Asia/Ho_Chi_Minh` |
| 44 | – | Trang chủ Render | ⚠️ Chưa xác minh | WebFetch không được cấp quyền kịp |

**Trạng thái các lỗi/điểm đã báo ở lần trước (FEEDBACK commit `2cb8ff0`, kiểm `bb00728`):**

| Điểm đã báo | Trạng thái |
|---|---|
| 2.1 Test `test_temperature_recovers_and_old_reading_leaves_window` hỏng | ✅ Đã sửa ở commit `361e7d4` (15:09), đúng hướng dẫn và thêm một assert khu B không có nhãn trước khi chỉnh. Test đạt 36/36 |
| 3.1 Demo cảnh báo nhiệt cần admin giả lập | Còn (ghi chú cho nhóm) |
| 3.2 Định nghĩa thời gian nhận hàng tại dock | Còn, chờ nhóm quyết định |
| 3.3 Ngưỡng Bottleneck | Còn, chờ nhóm xác nhận |
| 3.4 Render chưa kiểm | Còn, chưa xác minh |
| 3.5 Dữ liệu lưu trong bộ nhớ | Còn (ghi chú) |

## 2. Việc cần sửa (Copilot làm theo)

Không có việc cần sửa. Không thay đổi code.

## 3. Cần nhóm quyết định / tự kiểm tra (Copilot KHÔNG tự sửa)

1. **Demo cảnh báo nhiệt (FR-MIS-15).** Sau khi khởi động không khu nào có nhãn "Bất thường nhiệt độ". Muốn demo, đăng nhập `admin` và dùng chức năng giả lập nhiệt độ (ví dụ đặt khu B 4,8°C).
2. **Định nghĩa "thời gian nhận hàng tại dock" (FR-MIS-14).** Đang tính từ lúc tạo ASN đến lúc đối chiếu thực nhận (`match_asn_receiving`). Nếu ASN được tạo trước khi xe đến, số liệu không phản ánh thời gian nhận tại cửa. Nhóm cần xác nhận.
3. **Ngưỡng Bottleneck (FR-MIS-14/15).** Hiện tại: lấp đầy ≥ 80%, thời gian thao tác > 180 giây, lệch nhiệt ≥ 3 lần trong 24 giờ. Nhóm xác nhận khớp tài liệu.
4. **Quyền tạo phiếu xuất của admin (NFR-OUT-03).** `create_outbound_order` cho phép `admin`, `manager`, `outbound`; còn xác nhận xuất kho (`confirm_shipped`) chỉ cho `outbound`, `manager`. Nếu tài liệu yêu cầu chỉ NV xuất kho/Quản lý được tạo phiếu xuất thì nhóm quyết định có bỏ `admin` không.
5. **Render chưa được kiểm.** Nhóm tự mở https://cold-storage-app-rnop.onrender.com/ và kiểm tra:
   - Bản live có đúng commit `361e7d4` không.
   - Biến môi trường `FROSTFLOW_DEMO_PASSWORD` đã đặt chưa.
   - `FROSTFLOW_PUBLIC_DEMO_LOGIN` đã đặt theo ý muốn chưa.
6. **Dữ liệu lưu trong bộ nhớ.** Mỗi lần Render khởi động lại, dữ liệu trở về dữ liệu mẫu.

## 4. Ghi chú

- Kiểm tra chạy trên bản sao cục bộ (`git clone`) với server `127.0.0.1:8000`. Không ghi dữ liệu nào lên Render.
- Máy kiểm tra không có thư viện `qrcode` và không cài được gói. Dùng module `qrcode` giả lập đặt ngoài repo (không tạo mã QR thật), nên chưa kiểm tra được mã QR quét được hay không.
- Mật khẩu demo là chuỗi ngẫu nhiên tạo riêng cho lần chạy này, không ghi lại.
- Các test giao diện `tests/*.cjs` (Playwright) đã thử chạy với server riêng: 3/16 đạt, 13 hết thời gian chờ hoặc sai. Môi trường kiểm tra chặn Google Fonts và mạng ngoài, nên kết quả này **không dùng để kết luận**. Nhóm nên tự chạy trên máy có mạng (`FROSTFLOW_TEST_PORT=8381 node tests/<tên>.cjs`).
- Render: chỉ định xem trang chủ, lần này không truy cập được.
- Chưa kiểm: máy quét và máy in thật, hiển thị trên điện thoại thật.
