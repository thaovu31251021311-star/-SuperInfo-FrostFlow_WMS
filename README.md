# FrostFlow WMS

**Hệ thống quản lý kho lạnh thực phẩm — bản mô phỏng chạy cục bộ**

FrostFlow WMS là ứng dụng web minh họa quy trình quản lý hàng hóa trong kho lạnh: từ lập kế hoạch nhận hàng, kiểm tra chất lượng, sắp xếp vị trí lưu trữ, theo dõi tồn kho và hạn sử dụng, cho đến lấy hàng, đóng gói và bàn giao xuất kho. Ứng dụng cũng có dashboard, sơ đồ Heatmap, cảnh báo, báo cáo và các vai trò người dùng mẫu để thử nghiệm quy trình.

> **Phạm vi của bản này:** ứng dụng chỉ lắng nghe trên `127.0.0.1`. Chỉ trình duyệt trên chính máy đang chạy chương trình truy cập được; ứng dụng không mở cho máy khác trong mạng LAN và không tạo đường dẫn công khai.

---

## Mục lục

1. [Tổng quan dự án](#1-tổng-quan-dự-án)
2. [Phạm vi sử dụng và giới hạn](#2-phạm-vi-sử-dụng-và-giới-hạn)
3. [Chức năng theo phân hệ](#3-chức-năng-theo-phân-hệ)
4. [Vai trò người dùng và quyền hạn](#4-vai-trò-người-dùng-và-quyền-hạn)
5. [Luồng nghiệp vụ tiêu biểu](#5-luồng-nghiệp-vụ-tiêu-biểu)
6. [Cài đặt và khởi chạy](#6-cài-đặt-và-khởi-chạy)
7. [Đăng nhập và dữ liệu mẫu](#7-đăng-nhập-và-dữ-liệu-mẫu)
8. [Hướng dẫn sử dụng](#8-hướng-dẫn-sử-dụng)
9. [Kho lạnh, Heatmap và quy tắc lưu trữ](#9-kho-lạnh-heatmap-và-quy-tắc-lưu-trữ)
10. [Kiến trúc và cấu trúc thư mục](#10-kiến-trúc-và-cấu-trúc-thư-mục)
11. [Các API chính](#11-các-api-chính)
12. [Công nghệ và thư viện](#12-công-nghệ-và-thư-viện)
13. [Bảo mật, dữ liệu và vận hành](#13-bảo-mật-dữ-liệu-và-vận-hành)
14. [Khắc phục sự cố](#14-khắc-phục-sự-cố)
15. [Tài liệu đi kèm](#15-tài-liệu-đi-kèm)

---

## 1. Tổng quan dự án

### 1.1 Mục tiêu

FrostFlow WMS mô phỏng cách một kho lạnh có thể phối hợp nhiều vị trí công việc trên cùng một hệ thống. Thay vì quản lý riêng lẻ phiếu nhận hàng, lô tồn, vị trí kệ và đơn xuất, ứng dụng kết nối các bước này thành một chuỗi có trạng thái và có ghi nhận thao tác.

Các mục tiêu chính:

- Theo dõi lô hàng từ lúc dự kiến nhận đến khi được cất vào vị trí.
- Hỗ trợ kiểm tra nhiệt độ, tình trạng bao bì và xử lý lô không đạt.
- Gợi ý vị trí lưu kho dựa trên nhiệt độ, sức chứa, mức độ đầy, vị trí và nhóm thực phẩm.
- Tra cứu tồn kho theo lô, SKU, vị trí, trạng thái và hạn sử dụng.
- Hỗ trợ nguyên tắc **FEFO** (*First Expired, First Out*) khi soạn hàng xuất.
- Minh họa Heatmap, cảnh báo, kiểm kê, điều chuyển và báo cáo quản trị.
- Thể hiện cách phân chia công việc giữa quản lý và nhân viên kho thông qua các vai trò mẫu.

### 1.2 Đối tượng sử dụng

- Người muốn xem thử một quy trình WMS dành cho kho lạnh.
- Nhóm phát triển hoặc học tập cần một ứng dụng mẫu có giao diện web, API và dữ liệu minh họa.
- Người cần trình diễn nghiệp vụ nhận hàng, kiểm kho, xuất hàng và báo cáo trên máy cá nhân.

Đây là **ứng dụng mô phỏng nghiệp vụ**, không phải hệ thống điều khiển thiết bị lạnh hoặc phần mềm vận hành kho thương mại đã được chứng nhận.

### 1.3 Các màn hình

| Màn hình | Địa chỉ | Mục đích |
|---|---|---|
| Dashboard quản lý | `http://127.0.0.1:8000/` | Tổng quan, nhập hàng, tồn kho, xuất hàng, cảnh báo và báo cáo |
| Giao diện nhân viên | `http://127.0.0.1:8000/mobile` | Giao diện gọn cho thao tác nhận hàng, QC, cất hàng, picking và kiểm kê |

Giao diện nhân viên là trang web responsive chạy trong trình duyệt; không phải ứng dụng iOS/Android độc lập.

---

## 2. Phạm vi sử dụng và giới hạn

### 2.1 Bản sao này chạy trên máy cá nhân

Server trong bản sao được cấu hình với địa chỉ `127.0.0.1`. Địa chỉ này chỉ trỏ về máy đang chạy ứng dụng. Không dùng địa chỉ IP LAN của máy để truy cập từ điện thoại hoặc máy khác.

Các mã QR có thể chứa đường dẫn tra cứu dựa trên địa chỉ mà trình duyệt đang dùng. Với bản chạy cục bộ, đường dẫn QR dạng `127.0.0.1` chỉ có ý nghĩa trên cùng máy; điện thoại khác không thể dùng `127.0.0.1` của máy tính để mở trang đó.

### 2.2 Dữ liệu là dữ liệu mô phỏng

- Dữ liệu nghiệp vụ được giữ trong bộ nhớ của tiến trình Python, không ghi vào cơ sở dữ liệu hay tệp lưu trữ.
- Mỗi lần khởi động, ứng dụng dựng lại dữ liệu mẫu ban đầu.
- Thao tác thử nghiệm như nhận hàng, đổi tồn, tạo đơn, đổi mật khẩu hoặc tạo người dùng sẽ mất sau khi dừng/khởi động lại server.
- Một số hành động như gửi thông báo khách hàng và mô phỏng nhiệt độ chỉ được ghi nhận trong ứng dụng; không kết nối dịch vụ email, SMS hay cảm biến thật.
- Hàng chờ offline trên giao diện nhân viên được lưu trong `localStorage` của trình duyệt và chỉ áp dụng cho dữ liệu quét nhận hàng; đây không phải cơ chế lưu trữ ngoại tuyến cho toàn bộ hệ thống.

### 2.3 Không nên dùng trực tiếp cho vận hành thật

Ứng dụng chưa có cơ sở dữ liệu bền vững, sao lưu/khôi phục, cấu hình bí mật, triển khai đa người dùng an toàn hay tích hợp thiết bị và dịch vụ thực tế. Tài khoản mặc định và dữ liệu mẫu chỉ phục vụ trình diễn. Không nhập dữ liệu cá nhân, dữ liệu khách hàng thật hoặc thông tin vận hành nhạy cảm vào bản demo.

---

## 3. Chức năng theo phân hệ

### 3.1 Nhập hàng (Inbound)

- Tạo **ASN** (*Advance Shipping Notice*) với nhà cung cấp, SKU, khối lượng dự kiến, số pallet, thể tích và hạn sử dụng.
- Nhập danh sách ASN từ tệp CSV hoặc Excel `.xlsx`.
- Đối chiếu lượng/mã hàng thực nhận với ASN; ghi nhận trường hợp khớp hoặc có sai lệch.
- Tạo mã lô và mã QR để tra cứu thông tin lô.
- Ghi nhận kết quả QC: nhiệt độ lõi và tình trạng bao bì.
- Xử lý lô đạt, không đạt hoặc chỉ có một phần khối lượng đạt; hỗ trợ cách ly và quyết định xử lý ngoại lệ.
- Đề xuất vị trí lưu kho hợp lệ, giữ chỗ tạm thời và xác nhận cất hàng bằng mã ô kệ.
- Ghi nhận Audit Trail cho các thao tác chính của quy trình.

### 3.2 Tồn kho (Inventory)

- Tra cứu lô theo mã lô, SKU, tên hàng hoặc vị trí; lọc theo khu vực.
- Xem khối lượng, thể tích, vị trí, nhóm hàng, trạng thái và số ngày còn lại đến hạn.
- Quản lý danh mục SKU: tạo/cập nhật và bật/tắt mặt hàng.
- Phân loại lô thành bình thường, cận hạn, hết hạn, cách ly, đã hủy hoặc không còn hoạt động.
- Tạo và xử lý lệnh điều chuyển giữa các ô kệ; xác nhận vị trí nguồn/đích khi thao tác.
- Sinh nhiệm vụ kiểm kê theo mức ưu tiên ABC; nộp kết quả và yêu cầu duyệt khi phát sinh chênh lệch.
- Lập và duyệt đề nghị hủy đối với lô hết hạn hoặc bị cách ly.
- Truy vết lô qua lịch sử thao tác và xem báo cáo hàng lưu kho lâu (Aging).

### 3.3 Xuất hàng (Outbound)

- Tạo đơn xuất theo khách hàng, SKU và khối lượng yêu cầu.
- Tự động đề xuất lô khả dụng theo FEFO: hạn dùng sớm hơn được ưu tiên xuất trước.
- Gom từ hai đơn phù hợp trở lên thành một Wave để minh họa soạn hàng theo đợt.
- Xác nhận lấy hàng bằng mã lô; hệ thống chặn lô không đúng thứ tự FEFO hoặc lô hết hạn/cách ly.
- Xác nhận đóng gói, tạo mã vận đơn và nội dung QR.
- Ghi nhận tên tài xế, chữ ký và khối lượng bàn giao.
- Xác nhận xuất kho, cập nhật tồn và ghi thông báo mô phỏng vào nhật ký.

### 3.4 Dashboard, Heatmap và cảnh báo

- Tổng hợp chỉ số tồn kho, sức chứa và trạng thái các khu vực.
- Hiển thị các ô kệ theo tình trạng sử dụng, cách ly hoặc chưa khai báo sức chứa.
- Tính mức lấp đầy dựa trên chỉ số cao hơn giữa tỷ lệ khối lượng và tỷ lệ thể tích.
- Phát hiện cảnh báo về mức đầy, nhiệt độ, tồn an toàn và hạn sử dụng.
- Tổng hợp một số điểm nghẽn về sức chứa, thời gian thao tác và nhiệt độ.
- Đưa ra gợi ý cân bằng tải hoặc gom hàng ở mức mô phỏng; người dùng vẫn cần xem xét trước khi thực hiện điều chuyển.
- Cho phép xác nhận đã xử lý cảnh báo (ACK).
- Có chế độ sáng/tối; lựa chọn giao diện được giữ trong trình duyệt.

### 3.5 MIS, quản trị và báo cáo

- Xem lịch sử nhiệt độ và kích hoạt mô phỏng nhiệt độ để trình diễn cảnh báo.
- Điều chỉnh một số trọng số gợi ý cất hàng.
- Quản lý người dùng, trạng thái tài khoản và một số thao tác phân quyền.
- Cấu hình sức chứa ô kệ, dải nhiệt khu vực và khai báo vị trí mới (quyền quản trị).
- Xem Audit Trail để tra cứu người thao tác, thời điểm, nội dung và đối tượng liên quan.
- Xuất báo cáo Excel `.xlsx` hoặc PDF dạng hình ảnh:
  - Báo cáo tồn kho tổng hợp.
  - Báo cáo hàng lưu kho lâu (Aging).
  - Báo cáo kiểm kê luân phiên.
  - Biên bản/đề nghị hủy hàng.
  - Nhãn vận chuyển cho đơn xuất.

PDF được dựng thành trang ảnh để hạn chế sửa nội dung trực tiếp; đây không phải biện pháp mã hóa hay bảo vệ tài liệu tuyệt đối.

### 3.6 Giao diện nhân viên trên thiết bị nhỏ

Giao diện `/mobile` có năm khu vực thao tác:

1. **Tổng quan:** KPI và tóm tắt khu vực.
2. **Nhận & QC:** đối chiếu nhận hàng, hàng chờ QC và hàng chờ đồng bộ.
3. **Cất hàng:** xem gợi ý vị trí và xác nhận cất.
4. **Lấy FEFO:** xem danh sách lấy hàng và xác nhận mã lô.
5. **Kiểm kê:** xem nhiệm vụ kiểm kê và cảnh báo hiện trường.

Trạng thái offline có thể được bật để minh họa việc xếp hàng một số lượt đối chiếu nhận hàng. Khi trực tuyến trở lại, ứng dụng thử đồng bộ các lượt này; bản ghi lỗi được giữ lại trong trình duyệt để người dùng xem lại. Việc quét trong bản hiện tại là nhập mã vào trường văn bản (có thể dùng máy quét gửi phím); giao diện chưa tích hợp camera để đọc QR.

---

## 4. Vai trò người dùng và quyền hạn

Ứng dụng có 11 tài khoản mẫu tương ứng với các vai trò nghiệp vụ dưới đây. Mô tả “vai trò” là trách nhiệm trong quy trình; cột “thao tác được kiểm tra” nêu các hành động ghi dữ liệu hiện có kiểm tra vai trò ở phía server.

| Mã vai trò | Chức danh | Vai trò trong quy trình | Thao tác chính được kiểm tra ở server |
|---|---|---|---|
| `admin` | Quản trị viên | Chịu trách nhiệm cấu hình và kiểm soát toàn hệ thống; xử lý ngoại lệ quản trị. | Có quyền trên hầu hết nghiệp vụ; cấu hình nhiệt độ/sức chứa/vị trí; quản lý tài khoản và khóa/mở khóa; có thể gán vai trò Admin. |
| `manager` | Quản lý kho | Điều phối hoạt động nhập, tồn và xuất; duyệt các thay đổi cần kiểm soát. | Tạo/đối chiếu ASN; duyệt ngoại lệ QC, kiểm kê, hủy; điều phối cất hàng, SKU, điều chuyển, đơn xuất; cập nhật trọng số; quản lý người dùng nhưng không được gán Admin hoặc khóa tài khoản. |
| `receiver` | Nhân viên nhận hàng | Tiếp nhận hàng từ nhà cung cấp và đối chiếu chứng từ/số lượng thực tế. | Tạo/nhập ASN, in lại QR và đối chiếu hàng nhận. |
| `qc` | Nhân viên kiểm soát chất lượng | Kiểm tra nhiệt độ, bao bì và ghi nhận đạt/không đạt trước khi đưa hàng vào kho. | Ghi kết quả QC cho ASN đã đối chiếu; quyết định xử lý ngoại lệ thuộc quản lý/Admin. |
| `putaway` | Nhân viên cất hàng | Thực hiện đưa hàng đạt QC vào vị trí phù hợp, xác nhận đúng ô kệ. | Xem gợi ý, giữ/nhả chỗ, xác nhận cất hàng và tạo/hoàn tất lệnh điều chuyển. |
| `picker` | Nhân viên lấy hàng | Soạn đúng lô và vị trí theo danh sách FEFO. | Xác nhận lấy lô theo thứ tự FEFO; không tự tạo/hoàn tất đơn xuất. |
| `packer` | Nhân viên đóng gói | Đóng gói đơn đã lấy đủ và chuẩn bị nhãn vận chuyển. | Xác nhận đóng gói; được phép gọi chức năng xuất báo cáo. Bàn giao/xác nhận xuất do vai trò khác được cấp quyền thực hiện. |
| `outbound` | Nhân viên xuất kho | Điều phối quy trình đơn xuất từ lúc lập đơn đến bàn giao và xác nhận xuất. | Tạo đơn, gom Wave, picking, đóng gói, bàn giao tài xế, xác nhận xuất và xuất báo cáo. |
| `auditor` | Nhân viên kiểm kê | Kiểm đếm thực tế, ghi nhận chênh lệch và chuyển kết quả chờ duyệt. | Tạo nhiệm vụ và nộp kết quả kiểm kê; không tự duyệt điều chỉnh tồn. |
| `accountant` | Kế toán kho | Theo dõi số liệu phục vụ đối soát, báo cáo và kiểm tra chứng từ. | Được gọi chức năng xuất báo cáo; việc lập/duyệt phiếu hủy trong phiên bản hiện tại do quản lý/Admin kiểm soát ở server. |
| `director` | Ban Giám đốc | Theo dõi tình hình chung và xem báo cáo phục vụ quyết định. | Xem dashboard/cảnh báo và xuất báo cáo; không được cấp các thao tác cấu hình kho hoặc sửa tồn qua các kiểm tra nghiệp vụ hiện có. |

### 4.1 Lưu ý về phân quyền hiện tại

- Các tab giao diện hiện được phân bổ như sau: `admin` và `manager` thấy tổng quan, nhập, tồn, xuất, cảnh báo và báo cáo; `receiver` thấy nhập/tồn; `qc` thấy nhập; `putaway` thấy tổng quan/nhập/tồn; `picker` thấy xuất/tồn; `packer` thấy xuất; `outbound` thấy xuất/tồn; `auditor` thấy tồn; `accountant` thấy tồn/báo cáo; `director` thấy tổng quan/cảnh báo/báo cáo.
- Giao diện ẩn/hiện một số màn hình dựa trên vai trò, nhưng việc ẩn menu không thay thế kiểm tra quyền ở server.
- Một số endpoint đọc dữ liệu chỉ kiểm tra đã đăng nhập, chưa giới hạn chi tiết theo vai trò.
- Bảng mô tả quyền trong hồ sơ tài khoản và danh sách vai trò trong giao diện chưa đồng nhất hoàn toàn với 11 vai trò mẫu. Một số thao tác quản lý vai trò có thể chỉ nhận một tập con vai trò.
- Vì vậy, RBAC hiện phù hợp để minh họa quy trình và phân công; chưa nên xem là mô hình phân quyền hoàn chỉnh để triển khai thực tế.

---

## 5. Luồng nghiệp vụ tiêu biểu

### 5.1 Nhập hàng

1. Nhân viên nhận hàng tạo ASN hoặc nhập danh sách ASN từ CSV/XLSX.
2. Khi xe đến, đối chiếu mã hàng và khối lượng thực nhận với ASN.
3. Chuyển lô đã đối chiếu sang bước QC.
4. Nhân viên QC ghi nhiệt độ lõi và tình trạng bao bì:
   - Nếu đạt, lô đủ điều kiện được cất.
   - Nếu không đạt, lô được cách ly; trường hợp lỗi một phần có thể tách phần không đạt.
5. Quản lý/Admin quyết định xử lý ngoại lệ khi cần.
6. Nhân viên cất hàng yêu cầu gợi ý vị trí; hệ thống loại vị trí sai nhiệt độ, thiếu sức chứa, đang bị giữ/cách ly hoặc có nguy cơ lây nhiễm chéo.
7. Xác nhận đúng ô kệ bằng cách quét hoặc nhập mã QR/mã vị trí.

### 5.2 Xuất hàng

1. Tạo đơn xuất với khách hàng, SKU và khối lượng.
2. Hệ thống tìm tồn kho khả dụng và phân bổ lô theo hạn sử dụng FEFO.
3. Có thể gom ít nhất hai đơn phù hợp vào một Wave.
4. Nhân viên lấy hàng xác nhận từng lô; lô sai thứ tự hoặc lô không được phép xuất sẽ bị chặn.
5. Sau khi lấy đủ, nhân viên đóng gói và tạo mã vận đơn.
6. Ghi nhận thông tin tài xế, chữ ký và khối lượng bàn giao.
7. Xác nhận xuất kho để trừ tồn. Thông báo khách hàng ở bước này chỉ là bản ghi mô phỏng, không gửi email/SMS thật.

### 5.3 Kiểm kê và điều chỉnh tồn

1. Tạo nhiệm vụ kiểm kê ưu tiên theo phân loại ABC.
2. Nhân viên kiểm kê xác nhận đúng vị trí và nhập khối lượng thực tế.
3. Nếu có chênh lệch, nhiệm vụ chuyển trạng thái chờ duyệt.
4. Quản lý/Admin duyệt hoặc từ chối; khi duyệt, tồn kho được điều chỉnh và ghi Audit Trail.

---

## 6. Cài đặt và khởi chạy

### 6.1 Yêu cầu

- Python **3.10 trở lên**.
- Windows 10/11, Linux hoặc macOS có Python và PowerShell/Terminal.
- Truy cập Internet chỉ cần thiết khi cài dependencies lần đầu (nếu máy chưa có sẵn các gói). Khi đã cài xong, ứng dụng chạy trên máy cục bộ.

### 6.2 Windows — PowerShell

Mở PowerShell tại thư mục chứa `app.py` (thư mục gốc của dự án), sau đó chạy:

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Sau khi server khởi động, mở `http://127.0.0.1:8000/` hoặc `http://127.0.0.1:8000/mobile`.

Trong bản sao này, `start_server.bat` có thể dùng để khởi động nhanh sau khi cài dependencies. Nếu thư mục `.venv` tồn tại, batch file ưu tiên dùng Python trong môi trường đó; nếu không, nó thử dùng lệnh `python` có sẵn trên PATH.

### 6.3 Linux hoặc macOS — Terminal

Từ thư mục dự án:

```bash
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Dừng server bằng `Ctrl+C` trong cửa sổ terminal đang chạy.

### 6.4 Đổi cổng

Mặc định server dùng cổng `8000`. Nếu cổng này đang được chương trình khác sử dụng, có thể chọn cổng khác.

PowerShell:

```powershell
$env:PORT = "8001"
.\.venv\Scripts\python.exe app.py
```

Linux/macOS:

```bash
PORT=8001 python app.py
```

Khi đó hãy mở `http://127.0.0.1:8001/`. Server trong bản sao vẫn bind vào loopback, kể cả khi đổi cổng.

---

## 7. Đăng nhập và dữ liệu mẫu

### 7.1 Tài khoản mẫu

Tất cả tài khoản demo ban đầu dùng mật khẩu **`123456`**.

| Tên đăng nhập | Chức danh | Tên hiển thị |
|---|---|---|
| `admin` | Quản trị viên | Nguyễn Quản Trị |
| `quanly` | Quản lý kho | Trần Quản Lý Kho |
| `nhanhang` | Nhân viên nhận hàng | Lê Văn Nhận |
| `qc` | Nhân viên QC | Phạm Thị QC |
| `cathang` | Nhân viên cất hàng | Hoàng Văn Cất |
| `layhang` | Nhân viên lấy hàng | Đỗ Văn Lấy |
| `donggoi` | Nhân viên đóng gói | Vũ Thị Đóng Gói |
| `xuatkho` | Nhân viên xuất kho | Bùi Văn Xuất |
| `kiemke` | Nhân viên kiểm kê | Ngô Thị Kiểm Kê |
| `ketoan` | Kế toán kho | Đặng Kế Toán |
| `giamdoc` | Ban Giám đốc | Phan Giám Đốc |

Ở màn hình đăng nhập có các nút đăng nhập nhanh cho tài khoản demo. Mật khẩu mặc định được nhúng để tiện trình diễn; không dùng các tài khoản này cho môi trường có dữ liệu thật.

### 7.2 Dữ liệu khởi tạo

Mỗi lần chạy, ứng dụng nạp bộ dữ liệu minh họa gồm danh mục SKU, ba khu vực nhiệt độ, các ô kệ, lô tồn, ASN, đơn xuất, nhiệm vụ kiểm kê và nhật ký mẫu. Ngày nhập/hạn sử dụng của một số bản ghi được tính tương đối theo ngày chạy, vì vậy trạng thái cận hạn có thể thay đổi theo thời gian.

---

## 8. Hướng dẫn sử dụng

### 8.1 Bắt đầu

1. Khởi chạy server và mở trang Dashboard.
2. Đăng nhập bằng một tài khoản demo hoặc chọn đăng nhập nhanh.
3. Chọn phân hệ phù hợp với nhiệm vụ. Các mục nhìn thấy phụ thuộc vai trò.
4. Thử các bản ghi có sẵn trước khi tạo dữ liệu mới; đây là dữ liệu demo và có thể khôi phục bằng cách khởi động lại server.
5. Khi hoàn tất, đăng xuất hoặc nhấn `Ctrl+C` ở cửa sổ server.

### 8.2 Nhập ASN từ CSV hoặc Excel

Endpoint nhập chấp nhận CSV UTF-8 hoặc tệp `.xlsx`. Hàng đầu tiên của bảng tính cần có các tiêu đề sau:

| Cột | Ý nghĩa | Ví dụ |
|---|---|---|
| `supplier` | Nhà cung cấp | `MeatMaster VN` |
| `sku_code` | Mã SKU đã có trong danh mục | `SKU-BO-01` |
| `expected_weight_kg` | Khối lượng dự kiến | `600` |
| `expected_pallets` | Số pallet | `2` |
| `pallet_volume_m3` | Thể tích pallet | `2.8` |
| `expiry_date` | Hạn sử dụng theo `YYYY-MM-DD` | `2027-03-15` |

`sku_code` phải trỏ tới SKU đang hoạt động. Mỗi dòng hợp lệ sẽ tạo một ASN; nên thử với một vài dòng dữ liệu mẫu trước khi nhập danh sách dài.

### 8.3 Tiếp nhận và QC

- Chọn ASN đang chờ nhận.
- Nhập/scan mã ASN hoặc mã lô và khối lượng thực nhận.
- Mã hàng không khớp sẽ bị từ chối; chênh lệch khối lượng được ghi nhận để kiểm tra.
- Với ASN đã đối chiếu, nhân viên QC nhập nhiệt độ lõi và tình trạng bao bì.
- Chỉ lô đạt các điều kiện QC mới được chuyển tiếp bình thường sang Putaway. Kết quả không đạt được cách ly để quản lý xử lý.

### 8.4 Gợi ý và xác nhận Putaway

- Chọn ASN đã đạt QC và yêu cầu gợi ý.
- Đọc các vị trí đề xuất cùng thông tin sức chứa, nhiệt độ và lý do loại trừ.
- Hệ thống giữ chỗ tạm thời cho vị trí đề xuất hàng đầu; chỗ giữ sẽ hết hạn sau khoảng 20 phút nếu không hoàn tất.
- Nhân viên scan hoặc nhập mã ô kệ để xác nhận. Nếu vị trí thực tế khác đề xuất, dùng luồng ngoại lệ phù hợp thay vì xác nhận sai mã.

Trọng số mặc định của thuật toán gợi ý là cân bằng tải 40%, khoảng cách cửa 25%, tầng phù hợp trọng lượng 20% và ưu tiên cùng nhóm hàng 15%. Tập vị trí được lọc theo điều kiện trước khi chấm điểm. Điểm gần cửa có ảnh hưởng rõ hơn với SKU cận hạn hoặc có tần suất xuất cao; với các SKU khác, thành phần này dùng điểm nền.

### 8.5 Theo dõi tồn kho và cảnh báo

- Dùng tìm kiếm theo mã lô, SKU, tên mặt hàng hoặc vị trí.
- Theo dõi tình trạng hạn sử dụng, sức chứa, vị trí và trạng thái cách ly.
- Xem cảnh báo về lô cận hạn/hết hạn, tồn dưới Safety Stock, sức chứa và nhiệt độ.
- Việc xác nhận cảnh báo chỉ đánh dấu đã ghi nhận; cần xử lý nguyên nhân vận hành bên ngoài nếu có.

### 8.6 Kiểm kê, điều chuyển và hủy hàng

- Tạo nhiệm vụ kiểm kê; ưu tiên được xác định theo lớp ABC của SKU.
- Nhập khối lượng đếm được và mã vị trí; nếu có chênh lệch, ghi lý do khi được yêu cầu.
- Quản lý/Admin duyệt kết quả trước khi điều chỉnh tồn.
- Điều chuyển yêu cầu vị trí đích hợp lệ; xác nhận mã vị trí nguồn và đích khi hoàn tất.
- Chỉ lập đề nghị hủy cho lô đã hết hạn hoặc bị cách ly. Việc duyệt hủy do quản lý/Admin thực hiện.

### 8.7 Xuất hàng

- Tạo đơn bằng khách hàng, SKU và khối lượng cần giao.
- Hệ thống phân bổ một hoặc nhiều lô theo FEFO, loại các lô không đủ điều kiện.
- Tạo Wave khi có tối thiểu hai đơn phù hợp.
- Khi picking, nhập/scan mã lô được yêu cầu; quét nhầm lô sẽ bị chặn và có cảnh báo.
- Sau khi lấy đủ, xác nhận đóng gói; ghi nhận bàn giao tài xế và cuối cùng xác nhận xuất kho.
- Khối lượng bàn giao phải khớp yêu cầu trong ngưỡng hệ thống cho phép.

### 8.8 Báo cáo và tem QR

Trang báo cáo hỗ trợ tải Excel hoặc PDF cho các loại dữ liệu mà hệ thống đang quản lý. QR có thể biểu diễn mã lô, mã vị trí hoặc mã vận đơn; nếu nội dung QR là liên kết `127.0.0.1`, hãy mở liên kết trên chính máy chạy server.

---

## 9. Kho lạnh, Heatmap và quy tắc lưu trữ

### 9.1 Các khu vực mẫu

| Khu | Mục đích minh họa | Dải nhiệt độ |
|---|---|---:|
| A | Đông lạnh; thịt và thủy hải sản đông lạnh | `-25°C` đến `-18°C` |
| B | Bảo quản lạnh; sữa, trứng, đồ ăn chế biến | `0°C` đến `4°C` |
| C | Bảo quản mát; rau củ và nông sản | `8°C` đến `12°C` |

Dữ liệu mẫu có 28 ô kệ trên ba khu vực. Đây là cấu hình minh họa trong `models.py`, không phải sơ đồ chuẩn cho một kho thật.

### 9.2 Mã vị trí

Mã có dạng gần như `A1-T1-01`:

- Ký tự đầu: khu vực, ví dụ `A`.
- Phần tiếp theo: dãy, ví dụ `1`.
- `T1`/`T2`: tầng 1 hoặc tầng 2.
- Phần cuối: cột, ví dụ `01`.

Mã QR vị trí có tiền tố `QR-BIN-`; giao diện có thể nhận mã QR hoặc mã vị trí dạng thường.

### 9.3 Tính mức lấp đầy

Ứng dụng so sánh tỷ lệ sử dụng trọng lượng và thể tích:

```text
mức lấp đầy = max(đang dùng / sức chứa trọng lượng,
                  đang dùng / sức chứa thể tích) × 100%
```

Từ mức lấp đầy và trạng thái ô, dashboard phân biệt vị trí còn trống, đang sử dụng, cảnh báo, quá tải, cách ly hoặc chưa khai báo sức chứa. Các ngưỡng cảnh báo chính được cấu hình ở mức 80% và 90%; không nên xem màu Heatmap thay thế quy trình kiểm tra an toàn thực tế.

### 9.4 Nhóm hàng và tương thích

Danh mục mẫu gồm sáu nhóm:

- `thit_song` — thịt sống.
- `hai_san_song` — thủy hải sản sống.
- `thuc_pham_chin` — thực phẩm chín/ăn liền.
- `sua_che_pham` — sữa và chế phẩm sữa.
- `rau_cu_qua` — rau củ quả.
- `nang_mui` — thực phẩm/gia vị nặng mùi.

Khi gợi ý vị trí, ứng dụng kiểm tra nhóm hàng tương kỵ trong cùng ô và các ô liền kề, đồng thời xem nhiệt độ khu vực, sức chứa, trạng thái cách ly và chỗ đang được giữ. Bộ quy tắc hiện là dữ liệu mẫu có thể cấu hình, không thay thế tiêu chuẩn vệ sinh hoặc quy trình HACCP của đơn vị vận hành.

---

## 10. Kiến trúc và cấu trúc thư mục

### 10.1 Kiến trúc ở mức tổng quát

```text
Trình duyệt
  ├─ Dashboard: HTML + CSS + JavaScript
  └─ Giao diện nhân viên: HTML + CSS + JavaScript
                 │ HTTP/JSON
                 ▼
          Starlette / app.py
                 │ gọi nghiệp vụ
                 ▼
       FrostFlowStore / models.py
       (dữ liệu và logic trong RAM)
          ├─ QR: qr_util.py
          ├─ Excel: excel_export.py
          └─ PDF: pdf_export.py
```

### 10.2 Tệp và thư mục

| Đường dẫn | Trách nhiệm |
|---|---|
| `app.py` | Tạo Starlette app, định nghĩa trang, endpoint API, xác thực session và xuất báo cáo. |
| `models.py` | Các lớp dữ liệu, dữ liệu seed, quy tắc nghiệp vụ, phân quyền thao tác và in-memory store. |
| `qr_util.py` | Tạo QR dưới dạng SVG hoặc ảnh để dùng trong PDF. |
| `excel_export.py` | Dựng workbook Excel có định dạng báo cáo. |
| `pdf_export.py` | Dựng báo cáo/tem PDF dạng hình ảnh. |
| `requirements.txt` | Danh sách thư viện Python cần cài. |
| `templates/dashboard.html` | Cấu trúc HTML của dashboard. |
| `templates/mobile.html` | Cấu trúc HTML của giao diện nhân viên. |
| `static/dashboard.js` | Tương tác giao diện dashboard, gọi API và hiển thị dữ liệu. |
| `static/mobile.js` | Tương tác giao diện nhân viên, trạng thái offline và hàng chờ nhận hàng. |
| `static/styles.css` | Kiểu dáng, bố cục responsive và theme sáng/tối. |
| `start_server.bat` | Tiện ích khởi chạy trên Windows. |
| `*.pdf`, `*.pptx` | Tài liệu yêu cầu, sơ đồ và phân công đi kèm dự án; không cần để server khởi động. |

### 10.3 Các nhóm dữ liệu nghiệp vụ

Trong mã nguồn, store quản lý các đối tượng chính như:

- **SKU:** tên hàng, đơn vị, nhóm thực phẩm, dải nhiệt, hạn bảo quản, Safety Stock và phân lớp ABC.
- **Zone/Bin:** khu vực, dải nhiệt, sức chứa, trạng thái, vị trí và QR.
- **ASN/Lô hàng:** thông tin nhà cung cấp, hàng dự kiến/thực nhận, QC, hạn sử dụng và vị trí tồn.
- **Đơn xuất/Wave:** khách hàng, lượng yêu cầu, lô được phân bổ, picking và trạng thái bàn giao.
- **Người dùng/Phiên:** vai trò, trạng thái tài khoản, token và thời điểm hoạt động gần nhất.
- **Kiểm kê/Điều chuyển/Hủy:** nhiệm vụ, chênh lệch, phê duyệt và trạng thái thực hiện.
- **Audit/Nhiệt độ/Cảnh báo:** lịch sử thao tác, số đo mô phỏng và cảnh báo.

---

## 11. Các API chính

Các endpoint dưới đây phục vụ giao diện web và nhận JSON/biểu mẫu tùy chức năng. Phần lớn thao tác nghiệp vụ yêu cầu session; một số chức năng tra cứu QR và liệt kê tài khoản demo không yêu cầu đăng nhập. Quyền cụ thể còn phụ thuộc vào kiểm tra trong mã nguồn.

### Trang và xác thực

| Method | Đường dẫn | Mục đích |
|---|---|---|
| `GET` | `/` | Dashboard |
| `GET` | `/mobile` | Giao diện nhân viên |
| `GET` | `/qr` | Trang thông tin QR |
| `GET` | `/api/qr-svg` | Tạo QR SVG theo yêu cầu |
| `POST` | `/api/login` | Đăng nhập và tạo session token |
| `POST` | `/api/logout` | Đăng xuất |
| `GET` | `/api/profile` | Hồ sơ và vai trò hiện tại |
| `POST` | `/api/profile/update` | Cập nhật thông tin cá nhân |
| `POST` | `/api/profile/change-password` | Đổi mật khẩu |
| `GET` | `/api/demo-accounts` | Danh sách tên tài khoản demo, không trả mật khẩu |
| `POST` | `/api/admin/assign-role` | Gán vai trò trong giới hạn hiện thực hóa |

### Nhập hàng và Putaway

| Method | Đường dẫn | Mục đích |
|---|---|---|
| `POST` | `/api/asn/create` | Tạo ASN |
| `POST` | `/api/asn/import` | Nhập ASN từ CSV/XLSX |
| `POST` | `/api/asn/reprint` | Tạo lại nội dung QR ASN |
| `POST` | `/api/asn/match` | Đối chiếu hàng thực nhận |
| `POST` | `/api/asn/qc` | Ghi kết quả QC |
| `POST` | `/api/asn/quarantine-decide` | Quyết định xử lý ngoại lệ QC |
| `POST` | `/api/putaway/suggest` | Gợi ý và giữ chỗ vị trí |
| `POST` | `/api/putaway/release` | Nhả chỗ giữ |
| `POST` | `/api/putaway/confirm` | Xác nhận cất hàng |
| `POST` | `/api/putaway/exception` | Xử lý ngoại lệ Putaway |

### Tồn kho và kiểm soát

| Method | Đường dẫn | Mục đích |
|---|---|---|
| `GET` | `/api/inventory/search` | Tra cứu tồn kho |
| `GET` | `/api/audit/trace` | Tra cứu lịch sử theo lô/người/thao tác |
| `POST` | `/api/sku/upsert` | Thêm/cập nhật SKU |
| `POST` | `/api/sku/toggle` | Bật/tắt SKU |
| `POST` | `/api/inventory/expiry-scan` | Quét và cập nhật trạng thái hạn sử dụng |
| `POST` | `/api/bin/quarantine` | Cách ly hoặc mở cách ly ô kệ |
| `POST` | `/api/transfer/create` | Tạo lệnh điều chuyển |
| `POST` | `/api/transfer/complete` | Xác nhận điều chuyển |
| `POST` | `/api/cycle/generate` | Tạo nhiệm vụ kiểm kê |
| `POST` | `/api/cycle/submit` | Nộp kết quả kiểm kê |
| `POST` | `/api/cycle/approve` | Duyệt/từ chối điều chỉnh kiểm kê |
| `POST` | `/api/disposal/create` | Lập đề nghị hủy |
| `POST` | `/api/disposal/approve` | Duyệt/từ chối đề nghị hủy |

### Xuất hàng, MIS và quản trị

| Method | Đường dẫn | Mục đích |
|---|---|---|
| `POST` | `/api/order/create` | Tạo đơn và phân bổ FEFO |
| `POST` | `/api/order/wave` | Gom đơn vào Wave |
| `POST` | `/api/order/pick` | Xác nhận picking |
| `POST` | `/api/order/pack` | Đóng gói và tạo tracking QR |
| `POST` | `/api/order/handover` | Ghi nhận bàn giao tài xế |
| `POST` | `/api/order/ship` | Xác nhận xuất kho |
| `GET` | `/api/dashboard` | Dữ liệu dashboard và Heatmap |
| `POST` | `/api/mis/weights` | Cập nhật trọng số gợi ý Putaway |
| `POST` | `/api/mis/temp-sim` | Mô phỏng nhiệt độ |
| `POST` | `/api/admin/bin-capacity` | Cập nhật sức chứa ô kệ |
| `POST` | `/api/admin/bin-create` | Tạo ô kệ |
| `POST` | `/api/admin/zone-temp` | Cập nhật dải nhiệt khu vực |
| `POST` | `/api/admin/users` | Tạo/khóa/mở khóa tài khoản theo quyền |
| `POST` | `/api/alerts/ack` | Đánh dấu cảnh báo đã được ghi nhận |
| `GET` | `/api/export` | Xuất báo cáo Excel/PDF |

---

## 12. Công nghệ và thư viện

- **Python:** xử lý nghiệp vụ và khởi chạy ứng dụng.
- **Starlette:** web framework bất đồng bộ và định tuyến API.
- **Uvicorn:** ASGI server.
- **HTML/CSS/JavaScript thuần:** giao diện; không cần Node.js hay bước build frontend.
- **openpyxl:** đọc XLSX nhập ASN và tạo workbook báo cáo.
- **Pillow:** dựng ảnh và PDF.
- **qrcode:** tạo QR.
- **python-multipart:** đọc dữ liệu upload dạng form.

Danh sách phiên bản tối thiểu được giữ trong `requirements.txt`:

| Gói | Phiên bản tối thiểu | Công dụng |
|---|---:|---|
| `starlette` | `0.40.0` | Web framework và định tuyến |
| `uvicorn` | `0.30.0` | ASGI server |
| `openpyxl` | `3.1.0` | Đọc/ghi tệp Excel |
| `pillow` | `10.0.0` | Tạo ảnh và PDF |
| `qrcode` | `7.4.2` | Sinh mã QR |
| `python-multipart` | `0.0.9` | Nhận tệp upload qua biểu mẫu |

Cài các gói bằng `python -m pip install -r requirements.txt`.

---

## 13. Bảo mật, dữ liệu và vận hành

- Session token là token ngẫu nhiên lưu trong bộ nhớ server; phiên bị thu hồi khi đăng xuất và hết hạn sau khoảng 15 phút không hoạt động.
- Mật khẩu được băm bằng PBKDF2-HMAC-SHA256 với salt; mật khẩu demo ban đầu vẫn đơn giản để thuận tiện thử nghiệm.
- Dữ liệu session và dữ liệu nghiệp vụ đều mất khi server dừng.
- Các thay đổi không được ghi xuống database; tải báo cáo là xuất dữ liệu tại thời điểm hiện tại.
- Email/SMS, cảm biến nhiệt độ và kết nối thiết bị kho chưa được tích hợp.
- Chế độ offline của giao diện nhân viên lưu hàng chờ trong trình duyệt; không đồng nghĩa toàn bộ ứng dụng có thể vận hành ngoại tuyến.
- Giao diện và API được thiết kế cho demo cục bộ. Không nên đưa ứng dụng lên mạng công cộng hoặc dùng cho kho thật nếu chưa bổ sung lưu trữ bền vững, cấu hình bảo mật và kiểm thử quyền truy cập.

---

## 14. Khắc phục sự cố

### `python` không được nhận diện

Cài Python 3.10 trở lên và bật tùy chọn thêm Python vào `PATH`, hoặc dùng lệnh `py`/đường dẫn Python tương ứng trên máy.

### Không tìm thấy module như `starlette`, `PIL` hoặc `qrcode`

Đảm bảo đang cài và chạy bằng cùng một Python:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Trên Linux/macOS, kích hoạt `.venv` trước khi cài và chạy.

### Cổng 8000 đang được sử dụng

Chọn cổng khác theo hướng dẫn [Đổi cổng](#64-đổi-cổng), rồi mở đúng địa chỉ mới trong trình duyệt.

### Đăng nhập không thành công

Kiểm tra tên đăng nhập trong bảng tài khoản và dùng mật khẩu demo ban đầu `123456`. Nếu đã đổi mật khẩu trong phiên hiện tại, mật khẩu mới chỉ có hiệu lực đến khi server được khởi động lại.

### Trang không tải được hoặc thiếu giao diện

Khởi chạy lệnh từ thư mục dự án có `app.py`, `templates/` và `static/`; sau đó truy cập đúng cổng server vừa thông báo. Nếu vừa sửa tệp tĩnh, tải lại trang trình duyệt.

---

## 15. Tài liệu đi kèm

Các tệp PDF/PPTX ở thư mục gốc là tài liệu phân tích, sơ đồ và phân công phục vụ dự án. Chúng không phải dependencies và không cần để chạy server.

---

**FrostFlow WMS — bản mô phỏng quản lý kho lạnh chạy cục bộ.**
