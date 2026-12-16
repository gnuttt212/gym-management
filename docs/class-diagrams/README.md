# Sơ Đồ Lớp (Class Diagram) — Hệ thống Quản lý Phòng tập Gym

Mô tả cấu trúc các lớp thực thể, thuộc tính, phương thức và quan hệ giữa chúng. Sơ đồ đồng bộ với [Use Case & Phân tích Nghiệp vụ](../usecase-diagrams/README.md), [Sơ đồ tuần tự](../sequence-diagrams/README.md) và [Kiến trúc mã nguồn](../ARCHITECTURE.md).

> Cú pháp: Mermaid `classDiagram` — tương thích GitHub, GitLab và hầu hết trình render Markdown.

## Sơ đồ lớp tổng thể

```mermaid
classDiagram
  class User {
    -int userId
    -String fullName
    -String email
    -String password
    -String phone
    -String gender
    -int birthYear
    -String role
    -String status
    +registerCustomer(fullName : String, email : String, password : String, phone : String, gender : String, birthYear : int) User
    +authenticate(email : String, password : String) User
    +activateMemberRole(userId : int) boolean
    +manageStaffAccount(userId : int, role : String, status : String) boolean
  }

  class Trainer {
    -String specialty
    -int maxMembers
    +findOptimalTrainer(subscriptionDetails : Subscription) Trainer
    +getAssignedMembers(trainerId : int) List~User~
  }

  class Package {
    -int packageId
    -String name
    -int durationValue
    -String durationUnit
    -double price
    -String description
    -boolean isActive
    +getActivePackages() List~Package~
    +getPackageById(packageId : int) Package
    +updatePackagePrice(packageId : int, newPrice : double) boolean
  }

  class Subscription {
    -int subscriptionId
    -Date startDate
    -Date endDate
    -String status
    +createSubscription(userId : int, packageId : int, startDate : Date, endDate : Date, status : String) Subscription
    +getSubscriptionDetails(subscriptionId : int) Subscription
    +assignTrainer(subscriptionId : int, trainerId : int) boolean
    +checkActiveSubscription(memberId : int) boolean
  }

  class Invoice {
    -int invoiceId
    -double amount
    -String paymentMethod
    -String paymentStatus
    -JSON gatewayResponse
    -DateTime createdAt
    +createInvoice(userId : int, subscriptionId : int, amount : double, gatewayResponse : JSON) Invoice
    +getInvoicesByMember(memberId : int) List~Invoice~
    +getMonthlyRevenue(year : int) Map~Integer, Double~
  }

  class Notification {
    -int notificationId
    -String channel
    -String type
    -String title
    -Text content
    -JSON metaData
    -String status
    -boolean isRead
    -Text errorMessage
    -DateTime createdAt
    -DateTime sentAt
    +createNotification(userId : int, channel : String, type : String, title : String, content : String, metaData : JSON) Notification
    +markAsRead(notificationId : int) boolean
    +getUnreadByUser(userId : int) List~Notification~
    +getFailedNotifications() List~Notification~
  }

  class WorkoutPlan {
    -int planId
    -Date createdDate
    -String status
    +getActivePlanByMember(memberId : int) WorkoutPlan
    +archiveCurrentPlan(memberId : int) boolean
    +createWorkoutPlan(memberId : int, trainerId : int) int
  }

  class WorkoutDetail {
    -int detailId
    -int sets
    -int reps
    -String dayOfWeek
    +getDetailsByPlanId(planId : int) List~WorkoutDetail~
    +saveWorkoutDetails(planId : int, items : List~WorkoutDetail~) boolean
    +countUsageByExerciseId(exerciseId : int) int
  }

  class Exercise {
    -int exerciseId
    -String name
    -String muscleGroup
    -String description
    -boolean isActive
    +getActiveExercises() List~Exercise~
    +getAllExercises() List~Exercise~
    +createExercise(name : String, muscleGroup : String, description : String) Exercise
    +updateExercise(exerciseId : int, name : String, muscleGroup : String, description : String) boolean
    +deactivateExercise(exerciseId : int) boolean
    +deleteExercise(exerciseId : int) boolean
  }

  class Setting {
    -String settingKey
    -String settingValue
    -String description
    +getMaxWorkoutDays() int
    +updateSetting(key : String, value : String) boolean
  }

  %% Quan hệ kế thừa
  User <|-- Trainer

  %% Cụm Định danh, Thông báo, Gói tập & Thanh toán
  User "1" -- "0..*" Notification : nhận
  User "1" -- "0..*" Subscription : đăng ký
  Package "1" -- "0..*" Subscription : thuộc gói
  Trainer "0..1" -- "0..*" Subscription : phụ trách
  Subscription "1" -- "1" Invoice : xuất hóa đơn

  %% Cụm Kế hoạch tập luyện
  User "1" -- "0..*" WorkoutPlan : sở hữu
  Trainer "1" -- "0..*" WorkoutPlan : thiết lập
  WorkoutPlan "1" *-- "1..*" WorkoutDetail : bao gồm
  Exercise "1" -- "0..*" WorkoutDetail : thuộc bài tập
```

## Nhóm lớp nghiệp vụ

| Nhóm | Lớp | Trách nhiệm |
|---|---|---|
| Định danh | `User`, `Trainer` | Tài khoản khách hàng, hội viên, nhân viên; phân quyền theo vai trò và trạng thái |
| Gói tập & thanh toán | `Package`, `Subscription`, `Invoice` | Danh mục gói tập, đăng ký/gia hạn gói, hóa đơn và doanh thu |
| Thông báo | `Notification` | Lưu vết thông báo gửi qua email/hệ thống và trạng thái gửi |
| Kế hoạch tập luyện | `WorkoutPlan`, `WorkoutDetail`, `Exercise` | Giáo án cá nhân, chi tiết bài tập theo ngày và danh mục bài tập |
| Cấu hình | `Setting` | Các tham số vận hành như giới hạn số ngày tập/tuần |

## Quan hệ chính

| Quan hệ | Multiplicity | Ý nghĩa |
|---|---|---|
| `User` ← `Trainer` | Kế thừa | Huấn luyện viên là một loại người dùng, dùng chung khóa chính `user_id` |
| `User` – `Notification` | 1 – 0..* | Một người dùng nhận nhiều thông báo |
| `User` – `Subscription` | 1 – 0..* | Một người dùng có thể đăng ký nhiều gói tập theo thời gian |
| `Package` – `Subscription` | 1 – 0..* | Mỗi gói tập được nhiều lượt đăng ký sử dụng |
| `Trainer` – `Subscription` | 0..1 – 0..* | Huấn luyện viên phụ trách nhiều hội viên; một gói có thể chưa được phân công |
| `Subscription` – `Invoice` | 1 – 1 | Mỗi gói tập đã đăng ký có một hóa đơn tương ứng |
| `User` – `WorkoutPlan` | 1 – 0..* | Hội viên sở hữu nhiều kế hoạch tập (bản cũ được lưu lịch sử) |
| `Trainer` – `WorkoutPlan` | 1 – 0..* | Huấn luyện viên thiết lập kế hoạch cho hội viên |
| `WorkoutPlan` – `WorkoutDetail` | 1 – 1..* | Kế hoạch gồm nhiều hạng mục bài tập (composition, xóa kèm) |
| `Exercise` – `WorkoutDetail` | 1 – 0..* | Một bài tập có thể xuất hiện trong nhiều hạng mục kế hoạch |

## Ghi chú triển khai

- `Trainer` kế thừa `User` theo mô hình joined-table inheritance; bảng `trainers` dùng khóa chính `id` đồng thời là khóa ngoại tham chiếu `users.id`.
- Các model kế thừa `BaseModel` có thêm `id`, `created_at`, `updated_at`; riêng `Setting` dùng `setting_key` làm khóa chính tự nhiên.
- Trường `User.password` được lưu dưới dạng hash bằng `werkzeug.security`; vai trò được quản lý bằng `UserRoleEnum`.
- Các khóa ngoại trong tầng dữ liệu: `subscriptions.user_id`, `subscriptions.package_id`, `subscriptions.trainer_id`, `invoices.user_id`, `invoices.subscription_id`, `notifications.user_id`, `workout_plans.member_id`, `workout_plans.trainer_id`, `workout_details.plan_id`, `workout_details.exercise_id`.
