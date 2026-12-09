# FEEDBACK – Kiểm tra tự động FrostFlow WMS

> **Copilot: chỉ làm các việc trong mục 2. Không tự sửa mục 3. Nếu mục 2 ghi 'Không có việc cần sửa' thì không thay đổi code.**

- Thời gian kiểm tra: 09/12/2026 10:59 (giờ Việt Nam, UTC+7)
- Commit được kiểm tra: `db2aa7977e51261fbc99af7f2cf4fe1c292000d7` (09/12/2026 10:02 +07:00), "Keep inventory search results in sync with the current query", repo `anhhao73/FrostFlow_WMS_SuperInfor`, nhánh `main`
- Bản Render: https://cold-storage-app-rnop.onrender.com/

## 1. Kết quả

| # | Hạng mục | Kết quả | Số liệu / ghi chú |
|---|---|---|---|
| 1 | `python -m pytest -q tests` | ✅ | 36 test đạt, 20 subtest đạt, 0 hỏng (1,5 giây). Dùng module `qrcode` giả lập (xem mục 4) |
| 2 | Đăng nhập 11 tài khoản demo (`/api/login`) | ✅ | 11/11 |
| 3 | Tạo ASN bằng tài khoản nhận hàng | ✅ | HTTP 200, `ASN-2612-…`, `LOT-2612-…` |
| 4 | Đối chiếu thực nhận | ✅ | `matched_wait_qc` |
| 5 | QC đạt (10°C, SKU-TAO-08, dải 8~12°C) | ✅ | `qc_passed` |
| 6 | Gợi ý vị trí | ✅ | Phản hồi khoảng 1 ms; ô đầu C1-T2-02, điểm 88,3 (cân bằng tải 95,8 / gần cửa 60 / tầng-khối lượng 100 / cùng nhóm 100) |
| 7 | Quét sai ô (cùng khu C, không phải ô đã giữ) | ✅ bị chặn | HTTP 400 "Sai vị trí gợi ý!" |
| 8 | Quét ô sai vùng nhiệt (A1-T1-01) | ✅ bị chặn | HTTP 400 "CHẶN THAO TÁC (FR-IN-12): Sai vùng nhiệt độ!" |
| 9 | Quét đúng ô | ✅ | HTTP 200 |
| 10 | Tra cứu tồn thấy lô mới | ✅ | 1 dòng, khoảng 1 ms |
| 11 | Hạn dùng ở quá khứ | ✅ bị từ chối | HTTP 400 (NFR-IN-04) |
| 12 | Vai trò QC tạo ASN | ✅ | HTTP 403 |
| 13 | Quản lý (không phải admin) giả lập nhiệt độ | ✅ | HTTP 403 |
| 14 | 10 yêu cầu gợi ý vị trí song song | ✅ | 10 ASN; 4 ô được giữ, cả 4 khác nhau; 6 yêu cầu nhận None (khu C hết ô hợp lệ, được tính là hợp lệ); không có lỗi HTTP; chậm nhất 4 ms |
| 15 | Tạo đơn xuất | ✅ | `SO-2612-…` |
| 16 | Lô gán theo FEFO | ✅ | Gán LOT-2612-04 (HSD 11/12/2026), đúng lô có hạn dùng gần nhất của SKU-BO-01 |
| 17 | Quét sai lô khi lấy hàng | ✅ bị chặn | HTTP 400 "SAI LÔ FEFO" |
| 18 | Quét đúng lô | ✅ | HTTP 200, đơn sang `picked` |
| 19 | Admin chỉnh khu C lên 20°C | ✅ | Có nhãn "Bất thường nhiệt độ" |
| 20 | Admin chỉnh khu C về 10°C | ✅ | Hết nhãn (1 lần lệch trong 24 giờ, dưới ngưỡng 3) |
| 21 | Khu đang vượt ngưỡng có nhãn | ✅ | Khu B (4,8°C, dải 0~4°C) có nhãn |
| 22 | Dashboard cho 11 vai trò | ✅ | Tất cả HTTP 200, chậm nhất 4 ms |
| 23 | Heatmap | ✅ | 3 khu, 28 ô, ô nào cũng có `fill_pct` |
| 24 | Bottleneck | ✅ | Số liệu tính từ mẫu thao tác 24 giờ, không gõ cứng |
| 25 | Mã chứng từ theo tháng hiện tại | ✅ | Lô/ASN/đơn mới đều dùng `2612`; 14/14 ASN trên dashboard đúng tháng |
| 26 | Log server | ✅ | Không có traceback, không có HTTP 500 |
| 27 | Rà code: mã chứng từ gõ cứng tháng | ✅ | Không có; mã lấy theo `warehouse_now().strftime("%y%m")` |
| 28 | Rà code: lọc vị trí theo vùng nhiệt | ✅ | `filter_valid_bins` và `confirm_putaway_scan` đều dùng điều kiện `sku.temp_min <= z.temp_min <= z.temp_max <= sku.temp_max`, không có khoảng lệch |
| 29 | Rà code: số liệu Bottleneck gõ cứng | ✅ | Không có; chỉ ngưỡng nằm trong `bottleneck_thresholds` |
| 30 | Rà code: giờ máy chủ ở dữ liệu hiển thị | ✅ | Dữ liệu nghiệp vụ dùng `warehouse_now()` (UTC+7). `datetime.now()` chỉ dùng tính hết phiên, không hiển thị. Có 2 chỗ ở trình duyệt, xem mục 3 |
| 31 | Trang chủ Render | ⚠️ Chưa xác minh | WebFetch không được cấp quyền kịp, mạng từ máy kiểm tra bị chặn (xem mục 3) |

**Trạng thái các lỗi đã báo ở các lần trước:** Không có. Repo báo cáo chưa có FEEDBACK.md trước lần này.

## 2. Việc cần sửa (Copilot làm theo)

Không có việc cần sửa. Không thay đổi code.

## 3. Cần nhóm quyết định / tự kiểm tra (Copilot KHÔNG tự sửa)

1. **Khu B bị lệch nhiệt ngay khi khởi động.** Dữ liệu mẫu đặt `current_temp = 4.8` cho khu B, trong khi dải là 0~4°C (`models.py` dòng 454). Vì vậy sau mỗi lần khởi động hoặc deploy lại, khu B luôn có cảnh báo nhiệt và nhãn "Bất thường nhiệt độ" cho đến lần mô phỏng tự động đầu tiên (khoảng 5 phút). Nhóm cần chọn: giữ để demo cảnh báo, hay đổi về giá trị trong dải.
2. **Đồng hồ trên dashboard dùng giờ của trình duyệt, không phải giờ kho.** Trong `static/i18n.js` dòng 460–465, `Intl.DateTimeFormat` không có `timeZone: 'Asia/Ho_Chi_Minh'`. Người xem ở múi giờ khác UTC+7 sẽ thấy giờ khác giờ kho. Nhóm quyết định có cố định theo giờ kho hay không.
3. **Ngày hết hạn mặc định trên form ASN tính theo giờ UTC.** `static/dashboard.js` dòng 1909 dùng `toISOString()`. Từ 00:00 đến 07:00 giờ VN, giá trị mặc định là hôm nay + 89 ngày thay vì + 90 ngày. Ảnh hưởng nhỏ, nhóm cân nhắc.
4. **Định nghĩa "thời gian nhận hàng tại dock".** Thời gian này đang tính từ lúc tạo ASN đến lúc đối chiếu thực nhận (`match_asn_receiving`). Nếu ASN được tạo trước khi xe đến, số liệu không phản ánh thời gian nhận tại cửa. Nhóm cần xác nhận định nghĩa nghiệp vụ.
5. **Ngưỡng Bottleneck.** Hiện tại: lấp đầy ≥ 80%, thời gian thao tác > 180 giây, lệch nhiệt ≥ 3 lần trong 24 giờ. Nhóm xác nhận các ngưỡng này khớp tài liệu FR-MIS-14/15.
6. **Render chưa được kiểm.** Nhóm tự mở https://cold-storage-app-rnop.onrender.com/ và kiểm tra:
   - Bản live có đúng commit `db2aa79` không.
   - Biến môi trường `FROSTFLOW_DEMO_PASSWORD` đã đặt chưa.
   - `FROSTFLOW_PUBLIC_DEMO_LOGIN` đã đặt theo ý muốn chưa. Đăng nhập một chạm chỉ bật khi biến này bằng `1` và đã có mật khẩu demo.
7. **Dữ liệu lưu trong bộ nhớ.** Mỗi lần Render khởi động lại, dữ liệu trở về dữ liệu mẫu. Nhóm cần biết điều này khi demo.

## 4. Ghi chú

- Kiểm tra chạy trên một bản sao cục bộ (`git clone --depth 1`) với server `127.0.0.1:8000`. Không ghi dữ liệu nào lên Render.
- Máy kiểm tra không có thư viện `qrcode` và không cài được gói. Lần này dùng một module `qrcode` giả lập đặt ngoài repo (không tạo mã QR thật). Vì vậy chưa kiểm tra được mã QR có quét được hay không.
- Mật khẩu demo là một chuỗi ngẫu nhiên tạo riêng cho lần chạy này, không ghi lại ở đâu.
- Render: chỉ định xem trang chủ, nhưng lần này không truy cập được (xem mục 3.6).
- Chưa kiểm: giao diện trình duyệt, xuất PDF/Excel qua API, máy quét và máy in thật.
