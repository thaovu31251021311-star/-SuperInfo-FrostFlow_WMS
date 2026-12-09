# Hướng dẫn: Kiểm tra tự động FrostFlow WMS

Repo này nhận kết quả từ một tác vụ kiểm tra tự động (Claude, chạy theo lịch trên cloud). Tác vụ **chỉ đọc** code web ở repo [`anhhao73/FrostFlow_WMS_SuperInfor`](https://github.com/anhhao73/FrostFlow_WMS_SuperInfor), tự chạy thử, rồi ghi kết quả vào đây. Nó không bao giờ sửa code web.

- Web live (Render): https://cold-storage-app-rnop.onrender.com/
- Kết quả kiểm tra mới nhất: [`FEEDBACK.md`](FEEDBACK.md)
- Báo cáo từng ngày: thư mục [`bao-cao-ngay/`](bao-cao-ngay/)
- Thời hạn: tác vụ tự dừng sau ngày **15/12/2026**.

---

## 1. Lịch chạy (giờ Việt Nam)

| Giờ | Kiểu chạy | Làm gì |
|---|---|---|
| 03:46 | Kiểm tra đầy đủ | Chạy test, bật server, đi hết luồng nghiệp vụ, rà code. Cập nhật `FEEDBACK.md` nếu kết quả khác lần trước |
| 08:46 | Kiểm tra nhanh | So commit web mới nhất với commit đã kiểm. Không có gì mới thì dừng; có commit mới thì kiểm tra đầy đủ |
| 13:46 | Kiểm tra nhanh | Như trên |
| 18:46 | Kiểm tra đầy đủ | Như lượt 03:46 |
| 22:46 | Kiểm tra nhanh + **báo cáo ngày** | Kiểm tra nhanh như trên (có commit mới thì kiểm tra đầy đủ và cập nhật `FEEDBACK.md`). Sau đó **luôn** tạo báo cáo cả ngày trong `bao-cao-ngay/<YYYY-MM-DD>.md` |

Lượt kiểm tra đầy đủ vẫn chạy kể cả khi code không đổi, vì có lỗi chỉ xuất hiện theo ngày giờ (sang tháng mới, lô đến hạn dùng…).

**Thông báo về điện thoại:** chỉ gửi khi có lỗi mới, kết quả khác lần trước, hoặc lần chạy bị lỗi. Báo cáo ngày lúc 23h thì luôn gửi.

---

## 2. Tác vụ kiểm tra những gì

Tập trung vào **FR/NFR mức ưu tiên 1** trong file `List FR_NFR.xlsx`. Mỗi hạng mục trong báo cáo đều ghi kèm mã FR/NFR.

| Phân hệ | Kiểm tra chính |
|---|---|
| Nhập hàng | Tạo ASN, sinh mã lô + QR (FR-IN-01/02), đối chiếu thực nhận (FR-IN-04), QC nhiệt độ Đạt/Không đạt (FR-IN-05/06), gợi ý vị trí đúng vùng nhiệt, xếp hạng, giữ chỗ (FR-IN-09/10/11), chặn quét sai ô/sai vùng (FR-IN-12), gợi ý ≤ 3 giây (NFR-IN-01), 10 người gợi ý cùng lúc không trùng ô (NFR-IN-03), chặn hạn dùng quá khứ (NFR-IN-04) |
| Tồn kho | Cộng/trừ tồn (FR-INV-04), chặn lấy sai lô FEFO (FR-INV-07), báo cáo tồn cũ Excel (FR-INV-12), tra cứu tồn (FR-INV-13), lịch sử thao tác (NFR-INV-03) |
| Xuất hàng | Tạo phiếu xuất (FR-OUT-01), gán lô FEFO (FR-OUT-02), quét xác nhận lấy (FR-OUT-05), đóng gói, bàn giao, xác nhận xuất (FR-OUT-07/08/09), phân quyền xuất (NFR-OUT-03) |
| Quản trị & phân tích | Heatmap (FR-MIS-01), giả lập nhiệt độ và phân quyền (FR-MIS-09), điểm nghẽn (FR-MIS-14/15), đăng nhập (FR-MIS-17), Dashboard nhanh (NFR-MIS-02), 50 yêu cầu đồng thời (NFR-MIS-05) |
| Rà code | Mã chứng từ gõ cứng tháng, lệch vùng nhiệt khi lọc vị trí, số liệu Bottleneck gõ cứng, giờ máy chủ thay vì giờ kho (UTC+7) |

---

## 3. Đọc và dùng `FEEDBACK.md`

File này viết để **GitHub Copilot đọc và làm theo**. Gồm 4 mục:

| Mục | Nội dung | Ai xử lý |
|---|---|---|
| 1. Kết quả | Bảng ✅/❌ từng hạng mục kèm số liệu; bảng trạng thái các lỗi đã báo trước đó | Đọc để nắm tình hình |
| 2. Việc cần sửa | Mỗi việc có: mã FR/NFR, hiện tượng + cách tái hiện, file/dòng, code trước/sau, test phải qua | **Copilot làm theo** |
| 3. Cần nhóm quyết định | Ngưỡng, định nghĩa nghiệp vụ, cấu hình Render, những gì chưa xác minh được | **Nhóm tự quyết**, Copilot không sửa |
| 4. Ghi chú | Giới hạn của lần kiểm tra | Tham khảo |

Dòng `Commit được kiểm tra: ...` ở đầu file cho biết kết quả ứng với commit web nào.

### Cách sửa code theo FEEDBACK bằng Copilot

1. Mở repo web trong VS Code, kéo code mới nhất (`git pull`).
2. Mở Copilot Chat (chế độ Agent/Edit), dán nội dung `FEEDBACK.md` hoặc link tới file, rồi nhắn:
   > Đọc FEEDBACK.md và chỉ làm các việc trong mục 2. Không sửa mục 3.
3. Chạy lại test: `python -m pytest -q tests` → phải đạt hết.
4. Commit và push lên `main`. Lượt kiểm tra kế tiếp (tối đa khoảng 5 tiếng sau) sẽ tự phát hiện commit mới, kiểm lại và cập nhật `FEEDBACK.md`.

Nếu mục 2 ghi **"Không có việc cần sửa. Không thay đổi code."** thì không cần làm gì.

---

## 4. Đọc báo cáo ngày (`bao-cao-ngay/<YYYY-MM-DD>.md`)

Tạo lúc khoảng 22:46 mỗi tối, gồm:

- **Tóm tắt:** trong ngày báo bao nhiêu việc, đã sửa bao nhiêu, còn bao nhiêu; kết quả test mới nhất.
- **Việc đã báo và cách xử lý:** giờ báo, mã FR/NFR, nhóm sửa ở commit nào, lúc mấy giờ, sửa ra sao, đã đạt chưa.
- **Commit trong ngày** của repo web.
- **Tình trạng FR/NFR chính:** ✅ đạt / ❌ lỗi / ⚠️ chưa kiểm.
- **Thử trên web (1–2 ví dụ):** kịch bản để tự vào web thử (xem mục 5).
- **Việc còn mở cho ngày mai.**

---

## 5. Tự thử trên web theo ví dụ trong báo cáo

1. Mở https://cold-storage-app-rnop.onrender.com/. Render bản miễn phí có thể mất 30–60 giây để khởi động nếu lâu không ai vào.
2. Đăng nhập bằng tài khoản demo mà ví dụ chỉ định. Mật khẩu demo lấy từ biến môi trường `FROSTFLOW_DEMO_PASSWORD` trên Render (hỏi người quản lý Render). Báo cáo **không bao giờ** ghi mật khẩu.

   | Tên đăng nhập | Vai trò |
   |---|---|
   | `admin` | Quản trị viên |
   | `quanly` | Quản lý kho |
   | `nhanhang` | NV nhận hàng |
   | `qc` | NV QC |
   | `cathang` | NV cất hàng |
   | `layhang` | NV lấy hàng |
   | `donggoi` | NV đóng gói |
   | `xuatkho` | NV xuất kho |
   | `kiemke` | NV kiểm kê |
   | `ketoan` | Kế toán kho |
   | `giamdoc` | Ban Giám đốc |

3. Làm theo các bước trong ví dụ, so với "kết quả đúng" và "dấu hiệu sai".

   Ví dụ mẫu (NFR-IN-04): đăng nhập `nhanhang` → tạo ASN cho SKU-TAO-08, hạn dùng là ngày hôm qua → phải hiện lỗi "Hạn sử dụng không được nhỏ hơn ngày hiện tại". Nếu ASN vẫn được tạo thì là lỗi.

4. Lưu ý: dữ liệu trên Render **lưu trong bộ nhớ**. Mỗi lần server khởi động lại, dữ liệu trở về dữ liệu mẫu, nên mã lô/đơn trong ví dụ có thể khác trên web.

---

## 6. Câu hỏi thường gặp

**Muốn kiểm tra ngay, không chờ lịch?**
Chủ tài khoản Claude mở scheduled task "Kiểm tra FrostFlow WMS" và chạy ngay, hoặc nhắn Claude yêu cầu kiểm tra. Lần chạy thủ công luôn là kiểm tra đầy đủ.

**Sao `FEEDBACK.md` không cập nhật sau khi mình push?**
Tác vụ chỉ commit khi kết quả **khác** lần trước. Nếu commit mới không làm thay đổi kết quả nào, file giữ nguyên. Ngoài ra, phải đợi tới lượt chạy kế tiếp.

**Sao có lỗi ghi "chưa xác minh"?**
Máy kiểm tra không vào được Render, hoặc thiếu thư viện (ví dụ `qrcode` được thay bằng module giả lập, nên chưa kiểm được QR quét được thật hay không). Những phần này nằm ở mục 3 hoặc 4 của `FEEDBACK.md` để nhóm tự kiểm.

**Tác vụ có đụng vào Render hay dữ liệu thật không?**
Không. Mọi thao tác ghi dữ liệu đều chạy trên bản sao cục bộ (`127.0.0.1`). Với Render, tác vụ chỉ mở trang chủ, không đăng nhập.

**Những file nào trong repo này do tác vụ ghi?**
Chỉ `FEEDBACK.md` và các file trong `bao-cao-ngay/`. Các file khác không bị đụng tới.
