# Sơ Đồ Tuần Tự (Sequence Diagrams) — Hệ thống quản lý phòng Gym

Mô tả chi tiết tương tác giữa các đối tượng (Actor, Route, Service, Repository, Database, SMTP) theo thời gian cho từng Use Case chính.

> Cú pháp: Mermaid `sequenceDiagram` — tương thích GitHub, GitLab, và hầu hết trình render Markdown.

## Danh sách sơ đồ

| # | Use Case | Actor | Mô tả |
|---|----------|-------|-------|
| 1 | [Đăng ký hội viên trực tuyến](#1-đăng-ký-hội-viên-trực-tuyến) | Khách | Tự đăng ký qua web → tạo User + Member + Subscription + Invoice |
| 2 | [Đăng ký hội viên tại quầy](#2-đăng-ký-hội-viên-tại-quầy) | Lễ tân | Lễ tân nhập thông tin → tạo Member + Subscription + Invoice |
| 3 | [Gia hạn gói tập](#3-gia-hạn-gói-tập) | Lễ tân | Gia hạn cho hội viên hiện tại → Subscription + Invoice mới |
| 4 | [Xác nhận thanh toán](#4-xác-nhận-thanh-toán) | Thu ngân | Thu ngân xác nhận thanh toán cho hóa đơn UNPAID |
| 5 | [Lập kế hoạch tập luyện](#5-lập-kế-hoạch-tập-luyện) | HLV | HLV tạo kế hoạch tập cho hội viên được gán |
| 6 | [Xem báo cáo thống kê](#6-xem-báo-cáo-thống-kê) | Quản trị viên | Admin xem dashboard báo cáo với biểu đồ Chart.js |
| 7 | [Thay đổi giá gói tập](#7-thay-đổi-giá-gói-tập) | Quản trị viên | Admin cập nhật giá gói tập |

---

## 1. Đăng ký hội viên trực tuyến

Khách truy cập trang đăng ký, điền form, hệ thống tạo tài khoản + hồ sơ hội viên + đăng ký gói tập + hóa đơn trong một giao dịch. Email xác nhận được gửi bất đồng bộ (BR5).

```mermaid
sequenceDiagram
    actor Khách
    participant Route as AuthRoute<br>/auth/register
    participant Schema as RegistrationSchema
    participant AuthSvc as AuthService
    participant MemSvc as MemberService
    participant SubSvc as SubscriptionService
    participant BillSvc as BillingService
    participant NotiSvc as NotificationService
    participant DB as Database
    participant SMTP as SMTP Server

    Khách->>Route: POST /auth/register<br>(họ tên, SĐT, email, mật khẩu, gói tập)
    Route->>Schema: validate(data)
    
    alt Dữ liệu không hợp lệ
        Schema-->>Route: ValidationError
        Route-->>Khách: Hiển thị lỗi validation
    end

    Schema-->>Route: validated data
    Route->>SubSvc: get_plan_by_id(plan_id)
    SubSvc->>DB: SELECT plan
    DB-->>SubSvc: MembershipPlan
    SubSvc-->>Route: plan

    Route->>DB: Kiểm tra SĐT trùng (User)
    
    Note over Route,DB: BEGIN TRANSACTION

    Route->>DB: INSERT User (username=SĐT, role=MEMBER)
    DB-->>Route: user.id

    Route->>MemSvc: create_member(data)
    MemSvc->>DB: Kiểm tra SĐT trùng (Member)
    MemSvc->>DB: INSERT Member
    DB-->>MemSvc: member.id
    MemSvc-->>Route: member

    Route->>SubSvc: create_subscription(member_id, plan_id)
    Note right of SubSvc: BR1: end_date = start_date + duration
    SubSvc->>DB: INSERT Subscription
    DB-->>SubSvc: subscription
    SubSvc-->>Route: subscription

    Route->>BillSvc: create_invoice(subscription_id, price_snapshot)
    Note right of BillSvc: BR2: Lưu giá tại thời điểm lập
    BillSvc->>DB: INSERT Invoice (status=UNPAID)
    BillSvc-->>Route: invoice

    Route->>DB: COMMIT
    
    Note over Route,DB: END TRANSACTION

    opt Hội viên có email
        Route->>NotiSvc: send_registration_email(...)
        NotiSvc->>DB: INSERT email_log (PENDING)
        Note right of NotiSvc: BR5: Gửi bất đồng bộ (Thread)
        NotiSvc-->>Route: return ngay
        NotiSvc-)SMTP: Gửi email (background thread)
        alt Gửi thành công
            NotiSvc->>DB: UPDATE email_log → SENT
        else Gửi thất bại
            NotiSvc->>DB: UPDATE email_log → FAILED
            Note right of NotiSvc: BR5: Không hủy đăng ký
        end
    end

    Route-->>Khách: Redirect → /auth/login<br>"Đăng ký thành công!"
```

---

## 2. Đăng ký hội viên tại quầy

Lễ tân nhập thông tin hội viên, chọn gói tập. Hệ thống tạo Member (không có User account) + Subscription + Invoice. Email xác nhận được gửi nếu có địa chỉ email.

```mermaid
sequenceDiagram
    actor Lễ_tân as Lễ tân
    participant Route as SubRoute<br>/subscriptions/register
    participant Schema as WalkInSchema
    participant MemSvc as MemberService
    participant SubSvc as SubscriptionService
    participant BillSvc as BillingService
    participant NotiSvc as NotificationService
    participant DB as Database
    participant SMTP as SMTP Server

    Lễ_tân->>Route: GET /subscriptions/register
    Route->>SubSvc: get_plans()
    SubSvc->>DB: SELECT plans (active)
    DB-->>SubSvc: danh sách gói tập
    SubSvc-->>Route: plans
    Route-->>Lễ_tân: Hiển thị form đăng ký

    Lễ_tân->>Route: POST /subscriptions/register<br>(họ tên, giới tính, năm sinh, SĐT, email, gói)
    Route->>Schema: validate(data)
    Schema-->>Route: validated data

    Route->>SubSvc: get_plan_by_id(plan_id)
    SubSvc-->>Route: plan

    Note over Route,DB: BEGIN TRANSACTION

    Route->>MemSvc: create_member(data)
    MemSvc->>DB: Kiểm tra SĐT trùng
    MemSvc->>DB: INSERT Member (user_id=NULL)
    DB-->>MemSvc: member
    MemSvc-->>Route: member

    Route->>SubSvc: create_subscription(member_id, plan_id)
    SubSvc->>DB: INSERT Subscription
    SubSvc-->>Route: subscription

    Route->>BillSvc: create_invoice(subscription_id, price_snapshot)
    BillSvc->>DB: INSERT Invoice (UNPAID)
    BillSvc-->>Route: invoice

    Route->>DB: COMMIT

    Note over Route,DB: END TRANSACTION

    opt Hội viên có email
        Route->>NotiSvc: send_registration_email(...)
        NotiSvc->>DB: INSERT email_log (PENDING)
        NotiSvc-)SMTP: Gửi email (background thread)
    end

    Route-->>Lễ_tân: Redirect → chi tiết hội viên<br>"Đăng ký thành công!"
```

---

## 3. Gia hạn gói tập

Lễ tân gia hạn gói tập cho hội viên hiện tại. Nếu gói hiện tại còn hạn, ngày bắt đầu mới = ngày hết hạn cũ + 1; ngược lại bắt đầu từ hôm nay.

```mermaid
sequenceDiagram
    actor Lễ_tân as Lễ tân
    participant Route as SubRoute<br>/subscriptions/renew
    participant MemSvc as MemberService
    participant SubSvc as SubscriptionService
    participant BillSvc as BillingService
    participant NotiSvc as NotificationService
    participant DB as Database

    Lễ_tân->>Route: GET /subscriptions/renew/{member_id}
    Route->>MemSvc: get_member_by_id(member_id)
    MemSvc-->>Route: member
    Route->>SubSvc: get_plans()
    SubSvc-->>Route: plans
    Route-->>Lễ_tân: Hiển thị form gia hạn

    Lễ_tân->>Route: POST (plan_id)
    Route->>SubSvc: get_plan_by_id(plan_id)
    SubSvc-->>Route: plan

    Route->>SubSvc: renew_subscription(member_id, plan_id)
    SubSvc->>DB: SELECT active subscription
    
    alt Gói hiện tại còn hạn
        Note right of SubSvc: start_date = end_date cũ + 1 ngày
    else Gói đã hết hạn / chưa có
        Note right of SubSvc: start_date = hôm nay
    end

    Note right of SubSvc: BR1: end_date = start_date + duration
    SubSvc->>DB: INSERT Subscription mới
    SubSvc-->>Route: subscription

    Route->>BillSvc: create_invoice(subscription_id, price_snapshot)
    BillSvc->>DB: INSERT Invoice (UNPAID)
    BillSvc-->>Route: invoice
    Route->>DB: COMMIT

    opt Hội viên có email
        Route->>NotiSvc: send_registration_email(...)
    end

    Route-->>Lễ_tân: Redirect → chi tiết hội viên<br>"Gia hạn thành công!"
```

---

## 4. Xác nhận thanh toán

Thu ngân xem danh sách hóa đơn chưa thanh toán, chọn hóa đơn và xác nhận thanh toán (tiền mặt hoặc chuyển khoản).

```mermaid
sequenceDiagram
    actor Thu_ngân as Thu ngân
    participant Route as BillingRoute<br>/billing
    participant BillSvc as BillingService
    participant DB as Database

    Thu_ngân->>Route: GET /billing?status=UNPAID
    Route->>BillSvc: get_unpaid_invoices()
    BillSvc->>DB: SELECT invoices WHERE status='UNPAID'
    DB-->>BillSvc: danh sách hóa đơn
    BillSvc-->>Route: invoices
    Route-->>Thu_ngân: Hiển thị danh sách hóa đơn chưa thanh toán

    Thu_ngân->>Route: GET /billing/{invoice_id}
    Route->>BillSvc: get_invoice_by_id(invoice_id)
    BillSvc->>DB: SELECT invoice + subscription + member
    BillSvc-->>Route: invoice
    Route-->>Thu_ngân: Hiển thị chi tiết hóa đơn

    Thu_ngân->>Route: POST /billing/{invoice_id}/pay<br>(payment_method=CASH|TRANSFER)
    Route->>BillSvc: confirm_payment(invoice_id, method, cashier_id)
    BillSvc->>DB: SELECT invoice

    alt Hóa đơn đã thanh toán
        BillSvc-->>Route: ValueError "Đã thanh toán"
        Route-->>Thu_ngân: Thông báo lỗi
    else Phương thức không hợp lệ
        BillSvc-->>Route: ValueError "Không hợp lệ"
        Route-->>Thu_ngân: Thông báo lỗi
    end

    BillSvc->>DB: UPDATE invoice SET status='PAID',<br>payment_method, paid_at, cashier_id
    BillSvc->>DB: COMMIT
    BillSvc-->>Route: invoice (PAID)
    Route-->>Thu_ngân: Redirect → chi tiết hóa đơn<br>"Thanh toán thành công!"
```

---

## 5. Lập kế hoạch tập luyện

Huấn luyện viên xem danh sách hội viên được gán, tạo kế hoạch tập với các bài tập, số hiệp, số lần/hiệp và ngày tập trong tuần.

```mermaid
sequenceDiagram
    actor HLV as Huấn luyện viên
    participant Route as TrainingRoute<br>/training/plans
    participant TrainSvc as TrainingService
    participant DB as Database

    HLV->>Route: GET /training/plans
    Route->>TrainSvc: get_trainer_by_user_id(user_id)
    TrainSvc->>DB: SELECT trainer
    TrainSvc-->>Route: trainer
    Route->>TrainSvc: get_plans_for_trainer(trainer_id)
    TrainSvc->>DB: SELECT plans WHERE trainer_id
    TrainSvc-->>Route: plans
    Route->>TrainSvc: get_assigned_members(trainer_id)
    TrainSvc->>DB: SELECT members WHERE trainer_id
    TrainSvc-->>Route: assigned_members
    Route-->>HLV: Hiển thị danh sách kế hoạch + hội viên

    HLV->>Route: GET /training/plans/create/{member_id}
    Route->>TrainSvc: get_trainer_by_user_id(user_id)
    Route->>TrainSvc: Kiểm tra member có được gán cho trainer

    alt Hội viên không được gán cho HLV này
        Route-->>HLV: "Không có quyền" (BR4)
    end

    Route->>TrainSvc: get_exercises(active_only=True)
    TrainSvc->>DB: SELECT exercises WHERE is_active=1
    TrainSvc-->>Route: exercises
    Route->>TrainSvc: get_max_days_per_week()
    TrainSvc->>DB: SELECT setting('max_days_per_week')
    TrainSvc-->>Route: max_days
    Route-->>HLV: Hiển thị form tạo kế hoạch

    HLV->>Route: POST (danh sách bài tập, số hiệp, số lần, ngày tập)
    Route->>TrainSvc: create_workout_plan(trainer_id, member_id, items)
    
    loop Với mỗi bài tập
        TrainSvc->>DB: Kiểm tra exercise tồn tại & active
        TrainSvc->>TrainSvc: Validate sets (1-20), reps (1-100)
        TrainSvc->>TrainSvc: Parse weekdays, thu thập ngày tập
    end

    alt Tổng ngày tập > max_days_per_week
        TrainSvc-->>Route: ValueError "Vượt giới hạn BR3"
        Route-->>HLV: Thông báo lỗi
    end

    Note right of TrainSvc: BR3: Tổng ngày tập ≤ max_days_per_week
    TrainSvc->>DB: INSERT WorkoutPlan
    TrainSvc->>DB: INSERT WorkoutPlanItems (batch)
    TrainSvc->>DB: COMMIT
    TrainSvc-->>Route: plan
    Route-->>HLV: Redirect → chi tiết kế hoạch<br>"Tạo thành công!"
```

---

## 6. Xem báo cáo thống kê

Quản trị viên truy cập trang báo cáo, xem tổng quan (hội viên hoạt động, doanh thu). Trình duyệt tải dữ liệu biểu đồ qua JSON API cho Chart.js.

```mermaid
sequenceDiagram
    actor Admin as Quản trị viên
    participant Browser as Trình duyệt
    participant Route as ReportRoute<br>/reports
    participant RptSvc as ReportService
    participant DB as Database

    Admin->>Route: GET /reports
    Route->>RptSvc: get_summary()
    RptSvc->>DB: COUNT members (active/total)
    RptSvc->>DB: SUM revenue (PAID invoices)
    DB-->>RptSvc: summary stats
    RptSvc-->>Route: summary
    Route-->>Browser: Render dashboard HTML

    Note over Browser: Chart.js tải dữ liệu biểu đồ

    Browser->>Route: GET /reports/registrations.json?year=2026
    Route->>RptSvc: get_registration_chart_data(year)
    RptSvc->>DB: SELECT COUNT(*) GROUP BY month
    DB-->>RptSvc: monthly data
    RptSvc-->>Route: JSON data
    Route-->>Browser: {labels: [...], data: [...]}

    Browser->>Route: GET /reports/revenue.json?year=2026
    Route->>RptSvc: get_revenue_chart_data(year)
    RptSvc->>DB: SELECT SUM(price_snapshot)<br>WHERE status='PAID' GROUP BY month
    DB-->>RptSvc: monthly revenue
    RptSvc-->>Route: JSON data
    Route-->>Browser: {labels: [...], data: [...]}

    Note over Browser: Chart.js render biểu đồ
    Browser-->>Admin: Hiển thị dashboard + biểu đồ
```

---

## 7. Thay đổi giá gói tập

Quản trị viên cập nhật giá gói tập. Giá mới chỉ áp dụng cho hóa đơn tương lai (BR2: hóa đơn cũ giữ nguyên `price_snapshot`).

```mermaid
sequenceDiagram
    actor Admin as Quản trị viên
    participant Route as SettingsRoute<br>/settings
    participant SetSvc as SettingsService
    participant DB as Database

    Admin->>Route: GET /settings
    Route->>SetSvc: get_all_settings()
    SetSvc->>DB: SELECT settings
    Route->>SetSvc: get_all_plans()
    SetSvc->>DB: SELECT plans
    Route-->>Admin: Hiển thị trang cài đặt<br>(giá gói, giới hạn ngày tập)

    Admin->>Route: POST /settings/plans/{plan_id}/price<br>(price=600000)
    Route->>SetSvc: update_plan_price(plan_id, new_price)
    SetSvc->>DB: SELECT plan
    
    alt Giá không hợp lệ (≤ 0)
        SetSvc-->>Route: ValueError
        Route-->>Admin: Thông báo lỗi
    end

    SetSvc->>DB: UPDATE plan SET price=600000
    SetSvc->>DB: COMMIT
    Note right of SetSvc: BR2: Hóa đơn cũ giữ nguyên price_snapshot
    SetSvc-->>Route: plan (updated)
    Route-->>Admin: Redirect → /settings<br>"Đã cập nhật giá!"
```

---

## Ký hiệu

| Ký hiệu | Ý nghĩa |
|----------|---------|
| `─>>` | Gọi đồng bộ (request) |
| `-->>` | Phản hồi (response) |
| `-)` | Gọi bất đồng bộ |
| `alt/else` | Nhánh điều kiện |
| `opt` | Khối tùy chọn |
| `loop` | Vòng lặp |
| `Note` | Chú thích (ghi BR) |

**Lưu ý:** Tất cả các sơ đồ tuân theo kiến trúc **Route → Service → Repository → Database**. Route chỉ nhận request, Service xử lý nghiệp vụ, Repository truy vấn DB.
