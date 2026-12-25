# GYM Manager – Hệ Thống Quản Lý Phòng Tập Gym

Ứng dụng web quản lý vận hành phòng tập gym, hỗ trợ tiếp nhận hội viên, quản lý gói tập, thu ngân, lập lịch tập cá nhân và thống kê hoạt động.

- **Đồ án môn học:** Công nghệ Phần mềm
- **Tài liệu đặc tả & thiết kế:** [Google Docs](https://docs.google.com/document/d/197QNYJXw51Q7xTcSqx12FNQCC6btSMWyU6VzglMFcJ8/edit?usp=sharing)

## Vai trò người dùng

- **Quản trị viên:** Quản lý bảng giá gói tập, danh mục bài tập, cài đặt hệ thống và xem báo cáo thống kê.
- **Lễ tân:** Tạo hồ sơ hội viên và đăng ký gói tập tại quầy.
- **Thu ngân:** Quản lý hóa đơn và xác nhận thanh toán.
- **Huấn luyện viên:** Lập và cập nhật lịch tập cá nhân cho hội viên được phân công.
- **Hội viên:** Đăng ký gói tập trực tuyến, xem lịch tập và tra cứu hóa đơn cá nhân.

## Tính năng chính

- **Đăng ký hội viên:** Hỗ trợ đăng ký trực tuyến hoặc tại quầy, tự động gửi email xác nhận sau khi hoàn tất.
- **Quản lý gói tập:** Hỗ trợ các gói 1, 3, 6 và 12 tháng với mức giá cấu hình được; tự động tính thời hạn gói tập.
- **Lịch tập cá nhân:** Huấn luyện viên thiết lập giáo án theo bài tập, số hiệp, số lần/hiệp và các ngày tập trong tuần.
- **Thanh toán & Hóa đơn:** Xác nhận thanh toán tiền mặt hoặc chuyển khoản tại quầy, lưu lịch sử giao dịch.
- **Báo cáo & Thống kê:** Trực quan hóa số lượng hội viên đăng ký mới, hội viên đang hoạt động và doanh thu theo tháng.

## Công nghệ sử dụng

- **Backend:** Python 3.11, Flask, SQLAlchemy, Flask-Migrate, Marshmallow, Celery
- **Frontend:** HTML, CSS, JavaScript, Bootstrap 5, Chart.js
- **Database & Queue:** MySQL 8, Redis (session đăng nhập và broker cho Celery)
- **Bảo mật & Tiện ích:** Flask-WTF (CSRF), SMTP Email
- **Triển khai:** Docker, Docker Compose

## Cài đặt và khởi chạy

### Chạy với Docker Compose

Yêu cầu: [Docker](https://www.docker.com/) và Docker Compose.

```bash
git clone [https://github.com/gnuttt212/-gym-management.git](https://github.com/gnuttt212/-gym-management.git)
cd gym-management
cp .env.example .env
docker-compose up --build
```

Lệnh `docker-compose up --build` khởi chạy `mysql` và `redis`, chạy service one-shot `migrate` (`flask db upgrade`) rồi mới khởi chạy `web` và `worker` (Celery); service `worker` xử lý các tác vụ nền như gửi email xác nhận và phân công HLV.

Trong Docker Compose, các service `migrate`, `web` và `worker` tự ghi đè `DATABASE_URL`, `REDIS_HOST`, `REDIS_PORT` và `CELERY_BROKER_URL` sang hostname nội bộ (`mysql`, `redis`), nên `.env` tạo từ `.env.example` (vốn dùng `localhost` cho chạy trực tiếp) vẫn kết nối được trong container.

Sau khi khởi chạy, truy cập ứng dụng tại `http://localhost:5000`.

### Chạy trực tiếp trên máy (Development)

Yêu cầu: Python 3.11, MySQL 8 và Redis. Redis cần cho session đăng nhập và Celery worker.

```bash
pip install -r requirements.txt
cp .env.example .env
flask --app run.py db upgrade
python -m seeds.seed
python run.py
```

Chạy Celery worker ở terminal riêng:

```bash
celery -A app.workers.celery_app:celery_app worker --loglevel=info
```

Biến `CELERY_BROKER_URL` là tuỳ chọn; nếu để trống sẽ dùng mặc định `redis://<REDIS_HOST>:<REDIS_PORT>/0`.

Nếu database dev/test còn bảng hàng đợi cũ từ nhánh trước, bảng đó không bị xoá tự động và không ảnh hưởng việc tạo bảng; có thể xoá thủ công khi không còn dùng.

**Windows:** nên chạy Redis qua Docker/WSL/Memurai và chạy worker với `--pool=solo` (hoặc `--pool=threads`), ví dụ:

```bash
celery -A app.workers.celery_app:celery_app worker --loglevel=info --pool=solo
```

## Tài liệu liên quan

- Kiến trúc mã nguồn và quy chuẩn lập trình: xem tại [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
- Sơ đồ lớp và quan hệ thực thể: xem tại [docs/class-diagrams/README.md](docs/class-diagrams/README.md).
- Sơ đồ tuần tự: xem tại [docs/sequence-diagrams/README.md](docs/sequence-diagrams/README.md).
