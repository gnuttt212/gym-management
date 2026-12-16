# ARCHITECTURE.md — Kiến trúc Mã nguồn & Quy chuẩn Lập trình

Tài liệu này định nghĩa cấu trúc thư mục, kiến trúc phân tầng kỹ thuật và các quy tắc viết code bắt buộc cho AI Coding Agent khi phát triển dự án **CNPM2026-GymManagement**.

## 1. Tech Stack

* **Language & Web Framework:** Python 3.11+, **Flask** (Application Factory pattern + Blueprints).
* **Database & ORM:** **Flask-SQLAlchemy** (SQLite cho môi trường dev, tương thích PostgreSQL/MySQL).
* **Authentication:** **Flask-Login** + `werkzeug.security` (`generate_password_hash`, `check_password_hash`).
* **Frontend (SSR):** **Jinja2 Templates** + **Bootstrap 5.3** (CDN) + **Chart.js** (CDN).
* **Concurrency / Background Tasks:** Python standard `threading` kèm `app.app_context()`.

## 2. Kiến trúc Phân tầng (BCE / MVC)

Hệ thống tổ chức theo mô hình 3 tầng độc lập:

1. **Boundary (`app/templates/`):** Jinja2 HTML templates kế thừa từ `base.html`, sử dụng Bootstrap 5. Tuyệt đối không viết logic truy vấn DB trực tiếp trong template.
2. **Control (`app/controllers/` & `app/services/`):**
   * `controllers/`: Flask Blueprints tiếp nhận HTTP Request (`GET`/`POST`), kiểm tra quyền truy cập qua decorator, validate dữ liệu form/request, điều phối giao dịch và trả về `render_template()` hoặc `redirect()`.
   * `services/`: Chứa các tác vụ chạy nền bất đồng bộ (background threads) và các module giao tiếp dịch vụ bên ngoài (Payment, SMTP Email).
3. **Entity (`app/models/`):** Các lớp kế thừa `db.Model` (mô hình *Fat Models*). Toàn bộ các truy vấn dữ liệu và thao tác CRUD trên bảng được đóng gói thành `@classmethod` bên trong lớp Model tương ứng.

## 3. Cấu trúc Thư mục Chuẩn

Agent **bắt buộc** tuân thủ cấu trúc thư mục sau khi tạo hoặc chỉnh sửa tệp:

```text
gym_management/
├── run.py                          # Entry point khởi chạy server (gọi create_app)
├── config.py                       # Cấu hình SECRET_KEY, SQLALCHEMY_DATABASE_URI, SMTP
├── requirements.txt                # Danh sách thư viện Python
└── app/
    ├── __init__.py                 # Application Factory: create_app(), đăng ký Blueprints & init DB
    ├── extensions.py               # Khởi tạo db = SQLAlchemy(), login_manager = LoginManager()
    ├── decorators.py               # Custom decorators phân quyền (vd: @role_required)
    ├── models/                     # Tầng ENTITY (SQLAlchemy Models)
    │   ├── __init__.py             # Export toàn bộ các Model
    │   ├── user.py                 # User, Trainer
    │   ├── package.py              # Package, Subscription, Invoice
    │   └── workout.py              # WorkoutPlan, WorkoutDetail, Exercise, Setting
    ├── controllers/                # Tầng CONTROL (Flask Blueprints)
    │   ├── __init__.py
    │   ├── auth_bp.py              # Blueprint xác thực & phiên đăng nhập (/auth)
    │   ├── member_bp.py            # Blueprint phân hệ khách hàng & hội viên (/member)
    │   ├── counter_bp.py           # Blueprint phân hệ quầy lễ tân & thu ngân (/counter)
    │   ├── trainer_bp.py           # Blueprint phân hệ huấn luyện viên (/trainer)
    │   └── admin_bp.py             # Blueprint phân hệ quản trị & thống kê (/admin)
    ├── services/                   # Tác vụ nền & External Integrations
    │   ├── __init__.py
    │   ├── async_tasks.py          # Wrapper khởi chạy Thread với app_context()
    │   ├── trainer_service.py      # Xử lý logic chọn/gán HLV chạy nền
    │   ├── email_service.py        # Gửi email qua smtplib
    │   └── payment_service.py      # Tích hợp/mô phỏng cổng thanh toán
    └── templates/                  # Tầng BOUNDARY (Jinja2 + Bootstrap 5)
        ├── base.html               # Layout gốc (Navbar, Flash alerts, Bootstrap CSS/JS)
        ├── auth/                   # Các view đăng nhập, đăng ký
        ├── member/                 # Các view gói tập, kết quả thanh toán, lịch tập cá nhân
        ├── counter/                # Các view tiếp nhận tại quầy, thu ngân, hóa đơn
        ├── trainer/                # Các view danh sách học viên, form lập lịch tập
        └── admin/                  # Các view dashboard Chart.js, quản lý danh mục, nhân sự, cấu hình
```

## 4. Schema & Quan hệ Dữ liệu (`app/models/`)

* **`User` (`users`):** `user_id` (PK), `full_name`, `email` (unique), `password_hash`, `phone`, `gender`, `birth_year`, `role` (`CUSTOMER`, `MEMBER`, `RECEPTIONIST`, `CASHIER`, `TRAINER`, `ADMIN`), `status` (`ACTIVE`, `LOCKED`).
* **`Trainer` (`trainers`):** Kế thừa 1-1 từ `User` (`user_id` PK & FK -> `users.user_id`), `specialty`, `max_members`.
* **`Package` (`packages`):** `package_id` (PK), `name`, `duration_months`, `price`, `description`, `is_active` (Boolean).
* **`Subscription` (`subscriptions`):** `subscription_id` (PK), `user_id` (FK), `package_id` (FK), `trainer_id` (FK, nullable), `start_date`, `end_date`, `status` (`PENDING_PAYMENT`, `PENDING_ASSIGNMENT`, `ACTIVE`, `EXPIRED`).
* **`Invoice` (`invoices`):** `invoice_id` (PK), `user_id` (FK), `subscription_id` (FK), `amount`, `payment_method`, `payment_status`, `created_at`.
* **`WorkoutPlan` (`workout_plans`):** `plan_id` (PK), `member_id` (FK), `trainer_id` (FK), `created_date`, `status` (`ACTIVE`, `ARCHIVED`). Quan hệ 1-N `cascade='all, delete-orphan'` với `WorkoutDetail`.
* **`WorkoutDetail` (`workout_details`):** `detail_id` (PK), `plan_id` (FK), `exercise_id` (FK), `sets`, `reps`, `day_of_week`.
* **`Exercise` (`exercises`):** `exercise_id` (PK), `name` (unique), `muscle_group`, `description`, `is_active` (Boolean).
* **`Setting` (`settings`):** `setting_key` (PK), `setting_value`, `description`.

> Sơ đồ lớp chi tiết và quan hệ giữa các thực thể: xem tại [class-diagrams/README.md](class-diagrams/README.md).

## 5. Quy chuẩn Lập trình (Coding Conventions)

### 5.1. Python & Flask

* **Naming Convention:** Tuân thủ PEP 8 (`snake_case` cho biến, hàm, module; `PascalCase` cho tên class Model).
* **Database Query Isolation:** Không gọi `Model.query` hay `db.session` trực tiếp trong `controllers/` hoặc `services/`; mọi truy vấn và thao tác ghi phải gọi thông qua các `@classmethod` định nghĩa sẵn trong `app/models/`.
* **Transaction Management:** Các thao tác ghi nhiều bảng liên tiếp phải đặt trong cùng một khối `try ... db.session.commit() ... except Exception: db.session.rollback()`. Chỉ gọi `db.session.flush()` bên trong Model nếu cần lấy khóa chính trung gian trước khi commit.
* **Background Threads:** Mọi hàm chạy bất đồng bộ qua `threading.Thread` bắt buộc nhận `app = current_app._get_current_object()` và thực thi bên trong khối `with app.app_context():`.
* **Request & Response Pattern:** Áp dụng mẫu **PRG (Post/Redirect/Get)** cho toàn bộ route xử lý `POST`. Sử dụng `flash(message, category)` với các category chuẩn Bootstrap (`success`, `danger`, `warning`, `info`).
* **Authorization:** Bảo vệ route bằng `@login_required` kết hợp decorator kiểm tra vai trò `@role_required(...)` đặt tại `app/decorators.py`.

### 5.2. Jinja2 & Bootstrap 5

* **Template Inheritance:** Mọi trang HTML đều mở đầu bằng `{% extends "base.html" %}` và đặt nội dung trong `{% block content %}{% endblock %}`.
* **UI Components:** Sử dụng các class chuẩn của Bootstrap 5 (`container`, `card`, `table`, `form-control`, `form-select`, `btn`, `alert`, `badge`). Không viết CSS inline rườm rà.
* **Safe JSON Serialization:** Khi truyền dữ liệu mảng/dict từ Flask sang JavaScript (như dữ liệu biểu đồ Chart.js), bắt buộc dùng filter `{{ data | tojson }}`.
* **Formatting:** Định dạng số tiền trong template bằng `{{ "{:,.0f}".format(amount) }} đ` và ngày tháng bằng `.strftime('%d/%m/%Y')`.