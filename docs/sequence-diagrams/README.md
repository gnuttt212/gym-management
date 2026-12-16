# Sơ Đồ Tuần Tự (Sequence Diagrams) — Hệ thống Quản lý Phòng tập Gym

Mô tả chi tiết tương tác theo thời gian giữa Tác nhân (`Actor`), Giao diện (`View/Browser`), Bộ điều khiển (`Route/Controller`), Tầng nghiệp vụ (`Service`), Dữ liệu (`Repository/Database`) và Hệ thống ngoài (`Payment Service`, `Email Service`, `Chart.js`), đồng bộ hoàn toàn với tài liệu [Use Case & Phân tích Nghiệp vụ](../usecase-diagrams/README.md) (`BR-01` – `BR-11`).

> Cú pháp: Mermaid `sequenceDiagram` — tương thích GitHub, GitLab và hầu hết trình render Markdown.

## Danh sách sơ đồ

| # | Use Case | Actor | Mô tả |
|---|----------|-------|-------|
| 1 | [UC-01: Đăng ký tài khoản khách hàng](#1-uc-01-đăng-ký-tài-khoản-khách-hàng) | Khách hàng / Lễ tân | Tạo hồ sơ định danh cá nhân (bắt buộc Email - `BR-01`) |
| 2 | [UC-03: Đăng ký gói tập trực tuyến](#2-uc-03-đăng-ký-gói-tập-trực-tuyến) | Khách hàng, Payment Service, Email Service | Thanh toán qua Payment Service → kích hoạt Hội viên, gán HLV (`UC-08`) & gửi email (`UC-16`) |
| 3 | [UC-04: Gia hạn gói tập trực tuyến](#3-uc-04-gia-hạn-gói-tập-trực-tuyến) | Khách hàng / Hội viên, Payment Service, Email Service | Gia hạn gói tập online, cộng dồn thời hạn (`BR-04`) & gửi email (`UC-16`) |
| 4 | [UC-05 & UC-06: Đăng ký & Xác nhận thanh toán tại quầy](#4-uc-05--uc-06-đăng-ký--xác-nhận-thanh-toán-tại-quầy) | Lễ tân, Thu ngân, Email Service | Lễ tân tạo yêu cầu thu phí (`<<extend>> UC-01`); Thu ngân thu tiền & kích hoạt gói |
| 5 | [UC-10: Thiết lập kế hoạch tập luyện](#5-uc-10-thiết-lập-kế-hoạch-tập-luyện) | Huấn luyện viên | Lập/cập nhật lịch tập tuân thủ `BR-06`, `BR-07`, `BR-08` |
| 6 | [UC-13: Quản lí danh mục bài tập](#6-uc-13-quản-lí-danh-mục-bài-tập) | Quản trị viên | Thêm, sửa, xóa hẳn hoặc chuyển *Ngừng áp dụng* (`BR-09`) |
| 7 | [UC-15.2: Thống kê doanh thu theo tháng](#7-uc-152-thống-kê-doanh-thu-theo-tháng) | Quản trị viên | Truy vấn hóa đơn Đã thanh toán, bảng 12 tháng & biểu đồ Chart.js (`BR-10`) |
| 8 | [UC-12 & UC-14: Quản lí giá gói tập & Giới hạn ngày tập](#8-uc-12--uc-14-quản-lí-giá-gói-tập--giới-hạn-ngày-tập) | Quản trị viên | Cập nhật đơn giá gói (`BR-09`) và số ngày tập tối đa/tuần (`BR-07`) |

---

## 1. UC-01: Đăng ký tài khoản khách hàng

Tách bạch bước tạo hồ sơ định danh **Khách hàng** trước khi mua gói tập (`BR-01`: bắt buộc có Họ tên, giới tính, năm sinh, số điện thoại và Email).

```mermaid
sequenceDiagram
    actor User as Khách hàng / Lễ tân
    participant UI as Giao diện (Browser)
    participant Route as AuthRoute<br>/auth/register
    participant AuthSvc as AuthService
    participant DB as Database

    User->>UI: 1. Truy cập đăng ký tài khoản khách hàng
    UI->>Route: GET /auth/register
    Route-->>UI: Render biểu mẫu thông tin cá nhân
    UI-->>User: Hiển thị form đăng ký

    User->>UI: 2. Nhập Họ tên, giới tính, năm sinh, SĐT, Email, mật khẩu
    UI->>Route: POST /auth/register
    Route->>AuthSvc: register_customer(data)
    AuthSvc->>AuthSvc: Kiểm tra đầy đủ thông tin & định dạng Email (BR-01)

    alt Dữ liệu không hợp lệ hoặc thiếu Email
        AuthSvc-->>Route: ValidationError
        Route-->>UI: Trả về thông báo lỗi
        UI-->>User: Hiển thị lỗi và yêu cầu nhập lại
    else Hợp lệ
        AuthSvc->>DB: SELECT user/customer WHERE phone = ? OR email = ?
        DB-->>AuthSvc: Kết quả kiểm tra trùng

        alt SĐT hoặc Email đã tồn tại
            AuthSvc-->>Route: ValueError (Tài khoản đã tồn tại)
            Route-->>UI: Trả về thông báo lỗi
            UI-->>User: Hiển thị lỗi trùng tài khoản
        else Chưa tồn tại
            AuthSvc->>DB: INSERT User (role=CUSTOMER) & CustomerProfile
            DB-->>AuthSvc: customer
            AuthSvc-->>Route: customer
            Route-->>UI: Thông báo tạo tài khoản thành công
            UI-->>User: Điều hướng đăng nhập (UC-02)
        end
    end
```

---

## 2. UC-03: Đăng ký gói tập trực tuyến

Áp dụng mô hình **Thanh toán ngay mới kích hoạt** (`BR-02`, `BR-03`, `BR-04`, `BR-05`). Bao gồm `<<include>> UC-08` (tự động gán HLV ít hội viên hoạt động nhất) và `<<include>> UC-16` (tạo hóa đơn đã thanh toán, lưu lịch sử & gửi email).

```mermaid
sequenceDiagram
    actor Customer as Khách hàng
    participant UI as Giao diện (Browser)
    participant Route as PackageRoute<br>/packages
    participant SubSvc as SubscriptionService
    participant PayGW as Payment Service
    participant TrainSvc as TrainerAssignService<br>(UC-08)
    participant BillNoti as Billing & Email Service<br>(UC-16)
    participant DB as Database
    participant EmailSys as Email Service

    Note over Customer,EmailSys: Precondition: Khách hàng đã đăng nhập (UC-02), chưa từng kích hoạt gói tập

    Customer->>UI: 1. Truy cập đăng ký gói tập trực tuyến
    UI->>Route: GET /packages/register
    Route->>SubSvc: get_active_plans()
    SubSvc->>DB: SELECT * FROM membership_plans WHERE is_active = TRUE
    DB-->>SubSvc: Danh sách gói tập (1, 3, 6, 12 tháng)
    SubSvc-->>Route: plans
    Route-->>UI: Render danh sách gói & bảng giá hiện hành
    UI-->>Customer: 2. Hiển thị danh sách gói tập

    alt 3a. Khách hàng hủy trước khi thanh toán
        Customer->>UI: Chọn Hủy
        UI-->>Customer: Dừng giao dịch, giữ nguyên vai trò Khách hàng
    else 3. Khách hàng chọn gói & xác nhận thanh toán
        Customer->>UI: Chọn gói tập & nhấn Thanh toán
        UI->>Route: POST /packages/checkout(plan_id)
        Route->>SubSvc: create_payment_session(user_id, plan_id)
        SubSvc->>DB: SELECT plan WHERE id = ?
        DB-->>SubSvc: plan (price, duration)
        SubSvc->>PayGW: Tạo yêu cầu thanh toán (user_id, plan_id, amount)
        PayGW-->>SubSvc: payment_url
        SubSvc-->>Route: payment_url
        Route-->>UI: Redirect tới Payment Service
        Customer->>PayGW: 5. Hoàn tất / Hủy thanh toán trên Payment Service
        PayGW-->>Route: Callback kết quả giao dịch (status, user_id, plan_id, amount)

        alt 5a. Thanh toán thất bại hoặc bị hủy
            Route->>SubSvc: log_failed_attempt(user_id, plan_id)
            Note right of SubSvc: Không tạo hóa đơn, không kích hoạt Hội viên
            Route-->>UI: Thông báo thanh toán không thành công
            UI-->>Customer: Yêu cầu thử thanh toán lại
        else Thanh toán thành công
            Route->>SubSvc: activate_membership(user_id, plan_id)
            SubSvc->>DB: UPDATE role = MEMBER, INSERT Subscription (BR-02, BR-04)
            DB-->>SubSvc: subscription

            SubSvc->>TrainSvc: auto_assign_trainer(member_id)
            TrainSvc->>DB: SELECT trainer có ít hội viên hoạt động nhất (BR-05)
            alt 7a. Chưa có HLV khả dụng
                DB-->>TrainSvc: None
                TrainSvc->>DB: Ghi nhận trạng thái chờ Admin gán thủ công (UC-09)
            else Có HLV khả dụng
                DB-->>TrainSvc: trainer
                TrainSvc->>DB: UPDATE member SET trainer_id = trainer.id
            end

            SubSvc->>BillNoti: issue_invoice_and_send_email(member, subscription, amount)
            BillNoti->>DB: INSERT Invoice (PAID, price_snapshot) & PaymentHistory (BR-03)
            BillNoti-)EmailSys: Gửi email xác nhận đăng ký gói tập
            EmailSys-->>BillNoti: Kết quả gửi email

            SubSvc-->>Route: Hoàn tất kích hoạt
            Route-->>UI: Thông báo đăng ký gói tập thành công
            UI-->>Customer: Hiển thị kết quả & thông tin gói tập
        end
    end
```

---

## 3. UC-04: Gia hạn gói tập trực tuyến

Khách hàng (gói hết hạn) hoặc Hội viên (gói còn hạn) mua tiếp gói tập qua **Payment Service** (`BR-04`).

```mermaid
sequenceDiagram
    actor User as Khách hàng / Hội viên
    participant UI as Giao diện (Browser)
    participant Route as PackageRoute<br>/packages/renew
    participant SubSvc as SubscriptionService
    participant PayGW as Payment Service
    participant BillNoti as Billing & Email Service<br>(UC-16)
    participant DB as Database
    participant EmailSys as Email Service

    User->>UI: 1. Truy cập Gia hạn gói tập trực tuyến
    UI->>Route: GET /packages/renew
    Route->>SubSvc: get_renewal_info(user_id)
    SubSvc->>DB: SELECT gói hiện tại & danh sách gói đang áp dụng
    DB-->>SubSvc: current_sub, plans
    SubSvc-->>Route: renewal_info
    Route-->>UI: Hiển thị trạng thái gói hiện tại & bảng giá

    User->>UI: 2. Chọn gói tập mới & xác nhận thanh toán
    UI->>Route: POST /packages/renew(plan_id)
    Route->>PayGW: Khởi tạo giao dịch thanh toán (user_id, plan_id, amount)
    PayGW-->>UI: Redirect sang cổng thanh toán
    User->>PayGW: Thực hiện thanh toán
    PayGW-->>Route: Callback kết quả (status)

    alt Thanh toán thất bại / Hủy
        Route-->>UI: Thông báo lỗi (giữ nguyên thời hạn cũ, không xuất hóa đơn)
    else Thanh toán thành công
        Route->>SubSvc: renew_subscription(user_id, plan_id)
        SubSvc->>DB: SELECT gói tập hiện tại
        alt Gói cũ còn hạn (BR-04)
            Note right of SubSvc: start_date nối tiếp ngày hết hạn hiện tại
        else Gói cũ đã hết hạn (BR-04)
            Note right of SubSvc: start_date = ngày thanh toán thành công
        end
        SubSvc->>DB: INSERT Subscription mới & duy trì vai trò Hội viên (BR-02)
        SubSvc->>BillNoti: issue_invoice_and_send_email(member, subscription, amount)
        BillNoti->>DB: INSERT Invoice (PAID) & PaymentHistory (BR-03)
        BillNoti-)EmailSys: Gửi email xác nhận gia hạn
        Route-->>UI: Thông báo gia hạn thành công
        UI-->>User: Hiển thị thời hạn gói tập mới
    end
```

---

## 4. UC-05 & UC-06: Đăng ký & Xác nhận thanh toán tại quầy

Lễ tân tiếp nhận đăng ký/gia hạn tại quầy (`UC-05`, mở rộng `<<extend>> UC-01` nếu khách chưa có tài khoản) và lập yêu cầu thu phí; Thu ngân thu tiền & xác nhận (`UC-06`) để kích hoạt gói tập, tự động gán HLV nếu chưa có (`<<extend>> UC-08`) và xuất hóa đơn/gửi email (`<<include>> UC-16`).

```mermaid
sequenceDiagram
    actor Rec as Lễ tân
    actor Cash as Thu ngân
    participant Route as CounterRoute<br>/subscriptions & /billing
    participant SubSvc as SubscriptionService
    participant BillSvc as BillingService
    participant TrainSvc as TrainerAssignService<br>(UC-08)
    participant BillNoti as Email Service<br>(UC-16)
    participant DB as Database

    %% UC-05: Lễ tân tiếp nhận
    Rec->>Route: 1. Tra cứu tài khoản khách hàng (SĐT/Email)
    Route->>SubSvc: find_customer(keyword)
    SubSvc->>DB: SELECT customer WHERE phone = ? OR email = ?
    DB-->>SubSvc: customer (hoặc null)

    opt Khách hàng chưa có tài khoản (<<extend>> UC-01)
        Rec->>Route: Nhập thông tin cá nhân & Email (BR-01)
        Route->>SubSvc: create_customer_account(data)
        SubSvc->>DB: INSERT User (CUSTOMER) & CustomerProfile
    end

    Rec->>Route: Chọn gói tập (mua mới/gia hạn) & tạo yêu cầu thu phí
    Route->>SubSvc: create_payment_request(customer_id, plan_id)
    SubSvc->>DB: INSERT PaymentRequest (status=PENDING, price_snapshot)
    SubSvc-->>Route: request_id
    Route-->>Rec: Thông báo đã chuyển yêu cầu sang Thu ngân

    %% UC-06: Thu ngân xác nhận thanh toán
    Cash->>Route: 2. Xem danh sách yêu cầu thu phí chờ thanh toán
    Route->>BillSvc: get_pending_requests()
    BillSvc->>DB: SELECT * FROM payment_requests WHERE status = 'PENDING'
    DB-->>BillSvc: requests
    BillSvc-->>Route: requests

    Cash->>Route: Thu tiền mặt/chuyển khoản & nhấn Xác nhận thanh toán
    Route->>BillSvc: confirm_counter_payment(request_id, method, cashier_id)
    BillSvc->>DB: UPDATE PaymentRequest -> COMPLETED & kích hoạt/gia hạn Subscription (BR-02, BR-04)

    opt Hội viên chưa được gán HLV (<<extend>> UC-08)
        BillSvc->>TrainSvc: auto_assign_trainer(member_id)
        TrainSvc->>DB: Gán HLV ít hội viên hoạt động nhất (BR-05)
    end

    BillSvc->>DB: INSERT Invoice (PAID) & PaymentHistory (BR-03)
    BillSvc-)BillNoti: UC-16: Gửi email xác nhận gói tập
    BillSvc-->>Route: Hoàn tất
    Route-->>Cash: Thông báo xác nhận thanh toán thành công
```

---

## 5. UC-10: Thiết lập kế hoạch tập luyện

Huấn luyện viên lập hoặc cập nhật kế hoạch tập luyện cho hội viên được phân công và có gói tập còn hạn (`BR-06`, `BR-07`, `BR-08`).

```mermaid
sequenceDiagram
    actor PT as Huấn luyện viên
    participant UI as Giao diện (Browser)
    participant Route as TrainingRoute<br>/training/plans
    participant TrainSvc as TrainingService
    participant DB as Database

    Note over PT,DB: Precondition: HLV đã đăng nhập (UC-02), hội viên thuộc danh sách phụ trách

    PT->>UI: 1. Chọn Hội viên & chức năng lập/cập nhật kế hoạch tập
    UI->>Route: GET /training/plans/manage/{member_id}
    Route->>TrainSvc: prepare_plan_form(trainer_id, member_id)
    TrainSvc->>DB: Kiểm tra quyền phụ trách & hạn gói tập (BR-06)

    alt 1a. Gói tập của hội viên đã hết hạn
        TrainSvc-->>Route: ValueError (Gói tập đã hết hạn)
        Route-->>UI: Từ chối thao tác & báo gói tập đã hết hạn
        UI-->>PT: Hiển thị thông báo từ chối
    else Gói tập còn hạn
        TrainSvc->>DB: SELECT exercises WHERE is_active = TRUE (BR-09)
        TrainSvc->>DB: SELECT setting('max_days_per_week') (BR-07)
        DB-->>TrainSvc: active_exercises, max_days
        TrainSvc-->>Route: form_data
        Route-->>UI: 2. Hiển thị form cùng danh mục bài tập & giới hạn ngày tập

        PT->>UI: 3-4. Thêm bài tập, số hiệp, số lần/hiệp, ngày tập & nhấn Lưu
        UI->>Route: POST /training/plans/manage/{member_id}
        Route->>TrainSvc: save_workout_plan(trainer_id, member_id, items)

        TrainSvc->>TrainSvc: Kiểm tra sets > 0, reps > 0 & không trùng bài tập trong cùng ngày (BR-08)
        TrainSvc->>TrainSvc: Đếm tổng số ngày trong tuần duy nhất (BR-07)

        alt 5b. Số hiệp/lần <= 0 hoặc trùng bài tập trong cùng ngày
            TrainSvc-->>Route: ValidationError (BR-08)
            Route-->>UI: Báo lỗi chi tiết tại dòng vi phạm
            UI-->>PT: Yêu cầu nhập lại
        else 5a. Tổng số ngày duy nhất > mức tối đa cho phép
            TrainSvc-->>Route: ValidationError (BR-07)
            Route-->>UI: Cảnh báo vượt quá giới hạn ngày tập/tuần
            UI-->>PT: Yêu cầu điều chỉnh lại lịch
        else Dữ liệu hợp lệ
            TrainSvc->>DB: UPDATE WorkoutPlan cũ SET status = 'HISTORY' (BR-06)
            TrainSvc->>DB: INSERT WorkoutPlan mới (status = 'ACTIVE') & WorkoutPlanItems
            DB-->>TrainSvc: plan
            TrainSvc-->>Route: plan
            Route-->>UI: Thông báo lưu kế hoạch tập luyện thành công
            UI-->>PT: Hiển thị kế hoạch đang áp dụng (sẵn sàng cho UC-11)
        end
    end
```

---

## 6. UC-13: Quản lí danh mục bài tập

Quản trị viên thêm mới, chỉnh sửa hoặc xóa bài tập; đảm bảo tên không rỗng/không trùng và tuân thủ `BR-09` khi xóa (xóa hẳn nếu chưa dùng, chuyển *Ngừng áp dụng* nếu đã xuất hiện trong kế hoạch tập).

```mermaid
sequenceDiagram
    actor Admin as Quản trị viên
    participant UI as Giao diện (Browser)
    participant Route as TrainingRoute<br>/training/exercises
    participant Svc as TrainingService
    participant Repo as TrainingRepository
    participant DB as Database

    Note over Admin,DB: Precondition: Quản trị viên đã đăng nhập hệ thống (UC-02)

    Admin->>UI: 1. Truy cập Quản lí danh mục bài tập
    UI->>Route: GET /training/exercises
    Route->>Svc: get_exercises()
    Svc->>Repo: find_all_exercises()
    Repo->>DB: SELECT * FROM exercises
    DB-->>Repo: Danh sách bài tập (tên, mô tả, trạng thái)
    Repo-->>Svc: exercises
    Svc-->>Route: exercises
    Route-->>UI: Render danh sách bài tập
    UI-->>Admin: 2. Hiển thị danh sách (Đang áp dụng / Ngừng áp dụng)

    alt 4. Thao tác Thêm mới / Chỉnh sửa bài tập
        Admin->>UI: Nhập tên bài tập, nhóm cơ/mô tả & nhấn Lưu
        UI->>Route: POST /training/exercises/add hoặc /{id}/edit
        Route->>Svc: save_exercise(id?, name, description)
        Svc->>Svc: Kiểm tra tên bài tập không rỗng
        Svc->>Repo: find_by_name(name, exclude_id=id)
        Repo->>DB: SELECT * FROM exercises WHERE name = ?
        DB-->>Repo: Kết quả kiểm tra trùng
        Repo-->>Svc: existing_exercise

        alt 4a. Tên bài tập rỗng hoặc bị trùng
            Svc-->>Route: ValidationError (Tên rỗng / đã tồn tại)
            Route-->>UI: Trả về thông báo lỗi dữ liệu
            UI-->>Admin: Báo lỗi và yêu cầu nhập lại
        else Dữ liệu hợp lệ
            Svc->>Repo: insert_or_update(id?, name, description)
            Repo->>DB: INSERT INTO exercises / UPDATE exercises
            DB-->>Repo: OK
            Repo-->>Svc: exercise
            Svc-->>Route: exercise
            Route-->>UI: Cập nhật danh sách & thông báo thành công
            UI-->>Admin: 6. Hiển thị danh sách mới + thông báo thành công
        end

    else 5. Thao tác Xóa bài tập
        Admin->>UI: Chọn bài tập cần xóa
        UI-->>Admin: Hiển thị hộp thoại xác nhận xóa

        alt 5a. Quản trị viên hủy xác nhận xóa
            Admin->>UI: Nhấn Hủy
            UI-->>Admin: Giữ nguyên trạng thái & quay lại bước 2
        else Quản trị viên xác nhận xóa
            Admin->>UI: Nhấn Xác nhận
            UI->>Route: POST /training/exercises/{id}/delete
            Route->>Svc: delete_exercise(id)
            Note right of Svc: BR-09: Kiểm tra bài tập đã từng dùng trong kế hoạch tập luyện chưa
            Svc->>Repo: is_used_in_workout_plans(id)
            Repo->>DB: SELECT COUNT(*) FROM workout_plan_items WHERE exercise_id = ?
            DB-->>Repo: count
            Repo-->>Svc: is_used (count > 0)

            alt Chưa từng sử dụng (count == 0)
                Svc->>Repo: hard_delete(id)
                Repo->>DB: DELETE FROM exercises WHERE id = ?
                DB-->>Repo: OK
            else Đã từng sử dụng (count > 0)
                Svc->>Repo: soft_delete(id)
                Repo->>DB: UPDATE exercises SET is_active = FALSE WHERE id = ?
                Note right of DB: Chuyển sang Ngừng áp dụng, bảo toàn kế hoạch cũ
                DB-->>Repo: OK
            end

            Repo-->>Svc: Hoàn tất
            Svc-->>Route: Thành công
            Route-->>UI: Cập nhật danh sách & thông báo thành công
            UI-->>Admin: 6. Hiển thị danh sách cập nhật + thông báo thành công
        end
    end
```

---

## 7. UC-15.2: Thống kê doanh thu theo tháng

Quản trị viên tra cứu doanh thu theo tháng trong năm (`BR-10`). Hệ thống gom nhóm 12 tháng, gán `0` cho tháng chưa có giao dịch, hiển thị bảng số liệu chi tiết kèm tổng năm và vẽ biểu đồ cột bằng **Chart.js** (kèm cơ chế fallback nếu Chart.js lỗi).

```mermaid
sequenceDiagram
    actor Admin as Quản trị viên
    participant UI as Giao diện & Chart.js<br>(Browser)
    participant Route as ReportRoute<br>/reports
    participant Svc as ReportService
    participant Repo as ReportRepository
    participant DB as Database

    Note over Admin,DB: Precondition: Quản trị viên đã đăng nhập (UC-02, BR-10)

    Admin->>UI: 1. Truy cập Báo cáo thống kê -> Doanh thu theo tháng

    alt 1a. Chưa chọn năm cụ thể
        Note right of UI: Hệ thống tự động mặc định lấy năm hiện tại
    else Đã chọn năm tra cứu
        Admin->>UI: Chọn năm cần tra cứu
    end

    UI->>Route: GET /reports/revenue?year={year}
    Route->>Svc: get_revenue_report(year)
    Svc->>Repo: get_paid_revenue_by_month(year)
    Repo->>DB: SELECT MONTH(paid_at), SUM(price_snapshot)<br>FROM invoices WHERE status = 'PAID' AND YEAR(paid_at) = ?<br>GROUP BY MONTH(paid_at)

    alt 2b. Lỗi truy vấn cơ sở dữ liệu
        DB-->>Repo: DatabaseError
        Repo-->>Svc: DatabaseError
        Svc-->>Route: Lỗi truy vấn dữ liệu
        Route-->>UI: Trả về thông báo lỗi
        UI-->>Admin: Hiển thị thông báo lỗi & nút tải lại báo cáo
    else Truy vấn thành công
        DB-->>Repo: Dữ liệu doanh thu các tháng phát sinh
        Repo-->>Svc: rows
        Svc->>Svc: 3. Gom nhóm T1..T12, gán 0 cho tháng trống,<br>tính tổng doanh thu cả năm

        opt 2a. Năm chưa có hóa đơn thanh toán nào
            Note right of Svc: Giá trị 12 tháng = 0, tổng năm = 0,<br>kèm thông báo "Chưa có dữ liệu doanh thu trong năm đã chọn"
        end

        Svc-->>Route: {labels, data[12], total_year, is_empty}
        Route-->>UI: 4. Trả dữ liệu thống kê 12 tháng về giao diện

        UI->>UI: Hiển thị bảng số liệu chi tiết 12 tháng + tổng cả năm

        opt 2a. Không có dữ liệu trong năm
            UI-->>Admin: Hiển thị thông báo "Chưa có dữ liệu doanh thu trong năm đã chọn"
        end

        UI->>UI: 5. Tải & khởi tạo biểu đồ cột bằng Chart.js

        alt 5a. Chart.js không thể tải hoặc khởi tạo
            UI-->>Admin: Hiển thị bảng số liệu chi tiết 12 tháng<br>+ thông báo không thể hiển thị biểu đồ
        else Khởi tạo biểu đồ thành công
            UI-->>Admin: Hiển thị biểu đồ cột 12 tháng + bảng số liệu + tổng cả năm
        end
    end
```

---

## 8. UC-12 & UC-14: Quản lí giá gói tập & Giới hạn ngày tập

Quản trị viên cập nhật đơn giá gói tập (`UC-12`, `BR-09`) và giới hạn số ngày tập tối đa/tuần (`UC-14`, `BR-07`).

```mermaid
sequenceDiagram
    actor Admin as Quản trị viên
    participant Route as SettingsRoute<br>/settings
    participant SetSvc as SettingsService
    participant DB as Database

    Admin->>Route: GET /settings
    Route->>SetSvc: get_plans_and_settings()
    SetSvc->>DB: SELECT membership_plans & system_settings
    DB-->>SetSvc: plans, max_days_per_week
    SetSvc-->>Route: data
    Route-->>Admin: Hiển thị trang cấu hình

    alt UC-12: Cập nhật giá gói tập
        Admin->>Route: POST /settings/plans/{plan_id}/price (new_price)
        Route->>SetSvc: update_plan_price(plan_id, new_price)
        alt Giá <= 0
            SetSvc-->>Route: ValidationError
            Route-->>Admin: Thông báo giá không hợp lệ
        else Giá > 0
            SetSvc->>DB: UPDATE membership_plans SET price = ? WHERE id = ?
            Note right of SetSvc: BR-09: Chỉ áp dụng giao dịch mới, không sửa hóa đơn đã thanh toán
            SetSvc-->>Route: plan
            Route-->>Admin: Thông báo cập nhật giá gói tập thành công
        end
    else UC-14: Cập nhật giới hạn ngày tập/tuần
        Admin->>Route: POST /settings/max-days (max_days)
        Route->>SetSvc: update_max_days_per_week(max_days)
        alt Giá trị ngoài khoảng 1..7
            SetSvc-->>Route: ValidationError
            Route-->>Admin: Thông báo số ngày không hợp lệ
        else Giá trị 1..7
            SetSvc->>DB: UPDATE system_settings SET value = ? WHERE key = 'max_days_per_week'
            Note right of SetSvc: BR-07: Không hồi tố kế hoạch tập đã lưu trước đó
            SetSvc-->>Route: setting
            Route-->>Admin: Thông báo cập nhật giới hạn ngày tập thành công
        end
    end
```

---

## Ký hiệu

| Ký hiệu | Ý nghĩa |
|---|---|
| `─>>` | Gọi đồng bộ (request / call) |
| `-->>` | Phản hồi (response / return) |
| `-)` | Gọi bất đồng bộ |
| `alt/else` | Nhánh điều kiện / ngoại lệ |
| `opt` | Khối tùy chọn |
| `Note` | Chú thích điều kiện tiên quyết & Business Rule (`BR-01` – `BR-11`) |
