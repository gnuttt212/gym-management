# Sơ Đồ Tuần Tự (Sequence Diagrams) — Hệ thống Quản lý Phòng tập Gym

Mô tả chi tiết tương tác theo thời gian giữa Tác nhân (`Actor`), Giao diện (`View`), Bộ điều khiển (`Controller`) và các đối tượng nghiệp vụ (`Entity`) của hệ thống, đồng bộ với tài liệu [Use Case & Phân tích Nghiệp vụ](../usecase-diagrams/README.md) và 4 Use Case được chọn.

> Cú pháp: Mermaid `sequenceDiagram` — tương thích GitHub, GitLab và hầu hết trình render Markdown.

## Danh sách sơ đồ

| # | Use Case | Actor | Mô tả |
|---|----------|-------|-------|
| 1 | [UC-03: Đăng ký gói tập trực tuyến](#1-uc-03-đăng-ký-gói-tập-trực-tuyến) | Khách hàng, Payment Service, Message Queue, Email Service | Thanh toán trực tuyến → kích hoạt Hội viên, tạo Subscription, xuất hóa đơn, xếp hàng phân công HLV và gửi email xác nhận |
| 1.1 | [UC-08: Tự động phân công huấn luyện viên](#11-uc-08-tự-động-phân-công-huấn-luyện-viên) | Hệ thống | Worker tiêu thụ job `trainer.assign` để chọn HLV ít hội viên nhất |
| 2 | [UC-10: Thiết lập kế hoạch tập luyện](#2-uc-10-thiết-lập-kế-hoạch-tập-luyện) | Huấn luyện viên | Kiểm tra quyền theo gói tập, tải danh mục bài tập/giới hạn ngày và lưu kế hoạch tập |
| 3 | [UC-13: Quản lí danh mục bài tập](#3-uc-13-quản-lí-danh-mục-bài-tập) | Quản trị viên | Thêm, sửa, xóa hẳn hoặc chuyển *Ngừng áp dụng* (`BR-09`) |
| 4 | [UC-15.2: Thống kê doanh thu theo tháng](#4-uc-152-thống-kê-doanh-thu-theo-tháng) | Quản trị viên | Tổng hợp doanh thu 12 tháng từ hóa đơn đã thanh toán và vẽ biểu đồ Chart.js |

### Hình vẽ Astah UML

- [UC-03: Đăng ký gói tập trực tuyến](images/uc03-dang-ky-goi-tap-truc-tuyen.png)
- [UC-08: Tự động phân công huấn luyện viên](images/uc08-tu-dong-phan-cong-huan-luyen-vien.png)
- [UC-10: Thiết lập kế hoạch tập luyện](images/uc10-thiet-lap-ke-hoach-tap-luyen.png)

---

## 1. UC-03: Đăng ký gói tập trực tuyến

Khách hàng chọn gói tập và thanh toán qua **Payment Service**. Khi giao dịch thành công, trong cùng một transaction hệ thống kích hoạt tư cách Hội viên, tạo Subscription ở trạng thái `PENDING_ASSIGNMENT`, xuất hóa đơn `PAID`, ghi nhận Notification và đẩy job `trainer.assign` vào **Message Queue** để tự động phân công HLV (`UC-08`). Email xác nhận được gửi nền, lỗi gửi mail không hủy gói tập (`BR-02`, `BR-03`, `BR-04`, `BR-05`).

> Hình vẽ Astah: [UC-03 – Đăng ký gói tập trực tuyến](images/uc03-dang-ky-goi-tap-truc-tuyen.png)

```mermaid
sequenceDiagram
  actor Customer as Khách hàng
  participant View as PackageView<br/>«boundary»
  participant Ctrl as PackageController<br/>«control»
  participant Pkg as Package<br/>«entity»
  participant Payment as Payment Service<br/>«External System»
  participant User as User<br/>«entity»
  participant Sub as Subscription<br/>«entity»
  participant Inv as Invoice<br/>«entity»
  participant MQ as Message Queue<br/>«Infrastructure»
  participant Email as Email Service<br/>«External System»

  %% Nhịp 1: Tải danh sách gói tập
  Customer->>View: truy cập trang đăng ký gói tập
  activate View
  View->>Ctrl: GET /packages/register
  activate Ctrl
  Ctrl->>Pkg: getActivePackages()
  activate Pkg
  Pkg-->>Ctrl: activePackages
  deactivate Pkg
  Ctrl-->>View: hiển thị danh sách gói tập
  deactivate Ctrl
  deactivate View

  %% Nhịp 2: Chọn gói & khởi tạo thanh toán
  Customer->>View: chọn gói & nhấn thanh toán
  activate View
  View->>Ctrl: POST /packages/checkout(packageId)
  activate Ctrl
  Note right of Ctrl: Lấy userId từ session (không tin client)<br/>& kiểm tra CSRF token
  Ctrl->>Pkg: getById(packageId)
  activate Pkg
  Pkg-->>Ctrl: package
  deactivate Pkg
  Ctrl->>Payment: createPaymentUrl(userId, packageId, package.price)
  activate Payment
  Payment-->>Ctrl: paymentUrl
  deactivate Payment
  Ctrl-->>View: redirect(paymentUrl)
  deactivate Ctrl
  deactivate View

  %% Nhịp 3: Thanh toán & Callback
  Customer->>Payment: thực hiện thanh toán trực tuyến
  activate Payment
  Payment->>Ctrl: callback(status, userId, packageId, amount, transactionRef)
  deactivate Payment
  activate Ctrl

  Note right of Ctrl: Xác thực chữ ký callback và chống trùng<br/>bằng Invoice.existsByTransactionRef(transactionRef)

  alt status == "SUCCESS"
    Note over Ctrl,Inv: Trong cùng 1 db_transaction() — kích hoạt User,<br/>tạo Subscription (PENDING_ASSIGNMENT), tạo Invoice (PAID),<br/>ghi Notification (EMAIL, PENDING) và chèn job vào job_queue

    Ctrl->>User: activateMemberRole(userId)
    activate User
    User-->>Ctrl: user
    deactivate User

    Ctrl->>Sub: createSubscription(userId, packageId, ...)
    activate Sub
    Sub-->>Ctrl: sub
    deactivate Sub

    Ctrl->>Inv: createInvoice(userId, sub.id, amount, ...)
    activate Inv
    Inv-->>Ctrl: invoice
    deactivate Inv

    %% Worker tiêu thụ bất đồng bộ sau khi transaction commit
    Ctrl-)MQ: publish("trainer.assign", sub.id)
    activate MQ
    rect rgb(235, 243, 255)
      Note over MQ: ref — Tự động phân công<br/>huấn luyện viên (xem UC-08)
    end
    deactivate MQ

    Ctrl-)Email: sendEmail(user.email, title, content)
    activate Email
    deactivate Email
    Note right of Email: Chạy nền cập nhật Notification.updateStatus()<br/>thành SENT/FAILED — lỗi gửi mail không hủy gói (E2/E3)

    Ctrl->>View: renderSuccess(invoice, sub)
    activate View
    deactivate View
  else status == "FAILED" / "CANCELLED"
    Ctrl->>View: renderError("Thanh toán thất bại hoặc đã bị hủy")
    activate View
    deactivate View
  end
  deactivate Ctrl
```

### 1.1. UC-08: Tự động phân công huấn luyện viên

Sơ đồ tham chiếu được gọi bất đồng bộ từ UC-03 qua job `trainer.assign`. Worker chọn HLV đang phụ trách ít hội viên hoạt động nhất (`BR-05`); nếu hết HLV khả dụng thì giữ nguyên `PENDING_ASSIGNMENT` để Admin gán thủ công tại `UC-09`.

> Hình vẽ Astah: [UC-08 – Tự động phân công huấn luyện viên](images/uc08-tu-dong-phan-cong-huan-luyen-vien.png)

```mermaid
sequenceDiagram
  participant MQ as Message Queue<br/>«Infrastructure»
  participant Worker as TrainerAssignmentWorker<br/>«control»
  participant Sub as Subscription<br/>«entity»
  participant Trainer as Trainer<br/>«entity»

  MQ-)Worker: deliver("trainer.assign", subId)
  activate Worker

  Worker->>Sub: getById(subId)
  activate Sub
  Sub-->>Worker: sub
  deactivate Sub

  opt sub != null && sub.status == "PENDING_ASSIGNMENT"
    Worker->>Trainer: getAllWithActiveCounts()
    activate Trainer
    Trainer-->>Worker: trainerCounts
    deactivate Trainer

    Worker->>Worker: findOptimalTrainer(trainerCounts)
    Note right of Worker: BR-05 — lọc HLV ACTIVE, còn slot (chưa đạt maxMembers),<br/>chọn người ít hội viên nhất (khóa FOR UPDATE)

    alt trainer != null
      Worker->>Sub: assignTrainerAndActivate(subId, trainer.userId)
      activate Sub
      Sub-->>Worker: updated
      deactivate Sub
    else hết HLV khả dụng (B7.1 / B9.1)
      Note over Worker,Sub: Giữ nguyên PENDING_ASSIGNMENT, đóng job<br/>(không retry vô hạn) để Admin gán thủ công tại UC-09
    end
  end

  Worker-)MQ: ack()
  deactivate Worker
```

---

## 2. UC-10: Thiết lập kế hoạch tập luyện

Huấn luyện viên lập hoặc cập nhật kế hoạch tập luyện cho hội viên được phân công và còn hạn gói tập. Hệ thống kiểm tra quyền theo gói tập, giới hạn số ngày tập/tuần, lưu kế hoạch mới và chuyển kế hoạch cũ sang lịch sử (`BR-06`, `BR-07`, `BR-08`).

> Hình vẽ Astah: [UC-10 – Thiết lập kế hoạch tập luyện](images/uc10-thiet-lap-ke-hoach-tap-luyen.png)

```mermaid
sequenceDiagram
  actor PT as Huấn luyện viên
  participant View as WorkoutPlanView<br/>«boundary»
  participant Ctrl as WorkoutPlanController<br/>«control»
  participant Sub as Subscription<br/>«entity»
  participant Ex as Exercise<br/>«entity»
  participant Setting as Setting<br/>«entity»
  participant Plan as WorkoutPlan<br/>«entity»
  participant Detail as WorkoutDetail<br/>«entity»

  %% Nhịp 1: Chọn hội viên & tải biểu mẫu
  PT->>View: chọn hội viên cần lập kế hoạch tập
  activate View
  View->>Ctrl: GET /workout-plans/create(memberId)
  activate Ctrl

  Ctrl->>Sub: isMemberAssignedToTrainer(memberId, currentUser.id)
  activate Sub
  Sub-->>Ctrl: isAllowed
  deactivate Sub
  Note right of Sub: BR-06 — kiểm tra hội viên còn hạn gói<br/>(ACTIVE hoặc PENDING_ASSIGNMENT) và<br/>thuộc phụ trách của HLV đang đăng nhập

  alt isAllowed == true
    Ctrl->>Ex: getActive()
    activate Ex
    Ex-->>Ctrl: activeExercises
    deactivate Ex

    Ctrl->>Setting: getMaxWorkoutDays()
    activate Setting
    Setting-->>Ctrl: maxDays
    deactivate Setting

    Ctrl-->>View: renderPlanForm(activeExercises, maxDays)
  else isAllowed == false
    Ctrl-->>View: renderError("Không có quyền hoặc gói tập đã hết hạn")
  end
  deactivate Ctrl
  deactivate View

  %% Nhịp 2: Nhập bài tập & lưu kế hoạch
  loop còn bài tập cần thêm
    PT->>View: thêm bài tập, số hiệp, số lần, ngày tập
    activate View
    deactivate View
  end

  PT->>View: nhấn Lưu kế hoạch tập luyện
  activate View
  View->>Ctrl: POST /workout-plans/save(memberId, items)
  activate Ctrl

  Note right of Ctrl: Kiểm tra lại quyền BR-06 và lấy lại<br/>Setting.getMaxWorkoutDays() trên server<br/>trước khi validate (không tin dữ liệu client)
  Ctrl->>Ctrl: validatePlanItems(items, maxDays)

  alt dữ liệu hợp lệ (BR-07, BR-08)
    Note over Ctrl,Detail: Thực thi trong cùng 1 transaction
    Ctrl->>Plan: archiveCurrentPlan(memberId)
    activate Plan
    Plan-->>Ctrl: archivedCount
    deactivate Plan

    Ctrl->>Plan: createPlan(memberId, currentUser.id)
    activate Plan
    Plan-->>Ctrl: plan
    deactivate Plan

    Ctrl->>Detail: bulkCreate(plan.id, items)
    activate Detail
    Detail-->>Ctrl: details
    deactivate Detail

    Ctrl-->>View: renderSuccess("Lưu kế hoạch tập luyện thành công")
  else vượt số ngày tối đa hoặc dữ liệu lỗi
    Ctrl-->>View: renderValidationError(errors, items)
  end
  deactivate Ctrl
  deactivate View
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
