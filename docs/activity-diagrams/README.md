# Sơ Đồ Hoạt Động (Activity Diagrams) — Hệ thống quản lý phòng Gym

Mô tả luồng xử lý nghiệp vụ (workflow) cho từng chức năng chính, bao gồm các nhánh điều kiện, xử lý lỗi và quy tắc nghiệp vụ (BR).

> Cú pháp: Mermaid `flowchart TD` — tương thích GitHub, GitLab, và hầu hết trình render Markdown.

## Danh sách sơ đồ

| # | Hoạt động | Mô tả |
|---|-----------|-------|
| 1 | [Đăng ký hội viên trực tuyến](#1-đăng-ký-hội-viên-trực-tuyến) | Luồng đăng ký từ form → validation → transaction → email |
| 2 | [Đăng ký hội viên tại quầy](#2-đăng-ký-hội-viên-tại-quầy) | Lễ tân thực hiện đăng ký cho khách tại quầy |
| 3 | [Gia hạn gói tập](#3-gia-hạn-gói-tập) | Xử lý gia hạn với logic ngày bắt đầu thông minh |
| 4 | [Xác nhận thanh toán](#4-xác-nhận-thanh-toán) | Thu ngân xác nhận thanh toán hóa đơn |
| 5 | [Lập kế hoạch tập luyện](#5-lập-kế-hoạch-tập-luyện) | HLV tạo kế hoạch với kiểm tra BR3, BR4 |
| 6 | [Xem báo cáo thống kê](#6-xem-báo-cáo-thống-kê) | Admin xem dashboard và biểu đồ |
| 7 | [Quản lý cài đặt hệ thống](#7-quản-lý-cài-đặt-hệ-thống) | Admin thay đổi giá gói và giới hạn ngày tập |
| 8 | [Gửi email bất đồng bộ](#8-gửi-email-bất-đồng-bộ) | Luồng xử lý email với retry (BR5) |

---

## 1. Đăng ký hội viên trực tuyến

Khách tự đăng ký qua trang web. Hệ thống tạo User + Member + Subscription + Invoice trong một giao dịch duy nhất.

```mermaid
flowchart TD
    A([Bắt đầu]) --> B[Khách truy cập /auth/register]
    B --> C[Hiển thị form đăng ký<br>+ danh sách gói tập]
    C --> D[Khách nhập thông tin:<br>Họ tên, SĐT, email, mật khẩu, gói tập]
    D --> E{Validate dữ liệu<br>bằng Schema}
    
    E -- Không hợp lệ --> F[Hiển thị lỗi validation]
    F --> C
    
    E -- Hợp lệ --> G{SĐT đã tồn tại<br>trong hệ thống?}
    G -- Có --> H[Hiển thị lỗi:<br>SĐT đã có tài khoản]
    H --> C
    
    G -- Chưa --> I{Gói tập hợp lệ<br>và đang hoạt động?}
    I -- Không --> J[Hiển thị lỗi:<br>Gói tập không hợp lệ]
    J --> C
    
    I -- Có --> K["🔒 BEGIN TRANSACTION"]
    K --> L[1. Tạo User<br>username=SĐT, role=MEMBER]
    L --> M[2. Tạo Member<br>họ tên, giới tính, năm sinh]
    M --> N["3. Tạo Subscription<br>BR1: end_date = start + duration"]
    N --> O["4. Tạo Invoice<br>BR2: price_snapshot = giá hiện tại"]
    O --> P[COMMIT]
    P --> Q{"Hội viên<br>có email?"}
    
    Q -- Có --> R["Gửi email xác nhận<br>(bất đồng bộ - BR5)"]
    R --> S[Redirect → /auth/login<br>Đăng ký thành công!]
    Q -- Không --> S
    
    S --> T([Kết thúc])

    style K fill:#ffeeba,stroke:#856404
    style P fill:#d4edda,stroke:#155724
    style R fill:#cce5ff,stroke:#004085
```

---

## 2. Đăng ký hội viên tại quầy

Lễ tân nhập thông tin khách. Hội viên tại quầy không có User account (user_id=NULL) — chỉ tạo Member.

```mermaid
flowchart TD
    A([Bắt đầu]) --> B["Lễ tân truy cập<br>/subscriptions/register"]
    B --> C["Hiển thị form + gói tập"]
    C --> D["Lễ tân nhập:<br>Họ tên, giới tính, năm sinh,<br>SĐT, email, chọn gói"]
    D --> E{"Validate dữ liệu"}
    
    E -- Không hợp lệ --> F["Hiển thị lỗi"]
    F --> C
    
    E -- Hợp lệ --> G{"SĐT đã đăng ký<br>cho hội viên khác?"}
    G -- Có --> H["Lỗi: SĐT trùng"]
    H --> C
    
    G -- Chưa --> I["🔒 BEGIN TRANSACTION"]
    I --> J["1. Tạo Member<br>(user_id = NULL)"]
    J --> K["2. Tạo Subscription<br>BR1: tính end_date"]
    K --> L["3. Tạo Invoice<br>BR2: lưu price_snapshot"]
    L --> M["COMMIT"]
    
    M --> N{"Có email?"}
    N -- Có --> O["Gửi email xác nhận<br>(BR5: bất đồng bộ)"]
    O --> P["Redirect → chi tiết hội viên"]
    N -- Không --> P
    
    P --> Q([Kết thúc])

    style I fill:#ffeeba,stroke:#856404
    style M fill:#d4edda,stroke:#155724
```

---

## 3. Gia hạn gói tập

Lễ tân gia hạn gói tập. Ngày bắt đầu phụ thuộc vào trạng thái gói hiện tại.

```mermaid
flowchart TD
    A([Bắt đầu]) --> B["Lễ tân chọn hội viên cần gia hạn"]
    B --> C["GET /subscriptions/renew/{member_id}"]
    C --> D{"Hội viên<br>tồn tại?"}
    
    D -- Không --> E["Lỗi: Không tìm thấy"]
    E --> F["Redirect → danh sách"]
    
    D -- Có --> G["Hiển thị form gia hạn<br>+ danh sách gói tập"]
    G --> H["Lễ tân chọn gói tập mới"]
    H --> I{"Gói tập hợp lệ?"}
    
    I -- Không --> J["Lỗi: Gói không tồn tại"]
    J --> G
    
    I -- Có --> K["Kiểm tra gói tập hiện tại"]
    K --> L{"Gói hiện tại<br>còn hạn?"}
    
    L -- Còn hạn --> M["start_date = end_date cũ + 1 ngày<br>(nối tiếp)"]
    L -- Hết hạn / Chưa có --> N["start_date = hôm nay"]
    
    M --> O["BR1: end_date = start_date + duration"]
    N --> O
    
    O --> P["Tạo Subscription mới"]
    P --> Q["Tạo Invoice<br>BR2: price_snapshot"]
    Q --> R["COMMIT"]
    
    R --> S{"Có email?"}
    S -- Có --> T["Gửi email xác nhận"]
    T --> U["Redirect → chi tiết hội viên"]
    S -- Không --> U
    
    U --> V([Kết thúc])

    style O fill:#fff3cd,stroke:#856404
```

---

## 4. Xác nhận thanh toán

Thu ngân duyệt danh sách hóa đơn chưa thanh toán và xác nhận thanh toán.

```mermaid
flowchart TD
    A([Bắt đầu]) --> B["Thu ngân truy cập<br>/billing?status=UNPAID"]
    B --> C["Hiển thị danh sách<br>hóa đơn chưa thanh toán"]
    C --> D["Chọn hóa đơn cần thanh toán"]
    D --> E["Xem chi tiết hóa đơn<br>(hội viên, gói tập, giá)"]
    
    E --> F["Thu ngân chọn phương thức<br>và xác nhận thanh toán"]
    F --> G{"Hóa đơn đã<br>thanh toán rồi?"}
    
    G -- Có --> H["Lỗi: Đã thanh toán"]
    H --> C
    
    G -- Chưa --> I{"Phương thức<br>hợp lệ?"}
    I -- "Không (khác CASH/TRANSFER)" --> J["Lỗi: Phương thức<br>không hợp lệ"]
    J --> E
    
    I -- "CASH hoặc TRANSFER" --> K["Cập nhật Invoice:<br>status = PAID<br>payment_method<br>paid_at = now<br>cashier_id"]
    K --> L["COMMIT"]
    L --> M["Redirect → chi tiết hóa đơn<br>Thanh toán thành công!"]
    
    M --> N([Kết thúc])

    style K fill:#d4edda,stroke:#155724
```

---

## 5. Lập kế hoạch tập luyện

HLV tạo kế hoạch tập cho hội viên được gán. Phải tuân thủ BR3 (giới hạn ngày tập/tuần) và BR4 (mỗi hội viên tối đa 1 HLV).

```mermaid
flowchart TD
    A([Bắt đầu]) --> B["HLV truy cập /training/plans"]
    B --> C["Hiển thị:<br>- Danh sách kế hoạch đã tạo<br>- Hội viên được gán"]
    C --> D["HLV chọn hội viên<br>để tạo kế hoạch"]
    
    D --> E{"Hội viên được gán<br>cho HLV này?<br>(BR4)"}
    E -- Không --> F["Lỗi: Không có quyền"]
    F --> C
    
    E -- Có --> G["Hiển thị form tạo kế hoạch<br>+ danh mục bài tập + max_days"]
    G --> H["HLV nhập:<br>Bài tập, số hiệp, số lần/hiệp,<br>ngày tập trong tuần"]
    
    H --> I{"Có ít nhất<br>1 bài tập?"}
    I -- Không --> J["Lỗi: Phải có ≥ 1 bài tập"]
    J --> G
    
    I -- Có --> K["Validate từng bài tập"]
    K --> L{"Bài tập tồn tại<br>& đang active?"}
    L -- Không --> M["Lỗi: Bài tập không hợp lệ"]
    M --> G
    
    L -- Có --> N{"Số hiệp: 1-20?<br>Số lần: 1-100?"}
    N -- Không --> O["Lỗi: Giá trị không hợp lệ"]
    O --> G
    
    N -- Có --> P["Thu thập tất cả<br>ngày tập (distinct)"]
    P --> Q{"Tổng ngày tập<br>≤ max_days_per_week?<br>(BR3)"}
    
    Q -- Vượt quá --> R["Lỗi: Vượt giới hạn<br>ngày tập/tuần"]
    R --> G
    
    Q -- Hợp lệ --> S["INSERT WorkoutPlan"]
    S --> T["INSERT WorkoutPlanItems<br>(tất cả bài tập)"]
    T --> U["COMMIT"]
    
    U --> V["Redirect → chi tiết kế hoạch<br>Tạo thành công!"]
    V --> W([Kết thúc])

    style Q fill:#fff3cd,stroke:#856404
    style U fill:#d4edda,stroke:#155724
```

---

## 6. Xem báo cáo thống kê

Admin truy cập dashboard. Trang render HTML trước, sau đó Chart.js gọi API JSON để tải dữ liệu biểu đồ.

```mermaid
flowchart TD
    A([Bắt đầu]) --> B["Admin truy cập /reports"]
    B --> C{"Có quyền ADMIN?"}
    
    C -- Không --> D["403 Forbidden"]
    D --> E([Kết thúc])
    
    C -- Có --> F["Truy vấn tổng quan:<br>- Tổng hội viên<br>- Hội viên đang hoạt động<br>- Tổng doanh thu"]
    F --> G["Render dashboard HTML"]
    G --> H["Trình duyệt tải trang"]
    
    H --> I["Chart.js gọi API"]
    I --> J["GET /reports/registrations.json<br>?year=2026"]
    J --> K["Truy vấn: COUNT hội viên<br>GROUP BY tháng"]
    K --> L["Trả về JSON data"]
    
    I --> M["GET /reports/revenue.json<br>?year=2026"]
    M --> N["Truy vấn: SUM doanh thu<br>WHERE PAID, GROUP BY tháng"]
    N --> O["Trả về JSON data"]
    
    L --> P["Render biểu đồ<br>đăng ký theo tháng"]
    O --> Q["Render biểu đồ<br>doanh thu theo tháng"]
    
    P --> R["Hiển thị dashboard hoàn chỉnh"]
    Q --> R
    R --> E

    style F fill:#cce5ff,stroke:#004085
    style P fill:#d4edda,stroke:#155724
    style Q fill:#d4edda,stroke:#155724
```

---

## 7. Quản lý cài đặt hệ thống

Admin thay đổi giá gói tập và giới hạn số ngày tập tối đa/tuần.

```mermaid
flowchart TD
    A([Bắt đầu]) --> B["Admin truy cập /settings"]
    B --> C["Hiển thị:<br>- Danh sách gói tập + giá<br>- Giới hạn ngày tập/tuần"]
    
    C --> D{"Admin muốn<br>thay đổi gì?"}
    
    D -- Giá gói tập --> E["Nhập giá mới cho gói"]
    E --> F{"Giá > 0?"}
    F -- Không --> G["Lỗi: Giá không hợp lệ"]
    G --> C
    F -- Có --> H["UPDATE plan SET price"]
    H --> I["COMMIT"]
    I --> J["BR2: Hóa đơn cũ giữ nguyên<br>price_snapshot không đổi"]
    J --> C
    
    D -- Giới hạn ngày tập --> K["Nhập max_days_per_week"]
    K --> L{"Giá trị 1-7?"}
    L -- Không --> M["Lỗi: Giá trị không hợp lệ"]
    M --> C
    L -- Có --> N["UPDATE settings SET value"]
    N --> O["COMMIT"]
    O --> P["BR3: Áp dụng cho kế hoạch<br>tạo/sửa sau này"]
    P --> C
    
    D -- Bật/tắt gói tập --> Q["Toggle is_active"]
    Q --> R["COMMIT"]
    R --> C
    
    D -- Hoàn thành --> S([Kết thúc])

    style J fill:#fff3cd,stroke:#856404
    style P fill:#fff3cd,stroke:#856404
```

---

## 8. Gửi email bất đồng bộ

Luồng xử lý gửi email xác nhận (BR5). Email được gửi trong background thread, lỗi gửi email không ảnh hưởng đến giao dịch chính.

```mermaid
flowchart TD
    A([Bắt đầu]) --> B["Service gọi<br>send_registration_email()"]
    B --> C["Tạo email_log<br>status = PENDING"]
    C --> D["Flush để lấy log_id"]
    D --> E["Tạo background thread"]
    E --> F["Return ngay cho caller<br>(không block request)"]
    
    F --> G["Background Thread"]
    G --> H["Mở app context mới"]
    H --> I["Gọi SMTP server<br>gửi email"]
    
    I --> J{"Gửi thành công?"}
    J -- Có --> K["UPDATE email_log<br>status = SENT"]
    K --> L["Ghi log: Email SENT"]
    
    J -- Không --> M["UPDATE email_log<br>status = FAILED"]
    M --> N["Ghi log: Email FAILED"]
    N --> O["BR5: Đăng ký KHÔNG bị hủy<br>Email có thể retry sau"]
    
    L --> P([Kết thúc])
    O --> P

    style E fill:#cce5ff,stroke:#004085
    style F fill:#d4edda,stroke:#155724
    style O fill:#f8d7da,stroke:#721c24
```

---

## Ký hiệu

| Hình dạng | Ý nghĩa |
|-----------|---------|
| `([...])` | Bắt đầu / Kết thúc |
| `[...]` | Hành động (action) |
| `{...}` | Quyết định (decision) |
| Màu vàng | Quy tắc nghiệp vụ (BR) |
| Màu xanh lá | Thành công / Commit |
| Màu xanh dương | Xử lý bất đồng bộ |
| Màu đỏ nhạt | Xử lý lỗi |

**Lưu ý:** Các sơ đồ hoạt động tập trung vào luồng nghiệp vụ (business flow), không đi sâu vào kiến trúc kỹ thuật. Quy tắc nghiệp vụ (BR1–BR5) được đánh dấu rõ tại các bước liên quan.
