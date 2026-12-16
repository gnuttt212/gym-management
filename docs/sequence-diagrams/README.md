# Sơ Đồ Tuần Tự (Sequence Diagrams) — Hệ thống Quản lý Phòng tập Gym

Mô tả chi tiết tương tác theo thời gian giữa Tác nhân (`Actor`), Giao diện (`View`), Bộ điều khiển (`Controller`) và các đối tượng nghiệp vụ (`Entity`) của hệ thống, đồng bộ với tài liệu [Use Case & Phân tích Nghiệp vụ](../usecase-diagrams/README.md) và 4 Use Case được chọn.

> Cú pháp: Mermaid `sequenceDiagram` — tương thích GitHub, GitLab và hầu hết trình render Markdown.

## Danh sách sơ đồ

| # | Use Case | Actor | Mô tả |
|---|----------|-------|-------|
| 1 | [UC-03: Đăng ký gói tập trực tuyến](#1-uc-03-đăng-ký-gói-tập-trực-tuyến) | Khách hàng, Payment Service, Email Service | Thanh toán trực tuyến → kích hoạt Hội viên, tạo Subscription, xuất hóa đơn và gửi email xác nhận |
| 1.1 | [UC-08: Tự động phân công huấn luyện viên](#11-uc-08-tự-động-phân-công-huấn-luyện-viên) | Hệ thống | Sơ đồ tham chiếu được gọi từ UC-03 để chọn HLV ít hội viên nhất |
| 2 | [UC-10: Thiết lập kế hoạch tập luyện](#2-uc-10-thiết-lập-kế-hoạch-tập-luyện) | Huấn luyện viên | Kiểm tra hạn gói, tải danh mục bài tập/giới hạn ngày và lưu kế hoạch tập |
| 3 | [UC-13: Quản lí danh mục bài tập](#3-uc-13-quản-lí-danh-mục-bài-tập) | Quản trị viên | Thêm, sửa, xóa hẳn hoặc chuyển *Ngừng áp dụng* (`BR-09`) |
| 4 | [UC-15.2: Thống kê doanh thu theo tháng](#4-uc-152-thống-kê-doanh-thu-theo-tháng) | Quản trị viên | Tổng hợp doanh thu 12 tháng từ hóa đơn đã thanh toán và vẽ biểu đồ Chart.js |

### Hình vẽ Astah UML

- [UC-03: Đăng ký gói tập trực tuyến](images/uc03-dang-ky-goi-tap-truc-tuyen.png)
- [UC-08: Tự động phân công huấn luyện viên](images/uc08-tu-dong-phan-cong-huan-luyen-vien.png)
- [UC-10: Thiết lập kế hoạch tập luyện](images/uc10-thiet-lap-ke-hoach-tap-luyen.png)

---

## 1. UC-03: Đăng ký gói tập trực tuyến

Khách hàng chọn gói tập và thanh toán qua **Payment Service**. Khi giao dịch thành công, hệ thống kích hoạt tư cách Hội viên, tạo Subscription, tự động phân công HLV (`UC-08`), xuất hóa đơn và gửi email xác nhận (`BR-02`, `BR-03`, `BR-04`, `BR-05`).

> Hình vẽ Astah: [UC-03 – Đăng ký gói tập trực tuyến](images/uc03-dang-ky-goi-tap-truc-tuyen.png)

```mermaid
sequenceDiagram
    actor Customer as :Khách hàng
    participant View as :PackageView
    participant Controller as :PackageController
    participant Package as :Package
    participant PayGW as Payment Service<br/>(External System)
    participant User as :User
    participant Subscription as :Subscription
    participant Invoice as :Invoice
    participant EmailSys as Email Service<br/>(External System)

    Customer->>View: 1: truy cập trang đăng ký gói tập
    View->>Controller: 1.1: GET /packages/register
    Controller->>Package: 1.1.1: getActivePackages()
    Package-->>Controller: danh sách gói tập
    Controller-->>View: danh sách gói tập
    View-->>Customer: hiển thị danh sách gói tập

    Customer->>View: 2: chọn gói & nhấn thanh toán
    View->>Controller: 2.1: POST /packages/checkout(userId, packageId)
    Controller->>Package: 2.1.1: getPackageById(packageId)
    Package-->>Controller: packageInfo(gia, thoiHan)
    Controller->>PayGW: 2.1.2: createPaymentUrl(userId, packageId, gia)
    PayGW-->>Controller: paymentUrl: String
    Controller-->>View: redirect(paymentUrl)

    Customer->>PayGW: 3: thực hiện thanh toán trực tuyến
    PayGW->>Controller: 3.1: callback(status, userId, packageId, amount)

    alt status == "SUCCESS"
        Controller->>User: 3.1.1: activateMemberRole(userId)
        Controller->>Subscription: 3.1.2: createSubscription(userId, packageId, startDate, endDate)
        Subscription-->>Controller: subscriptionInfo

        Note over Controller, Subscription: ref: Tự động phân công huấn luyện viên (UC-08)

        Controller->>Invoice: 3.1.3: createInvoice(userId, subscriptionId, amount)
        Invoice-->>Controller: invoiceInfo
        Controller->>EmailSys: 3.1.4: sendConfirmationEmail(userEmail, invoiceInfo, subscriptionInfo)
        Controller-->>View: 3.1.5: hiển thị thông tin thành công()
    else status == "FAILED"
        Controller-->>View: 3.1.6: thanh toán thất bại hoặc đã bị hủy()
    end
```

### 1.1. UC-08: Tự động phân công huấn luyện viên

Sơ đồ tham chiếu được gọi từ bước `3.1.2` của UC-03. Hệ thống chọn HLV đang phụ trách ít hội viên hoạt động nhất (`BR-05`).

> Hình vẽ Astah: [UC-08 – Tự động phân công huấn luyện viên](images/uc08-tu-dong-phan-cong-huan-luyen-vien.png)

```mermaid
sequenceDiagram
    participant Controller as :PackageController
    participant Worker as :TrainerAssignmentWorker
    participant Subscription as :Subscription
    participant Trainer as :Trainer

    Controller->>Worker: 1: assignTrainerAsync(subscriptionId)
    Worker->>Subscription: 1.1: getSubscriptionDetails(subscriptionId)
    Subscription-->>Worker: subscriptionDetails
    Worker->>Trainer: 1.2: findOptimalTrainer(subscriptionDetails)
    Trainer-->>Worker: trainerInfo

    opt trainerInfo != null
        Worker->>Trainer: 1.3: assignTrainer(subscriptionId, trainerId)
    end
```

---

## 2. UC-10: Thiết lập kế hoạch tập luyện

Huấn luyện viên lập hoặc cập nhật kế hoạch tập luyện cho hội viên được phân công và còn hạn gói tập. Hệ thống kiểm tra dữ liệu, giới hạn số ngày tập/tuần, lưu kế hoạch mới và chuyển kế hoạch cũ sang lịch sử (`BR-06`, `BR-07`, `BR-08`).

> Hình vẽ Astah: [UC-10 – Thiết lập kế hoạch tập luyện](images/uc10-thiet-lap-ke-hoach-tap-luyen.png)

```mermaid
sequenceDiagram
    actor PT as :Huấn luyện viên
    participant View as :WorkoutPlanView
    participant Controller as :WorkoutPlanController
    participant Subscription as :Subscription
    participant Exercise as :Exercise
    participant Setting as :Setting
    participant WorkoutPlan as :WorkoutPlan
    participant WorkoutDetail as :WorkoutDetail

    PT->>View: 1: chọn hội viên cần lập kế hoạch tập()
    View->>Controller: 1.1: GET /workout-plans/create(memberId)
    Controller->>Subscription: 2: checkActiveSubscription(memberId)
    Subscription-->>Controller: isActive: Boolean

    alt isActive == true
        Controller->>Exercise: 3: getActiveExercises()
        Exercise-->>Controller: danh sách bài tập
        Controller->>Setting: 4: getMaxWorkoutDays()
        Setting-->>Controller: maxDays: int
        Controller-->>View: 1.1.1: hiển thị form lập kế hoạch

        loop còn bài tập thêm
            PT->>View: 5: chọn bài tập, nhập số hiệp, số lần, ngày tập
        end

        PT->>View: 6: nhấn Lưu kế hoạch tập luyện
        View->>Controller: 6.1: POST /workout-plans/save(memberId, items)
        Controller->>Controller: 6.1.1: validatePlanData(items, maxDays)

        alt Dữ liệu hợp lệ và số ngày duy nhất không vượt maxDays
            Controller->>WorkoutPlan: 7: archiveCurrentPlan(memberId)
            WorkoutPlan-->>Controller: archived
            Controller->>WorkoutPlan: 8: createWorkoutPlan(memberId, trainerId)
            WorkoutPlan-->>Controller: planId
            Controller->>WorkoutDetail: 9: saveWorkoutDetails(planId, items)
            Controller-->>View: 6.1.2: Thiết lập kế hoạch tập luyện thành công
        else vượt quá số ngày tối đa hoặc dữ liệu không hợp lệ
            Controller-->>View: 6.1.3: Hiển thị lỗi
        end
    else isActive == false
        Controller-->>View: 1.1.2: Gói tập của hội viên đã hết hạn
    end
```

---

## 3. UC-13: Quản lí danh mục bài tập

Quản trị viên xem danh mục, thêm mới, chỉnh sửa hoặc xóa bài tập. Khi xóa, hệ thống kiểm tra bài tập đã từng được dùng hay chưa: chưa dùng thì xóa hẳn, đã dùng thì chuyển sang *Ngừng áp dụng* (`BR-09`).

```mermaid
sequenceDiagram
    actor Admin as :Quản trị viên
    participant View as :ExerciseView
    participant Controller as :ExerciseController
    participant Exercise as :Exercise
    participant WorkoutDetail as :WorkoutDetail

    Admin->>View: 1: truy cập Quản lí danh mục bài tập
    View->>Controller: 1.1: GET /exercises
    Controller->>Exercise: 1.1.1: getAllExercises()
    Exercise-->>Controller: danh sách bài tập
    Controller-->>View: danh sách bài tập
    View-->>Admin: 2: hiển thị danh sách (Đang áp dụng / Ngừng áp dụng)

    alt Thêm mới / Chỉnh sửa
        Admin->>View: 3: nhập tên, nhóm cơ, mô tả & nhấn Lưu
        View->>Controller: 3.1: POST /exercises hoặc /exercises/{id}/edit

        alt Thêm mới
            Controller->>Exercise: 3.1.1: createExercise(name, muscleGroup, description)
        else Chỉnh sửa
            Controller->>Exercise: 3.1.2: updateExercise(exerciseId, name, muscleGroup, description)
        end

        Exercise-->>Controller: exerciseInfo

        alt Tên rỗng hoặc bị trùng
            Controller-->>View: 3.1.3: thông báo lỗi dữ liệu
            View-->>Admin: yêu cầu nhập lại
        else Hợp lệ
            Controller-->>View: 3.1.4: cập nhật danh sách & thông báo thành công
            View-->>Admin: hiển thị danh sách mới
        end
    else Xóa bài tập
        Admin->>View: 4: chọn bài tập cần xóa & xác nhận
        View->>Controller: 4.1: POST /exercises/{id}/delete
        Controller->>WorkoutDetail: 4.1.1: countUsageByExerciseId(exerciseId)
        WorkoutDetail-->>Controller: usageCount: int

        alt usageCount == 0
            Controller->>Exercise: 4.1.2: deleteExercise(exerciseId)
        else usageCount > 0
            Controller->>Exercise: 4.1.3: deactivateExercise(exerciseId)
        end

        Controller-->>View: 4.1.4: cập nhật danh sách & thông báo thành công
        View-->>Admin: hiển thị danh sách mới
    end
```

---

## 4. UC-15.2: Thống kê doanh thu theo tháng

Quản trị viên chọn năm cần tra cứu. Hệ thống tổng hợp doanh thu 12 tháng từ các hóa đơn **Đã thanh toán**, gán `0` cho tháng chưa phát sinh giao dịch và hiển thị bảng số liệu kèm biểu đồ cột bằng **Chart.js** (`BR-10`).

```mermaid
sequenceDiagram
    actor Admin as :Quản trị viên
    participant View as :ReportView<br/>(Chart.js)
    participant Controller as :ReportController
    participant Invoice as :Invoice

    Admin->>View: 1: truy cập Thống kê doanh thu theo tháng
    Admin->>View: 1.1: chọn năm cần tra cứu
    View->>Controller: 1.2: GET /reports/revenue?year={year}
    Controller->>Invoice: 2: getMonthlyRevenue(year)
    Invoice-->>Controller: doanh thu 12 tháng (Map)

    alt Lỗi truy vấn cơ sở dữ liệu
        Controller-->>View: 2.1: thông báo lỗi truy vấn
        View-->>Admin: hiển thị lỗi & nút tải lại báo cáo
    else Truy vấn thành công
        Controller->>Controller: 3: gom nhóm T1..T12, gán 0 cho tháng trống, tính tổng năm

        alt Năm chưa có hóa đơn thanh toán nào
            Note over Controller: 12 tháng = 0, tổng năm = 0
        end

        Controller-->>View: 4: dữ liệu 12 tháng & tổng doanh thu năm
        View->>View: 5: hiển thị bảng số liệu & vẽ biểu đồ cột bằng Chart.js

        alt Chart.js không thể tải hoặc khởi tạo
            View-->>Admin: hiển thị bảng số liệu & thông báo không thể hiển thị biểu đồ
        else Khởi tạo thành công
            View-->>Admin: hiển thị biểu đồ cột, bảng số liệu & tổng doanh thu năm
        end
    end
```

---

## Ký hiệu

| Ký hiệu | Ý nghĩa |
|---|---|
| `─>>` | Gọi đồng bộ (request / call) |
| `-->>` | Phản hồi (response / return) |
| `alt/else` | Nhánh điều kiện / ngoại lệ |
| `opt` | Khối tùy chọn |
| `loop` | Khối lặp |
| `Note` | Chú thích điều kiện tiên quyết, Business Rule hoặc sơ đồ tham chiếu |
