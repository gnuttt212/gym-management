# Sơ Đồ Hoạt Động (Activity Diagrams) — Hệ thống Quản lý Phòng tập Gym

Mô tả luồng xử lý nghiệp vụ (workflow) đồng bộ với tài liệu [Use Case & Phân tích Nghiệp vụ](../usecase-diagrams/README.md), bao gồm các nhánh điều kiện, luồng thay thế/ngoại lệ và quy tắc nghiệp vụ (`BR-01` – `BR-11`).

> Cú pháp: Mermaid `flowchart TD` — tương thích GitHub, GitLab và hầu hết trình render Markdown.

## Danh sách sơ đồ

| # | Hoạt động | Use Case liên quan | Mô tả |
|---|-----------|--------------------|-------|
| 1 | [Đăng ký tài khoản khách hàng](#1-đăng-ký-tài-khoản-khách-hàng) | `UC-01` | Tạo hồ sơ định danh cá nhân (bắt buộc Email - `BR-01`) |
| 2 | [Đăng ký gói tập trực tuyến](#2-đăng-ký-gói-tập-trực-tuyến) | `UC-03`, `UC-08`, `UC-16` | Thanh toán online qua Payment Service → kích hoạt Hội viên, gán HLV, xuất hóa đơn & gửi email |
| 3 | [Gia hạn gói tập trực tuyến](#3-gia-hạn-gói-tập-trực-tuyến) | `UC-04`, `UC-16` | Khách hàng/Hội viên gia hạn online, tính thời hạn cộng dồn (`BR-04`) |
| 4 | [Đăng ký & Xác nhận thanh toán tại quầy](#4-đăng-ký--xác-nhận-thanh-toán-tại-quầy) | `UC-05`, `UC-06`, `UC-01`, `UC-08`, `UC-16` | Lễ tân lập yêu cầu thu phí; Thu ngân thu tiền & kích hoạt gói |
| 5 | [Thiết lập kế hoạch tập luyện](#5-thiết-lập-kế-hoạch-tập-luyện) | `UC-10` | HLV lập/cập nhật lịch tập tuân thủ `BR-06`, `BR-07`, `BR-08` |
| 6 | [Quản lí danh mục bài tập](#6-quản-lí-danh-mục-bài-tập) | `UC-13` | Admin thêm, sửa, xóa hẳn hoặc chuyển *Ngừng áp dụng* (`BR-09`) |
| 7 | [Thống kê doanh thu theo tháng](#7-thống-kê-doanh-thu-theo-tháng) | `UC-15`, `UC-15.2` | Admin xem bảng số liệu 12 tháng & biểu đồ cột Chart.js (`BR-10`) |
| 8 | [Quản trị cấu hình & nhân sự](#8-quản-trị-cấu-hình--nhân-sự) | `UC-09`, `UC-12`, `UC-14`, `UC-17` | Admin gán HLV thủ công, đổi giá gói, giới hạn ngày tập & quản lý nhân viên |
| 9 | [Gửi email xác nhận gói tập](#9-gửi-email-xác-nhận-gói-tập) | `UC-16` | Tự động tạo hóa đơn, lưu lịch sử thanh toán & gửi email qua Email Service (`BR-03`) |

---

## 1. Đăng ký tài khoản khách hàng

Khách hàng tự đăng ký hoặc Lễ tân hỗ trợ đăng ký tài khoản định danh trước khi mua gói tập (`BR-01`).

```mermaid
flowchart TD
    A([Bắt đầu]) --> B["Truy cập chức năng Đăng ký tài khoản (UC-01)"]
    B --> C["Hiển thị biểu mẫu thông tin cá nhân"]
    C --> D["Nhập Họ tên, giới tính, năm sinh, SĐT, Email, mật khẩu"]
    D --> E{"Dữ liệu hợp lệ và đủ Email? (BR-01)"}

    E -- Không --> F["Báo lỗi thiếu/sai dữ liệu"]
    F --> C

    E -- Có --> G{"SĐT hoặc Email đã tồn tại?"}
    G -- Có --> H["Báo lỗi tài khoản đã tồn tại"]
    H --> C

    G -- Chưa --> I["Lưu tài khoản định danh với vai trò Khách hàng"]
    I --> J["Thông báo đăng ký tài khoản thành công"]
    J --> K([Kết thúc])

    style I fill:#d4edda,stroke:#155724
    style F fill:#f8d7da,stroke:#721c24
    style H fill:#f8d7da,stroke:#721c24
```

---

## 2. Đăng ký gói tập trực tuyến

Áp dụng nguyên tắc **Thanh toán ngay mới kích hoạt** (`BR-02`, `BR-03`, `BR-04`, `BR-05`). Chỉ khi **Payment Service** phản hồi thành công mới kích hoạt tư cách Hội viên, phân công HLV (`UC-08`) và thực hiện `UC-16`.

```mermaid
flowchart TD
    A([Bắt đầu]) --> B["Khách hàng đã đăng nhập (UC-02) truy cập Đăng ký gói tập"]
    B --> C["Hiển thị danh sách gói tập (1, 3, 6, 12 tháng) kèm giá hiện hành"]
    C --> D{"Khách hàng chọn gói & xác nhận thanh toán?"}

    D -- "Hủy trước khi thanh toán (3a)" --> E["Dừng giao dịch, giữ nguyên vai trò Khách hàng"]
    E --> Z([Kết thúc])

    D -- Xác nhận --> F["Chuyển yêu cầu thanh toán sang Payment Service"]
    F --> G["Khách hàng thao tác trên Payment Service"]
    G --> H{"Kết quả từ Payment Service?"}

    H -- "Thất bại / Hủy (5a)" --> I["Ghi nhận giao dịch thất bại, không tạo hóa đơn, không kích hoạt"]
    I --> J["Thông báo để khách hàng thử lại"]
    J --> Z

    H -- Thành công --> K["Kích hoạt tư cách Hội viên (BR-02)<br>Tính start_date & end_date (BR-04)"]
    K --> L{"UC-08: Có HLV khả dụng? (BR-05)"}
    L -- Có --> M["Tự động gán HLV ít hội viên hoạt động nhất"]
    L -- "Chưa có (7a)" --> N["Ghi nhận trạng thái chờ Admin gán thủ công (UC-09)"]

    M --> O["UC-16: Xuất hóa đơn đã thanh toán, lưu lịch sử & gửi email (BR-03)"]
    N --> O
    O --> P["Thông báo đăng ký gói tập thành công"]
    P --> Z

    style K fill:#d4edda,stroke:#155724
    style M fill:#fff3cd,stroke:#856404
    style O fill:#cce5ff,stroke:#004085
    style I fill:#f8d7da,stroke:#721c24
```

---

## 3. Gia hạn gói tập trực tuyến

Khách hàng (gói đã hết hạn) hoặc Hội viên (gói còn hạn) mua tiếp gói tập qua Payment Service (`UC-04`, `BR-04`).

```mermaid
flowchart TD
    A([Bắt đầu]) --> B["Khách hàng/Hội viên truy cập Gia hạn gói tập"]
    B --> C["Hiển thị trạng thái gói hiện tại & bảng giá các gói tập"]
    C --> D{"Chọn gói & xác nhận thanh toán?"}

    D -- Hủy --> E["Dừng giao dịch, giữ nguyên trạng thái gói hiện tại"]
    E --> Z([Kết thúc])

    D -- Xác nhận --> F["Gửi yêu cầu thanh toán sang Payment Service"]
    F --> G{"Payment Service phản hồi Thành công?"}

    G -- Thất bại / Hủy --> H["Không tạo hóa đơn, giữ nguyên thời hạn cũ"]
    H --> Z

    G -- Thành công --> I{"Gói hiện tại còn hạn? (BR-04)"}
    I -- Còn hạn --> J["Cộng dồn thời hạn mới nối tiếp ngày hết hạn hiện tại"]
    I -- Đã hết hạn --> K["Tính thời hạn mới từ ngày thanh toán thành công"]

    J --> L["Kích hoạt/duy trì tư cách Hội viên (BR-02)"]
    K --> L
    L --> M["UC-16: Tạo hóa đơn đã thanh toán, lưu lịch sử & gửi email (BR-03)"]
    M --> Z

    style J fill:#fff3cd,stroke:#856404
    style K fill:#fff3cd,stroke:#856404
    style M fill:#cce5ff,stroke:#004085
    style H fill:#f8d7da,stroke:#721c24
```

---

## 4. Đăng ký & Xác nhận thanh toán tại quầy

Tách biệt nghiệp vụ tiếp nhận của **Lễ tân** (`UC-05`) và thu tiền/xác nhận của **Thu ngân** (`UC-06`).

```mermaid
flowchart TD
    A([Bắt đầu]) --> B["Lễ tân tra cứu tài khoản khách hàng tại quầy (UC-05)"]
    B --> C{"Khách hàng đã có tài khoản?"}

    C -- "Chưa có (<<extend>> UC-01)" --> D["Lễ tân tạo tài khoản khách hàng (bắt buộc Email - BR-01)"]
    D --> E["Chọn gói tập (mua mới/gia hạn) & tạo yêu cầu thu phí"]
    C -- Đã có --> E

    E --> F["Chuyển yêu cầu thu phí sang Thu ngân"]
    F --> G["Thu ngân kiểm tra yêu cầu & thu tiền mặt/chuyển khoản (UC-06)"]
    G --> H{"Thu ngân xác nhận thanh toán thành công?"}

    H -- Hủy / Chưa thu được --> I["Giữ trạng thái chưa thanh toán, không kích hoạt gói"]
    I --> Z([Kết thúc])

    H -- Xác nhận thành công --> J["Kích hoạt/gia hạn gói tập theo BR-02, BR-04"]
    J --> K{"Hội viên đã được gán HLV? (<<extend>> UC-08)"}
    K -- Chưa có --> L["Tự động gán HLV ít hội viên hoạt động nhất (BR-05)"]
    K -- Đã có --> M["UC-16: Xuất hóa đơn, lưu lịch sử thanh toán & gửi email (BR-03)"]
    L --> M
    M --> N["Thông báo hoàn tất thanh toán tại quầy"]
    N --> Z

    style J fill:#d4edda,stroke:#155724
    style L fill:#fff3cd,stroke:#856404
    style M fill:#cce5ff,stroke:#004085
```

---

## 5. Thiết lập kế hoạch tập luyện

Huấn luyện viên lập hoặc cập nhật kế hoạch tập luyện cho hội viên thuộc danh sách phụ trách và có gói tập còn hạn (`UC-10`, `BR-06`, `BR-07`, `BR-08`).

```mermaid
flowchart TD
    A([Bắt đầu]) --> B["HLV chọn Hội viên trong danh sách phụ trách (BR-06)"]
    B --> C{"Gói tập của hội viên còn hạn?"}

    C -- "Đã hết hạn (1a)" --> D["Từ chối thao tác, thông báo gói tập đã hết hạn"]
    D --> Z([Kết thúc])

    C -- Còn hạn --> E["Tải danh mục bài tập đang áp dụng (BR-09)<br>& giới hạn ngày tập/tuần hiện hành (BR-07)"]
    E --> F["HLV nhập bài tập, số hiệp, số lần/hiệp, các ngày tập trong tuần"]
    F --> G["Nhấn Lưu kế hoạch tập luyện"]

    G --> H{"Số hiệp > 0, Số lần > 0 và không trùng bài tập trong cùng ngày? (BR-08)"}
    H -- "Không hợp lệ (5b)" --> I["Báo lỗi chi tiết tại dòng vi phạm & yêu cầu nhập lại"]
    I --> F

    H -- Hợp lệ --> J["Đếm tổng số ngày trong tuần duy nhất (không trùng lặp)"]
    J --> K{"Tổng số ngày <= mức tối đa? (BR-07)"}

    K -- "Vượt quá (5a)" --> L["Chặn lưu, cảnh báo số ngày tối đa cho phép"]
    L --> F

    K -- Đạt yêu cầu --> M{"Hội viên đã có kế hoạch đang áp dụng? (BR-06)"}
    M -- Có --> N["Chuyển kế hoạch cũ sang trạng thái Lịch sử"]
    N --> O["Lưu kế hoạch mới làm bản Đang áp dụng"]
    M -- Chưa --> O
    O --> P["Thông báo lưu thành công (hiển thị cho Hội viên - UC-11)"]
    P --> Z

    style K fill:#fff3cd,stroke:#856404
    style O fill:#d4edda,stroke:#155724
    style I fill:#f8d7da,stroke:#721c24
    style L fill:#f8d7da,stroke:#721c24
```

---

## 6. Quản lí danh mục bài tập

Quản trị viên thêm mới, chỉnh sửa hoặc xóa bài tập tuân thủ `BR-09` (`UC-13`).

```mermaid
flowchart TD
    A([Bắt đầu]) --> B["Admin truy cập Quản lí danh mục bài tập (UC-13)"]
    B --> C["Hiển thị danh sách bài tập kèm mô tả & trạng thái<br>(Đang áp dụng / Ngừng áp dụng)"]
    C --> D{"Chọn thao tác cập nhật?"}

    D -- Thêm mới / Chỉnh sửa --> E["Nhập tên bài tập, nhóm cơ/mô tả & nhấn Lưu"]
    E --> F{"Tên bài tập khác rỗng & không trùng lặp?"}
    F -- "Không hợp lệ (4a)" --> G["Báo lỗi dữ liệu & yêu cầu nhập lại"]
    G --> E
    F -- Hợp lệ --> H["Lưu bài tập mới / cập nhật thông tin"]
    H --> I["Cập nhật danh sách & thông báo thành công"]
    I --> C

    D -- Xóa bài tập --> J["Chọn bài tập cần xóa & mở hộp thoại xác nhận"]
    J --> K{"Admin xác nhận xóa?"}
    K -- "Hủy (5a)" --> C
    K -- Xác nhận --> L{"Bài tập đã từng dùng trong kế hoạch tập nào chưa? (BR-09)"}
    L -- Chưa từng dùng --> M["Xóa hẳn bài tập khỏi cơ sở dữ liệu"]
    L -- Đã từng dùng --> N["Chuyển trạng thái sang Ngừng áp dụng<br>(ẩn khỏi lịch mới, giữ nguyên lịch cũ)"]
    M --> I
    N --> I

    D -- Thoát --> Z([Kết thúc])

    style L fill:#fff3cd,stroke:#856404
    style H fill:#d4edda,stroke:#155724
    style G fill:#f8d7da,stroke:#721c24
```

---

## 7. Thống kê doanh thu theo tháng

Quản trị viên xem báo cáo doanh thu theo tháng của năm được chọn (`UC-15.2`, `BR-10`).

```mermaid
flowchart TD
    A([Bắt đầu]) --> B["Admin truy cập Xem báo cáo thống kê -> Doanh thu theo tháng"]
    B --> C{"Đã chọn năm cụ thể?"}
    C -- "Chưa (1a)" --> D["Mặc định lấy năm hiện tại"]
    C -- Đã chọn --> E["Lấy năm được chọn"]

    D --> F["Truy vấn hóa đơn trạng thái Đã thanh toán trong năm<br>(cả trực tuyến & tại quầy)"]
    E --> F

    F --> G{"Truy vấn CSDL thành công?"}
    G -- "Lỗi truy vấn (2b)" --> H["Hiển thị thông báo lỗi & nút tải lại báo cáo"]
    H --> Z([Kết thúc])

    G -- Thành công --> I["Gom nhóm từ T1 đến T12, gán 0 cho tháng chưa có giao dịch<br>& tính tổng doanh thu cả năm"]
    I --> J{"Năm có hóa đơn thanh toán nào không?"}
    J -- "Không có (2a)" --> K["Chuẩn bị thông báo 'Chưa có dữ liệu doanh thu trong năm đã chọn'"]
    J -- Có --> L["Trả dữ liệu thống kê 12 tháng về giao diện"]
    K --> L

    L --> M["Hiển thị bảng số liệu chi tiết 12 tháng & tổng doanh thu cả năm"]
    M --> N{"Thư viện Chart.js tải & khởi tạo thành công?"}
    N -- "Lỗi Chart.js (5a)" --> O["Giữ đầy đủ bảng số liệu 12 tháng & báo không thể vẽ biểu đồ"]
    N -- Thành công --> P["Vẽ biểu đồ cột trực quan doanh thu 12 tháng"]

    O --> Z
    P --> Z

    style I fill:#cce5ff,stroke:#004085
    style P fill:#d4edda,stroke:#155724
    style H fill:#f8d7da,stroke:#721c24
    style O fill:#f8d7da,stroke:#721c24
```

---

## 8. Quản trị cấu hình & nhân sự

Tổng hợp các thao tác quản trị hệ thống của Quản trị viên (`UC-09`, `UC-12`, `UC-14`, `UC-17`).

```mermaid
flowchart TD
    A([Bắt đầu]) --> B["Admin chọn chức năng quản trị"]
    B --> C{"Chức năng nào?"}

    C -- "UC-09: Phân công HLV thủ công" --> D["Chọn Hội viên & chỉ định/điều chuyển HLV mới (BR-05)"]
    D --> E["Cập nhật phân công HLV"]
    E --> Z([Kết thúc])

    C -- "UC-12: Quản lí giá gói tập" --> F["Chọn gói (1/3/6/12 tháng) & nhập đơn giá > 0"]
    F --> G["Lưu giá mới (BR-09: không ảnh hưởng hóa đơn đã thanh toán)"]
    G --> Z

    C -- "UC-14: Giới hạn ngày tập" --> H["Nhập số ngày tập tối đa/tuần (1..7)"]
    H --> I["Lưu quy định mới (BR-07: không hồi tố kế hoạch đã lưu)"]
    I --> Z

    C -- "UC-17: Quản lý tài khoản nhân viên" --> J["Tạo mới / cập nhật / gán vai trò / khóa-mở khóa tài khoản (BR-11)"]
    J --> K["Lưu thay đổi (tài khoản khóa không đăng nhập được, giữ lịch sử)"]
    K --> Z

    style G fill:#fff3cd,stroke:#856404
    style I fill:#fff3cd,stroke:#856404
    style K fill:#fff3cd,stroke:#856404
```

---

## 9. Gửi email xác nhận gói tập

Hành vi `<<include>>` bắt buộc ngay sau khi giao dịch thanh toán thành công ở `UC-03`, `UC-04` và `UC-06` (`UC-16`, `BR-03`).

```mermaid
flowchart TD
    A([Bắt đầu]) --> B["Nhận thông tin giao dịch thanh toán thành công"]
    B --> C["Tự động tạo hóa đơn với trạng thái Đã thanh toán"]
    C --> D["Lưu lịch sử thanh toán của Hội viên"]
    D --> E["Tổng hợp nội dung xác nhận (gói tập, thời hạn, hóa đơn)"]
    E --> F["Gọi Email Service gửi email đến địa chỉ Email hội viên"]
    F --> G{"Email Service gửi thành công?"}
    G -- Có --> H["Ghi nhận trạng thái gửi email thành công"]
    G -- Thất bại --> I["Ghi log lỗi gửi email để xử lý/gửi lại sau"]
    H --> Z([Kết thúc])
    I --> Z

    style C fill:#d4edda,stroke:#155724
    style F fill:#cce5ff,stroke:#004085
    style I fill:#f8d7da,stroke:#721c24
```

---

## Ký hiệu

| Hình dạng / Màu | Ý nghĩa |
|---|---|
| `([...])` | Bắt đầu / Kết thúc |
| `[...]` | Hành động (Action) |
| `{...}` | Quyết định (Decision) |
| Màu vàng | Quy tắc nghiệp vụ (`BR-01` – `BR-11`) |
| Màu xanh lá | Thực thi / Thành công |
| Màu xanh dương | Xử lý tổng hợp / Hóa đơn / Email Service |
| Màu đỏ nhạt | Nhánh lỗi / Từ chối / Ngoại lệ |
