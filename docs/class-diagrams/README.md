# Sơ Đồ Lớp (Class Diagram) — Hệ thống Quản lý Phòng tập Gym

Mô tả cấu trúc các lớp thực thể, thuộc tính, phương thức và quan hệ giữa chúng. Sơ đồ đồng bộ với [Use Case & Phân tích Nghiệp vụ](../usecase-diagrams/README.md) và [Sơ đồ tuần tự](../sequence-diagrams/README.md).

> Cú pháp: Mermaid `classDiagram` — tương thích GitHub, GitLab và hầu hết trình render Markdown.

## Sơ đồ lớp tổng thể

```mermaid
classDiagram
direction TB

class BaseModel {
    <<abstract>>
    #int id
    #DateTime createdAt
    #DateTime updatedAt
}

class UserRoleEnum {
    <<enumeration>>
    ADMIN = 1
    CUSTOMER = 2
    MEMBER = 3
    RECEPTIONIST = 4
    CASHIER = 5
    TRAINER = 6
}

note for BaseModel "Mọi lớp entity đều kế thừa BaseModel (id PK, createdAt, updatedAt), trừ Trainer."

class User {
    <<entity>>
    -String fullName
    -String email
    -String passwordHash
    -String phone
    -String gender
    -int birthYear
    -UserRoleEnum role
    -String status
    +getById(int userId) User$
    +getByEmail(String email) User$
    +registerCustomer(String fullName, String email, String password, String phone, String gender, int birthYear) User$
    +authenticate(String email, String password) User$
    +activateMemberRole(int userId) User$
    +getStaffList() List~User~$
    +createStaff(String fullName, String email, String password, String phone, String gender, int birthYear, UserRoleEnum role) User$
    +updateStaff(int userId, UserRoleEnum role, String status) User$
}

class Trainer {
    <<entity>>
    -int userId
    -String specialty
    -int maxMembers
    -DateTime createdAt
    -DateTime updatedAt
    +getById(int userId) Trainer$
    +getAllWithActiveCounts(bool forUpdate) List~Tuple~$
    +ensureProfile(int userId, String specialty, int maxMembers) Trainer$
}

note for Trainer "userId là PK và đồng thời là FK -> User.id."

class Package {
    <<entity>>
    -String name
    -int durationMonths
    -Decimal price
    -String description
    -bool isActive
    +getActivePackages() List~Package~$
    +getAllPackages() List~Package~$
    +getById(int packageId) Package$
    +createPackage(String name, int durationMonths, Decimal price, String description) Package$
    +updatePackage(int packageId, String name, int durationMonths, Decimal price, String description, bool isActive) Package$
}

class Subscription {
    <<entity>>
    -int userId
    -int packageId
    -int trainerId
    -Date startDate
    -Date endDate
    -String status
    +getById(int subscriptionId, bool forUpdate) Subscription$
    +getLatestValidByMember(int memberId) Subscription$
    +hasActiveSubscription(int memberId) bool$
    +isMemberAssignedToTrainer(int memberId, int trainerId) bool$
    +createSubscription(int userId, int packageId, Date startDate, Date endDate, String status, int trainerId) Subscription$
    +assignTrainerAndActivate(int subscriptionId, int trainerId) bool$
    +activate(int subscriptionId) Subscription$
    +getPendingAssignmentList() List~Subscription~$
    +getNewMembersByMonth(int year) Map~int,int~$
    +countActiveMembers() int$
}

class Invoice {
    <<entity>>
    -int userId
    -int subscriptionId
    -Decimal amount
    -String paymentMethod
    -String paymentStatus
    -String transactionRef
    -JSON gatewayResponse
    +createInvoice(int userId, int subscriptionId, Decimal amount, String paymentMethod, String paymentStatus, String transactionRef, JSON gatewayResponse) Invoice$
    +existsByTransactionRef(String ref) bool$
    +getByMember(int memberId) List~Invoice~$
    +searchInvoices(String keyword, String status, Date dateFrom, Date dateTo) List~Invoice~$
    +getMonthlyRevenue(int year) Map~int,Decimal~$
}

class WorkoutPlan {
    <<entity>>
    -int memberId
    -int trainerId
    -Date createdDate
    -String status
    +getActiveByMember(int memberId) WorkoutPlan$
    +getHistoryByMember(int memberId) List~WorkoutPlan~$
    +archiveCurrentPlan(int memberId) int$
    +createPlan(int memberId, int trainerId) WorkoutPlan$
}

class WorkoutDetail {
    <<entity>>
    -int planId
    -int exerciseId
    -int sets
    -int reps
    -String dayOfWeek
    +getByPlanId(int planId) List~WorkoutDetail~$
    +bulkCreate(int planId, List~dict~ items) List~WorkoutDetail~$
    +isUsedInPlans(int exerciseId) bool$
}

class Exercise {
    <<entity>>
    -String name
    -String muscleGroup
    -String description
    -bool isActive
    +getActive() List~Exercise~$
    +getAll() List~Exercise~$
    +getById(int exerciseId) Exercise$
    +existsByName(String name, int excludeId) bool$
    +create(String name, String muscleGroup, String description) Exercise$
    +update(int exerciseId, String name, String muscleGroup, String description, bool isActive) Exercise$
    +deactivate(int exerciseId) Exercise$
    +delete(int exerciseId) bool$
}

class Setting {
    <<entity>>
    -String settingKey
    -String settingValue
    -String description
    +getValue(String key, String defaultValue) String$
    +getMaxWorkoutDays() int$
    +getAll() List~Setting~$
    +setValue(String key, String value, String description) Setting$
}

class Notification {
    <<entity>>
    -int userId
    -String channel
    -String type
    -String title
    -String content
    -JSON metaData
    -String status
    -bool isRead
    -String errorMessage
    -DateTime sentAt
    +createNotification(int userId, String channel, String notifType, String title, String content, JSON metaData) Notification$
    +updateStatus(int notificationId, String status, String errorMessage, DateTime sentAt) Notification$
    +getByUser(int userId, String channel) List~Notification~$
    +getFailedEmails() List~Notification~$
}

%% Inheritance
BaseModel <|-- User
BaseModel <|-- Package
BaseModel <|-- Subscription
BaseModel <|-- Invoice
BaseModel <|-- WorkoutPlan
BaseModel <|-- WorkoutDetail
BaseModel <|-- Exercise
BaseModel <|-- Setting
BaseModel <|-- Notification

%% Dependencies
User ..> UserRoleEnum : su dung

%% Identity and personnel
User "1" *-- "0..1" Trainer : ho so HLV
User "1" -- "0..*" Notification : nhan

%% Packages and payments
User "1" -- "0..*" Subscription : dang ky
Package "1" -- "0..*" Subscription : thuoc goi
Trainer "0..1" -- "0..*" Subscription : phu trach
Subscription "1" -- "0..1" Invoice : phat sinh
User "1" -- "0..*" Invoice : thanh toan

%% Workout plans
User "1" -- "0..*" WorkoutPlan : so huu
Trainer "1" -- "0..*" WorkoutPlan : thiet lap
WorkoutPlan "1" *-- "1..*" WorkoutDetail : bao gom
Exercise "1" -- "0..*" WorkoutDetail : thuoc bai tap
```

## Nhóm lớp nghiệp vụ

| Nhóm | Lớp | Trách nhiệm |
|---|---|---|
| Nền tảng | `BaseModel`, `UserRoleEnum` | Thuộc tính dùng chung (`id`, `createdAt`, `updatedAt`) và tập vai trò người dùng |
| Định danh | `User`, `Trainer` | Tài khoản khách hàng, hội viên, nhân viên; hồ sơ huấn luyện viên và phân quyền theo vai trò/trạng thái |
| Gói tập & thanh toán | `Package`, `Subscription`, `Invoice` | Danh mục gói tập, đăng ký/gia hạn gói, hóa đơn và doanh thu |
| Thông báo | `Notification` | Lưu vết thông báo gửi qua email/hệ thống và trạng thái gửi |
| Kế hoạch tập luyện | `WorkoutPlan`, `WorkoutDetail`, `Exercise` | Giáo án cá nhân, chi tiết bài tập theo ngày và danh mục bài tập |
| Cấu hình | `Setting` | Các tham số vận hành như giới hạn số ngày tập/tuần |

## Quan hệ chính

| Quan hệ | Multiplicity | Ý nghĩa |
|---|---|---|
| `BaseModel` ← các entity | Kế thừa | Các entity dùng chung `id`, `createdAt`, `updatedAt`; riêng `Trainer` tự quản lý khóa và thời gian |
| `User` → `UserRoleEnum` | Phụ thuộc | Vai trò người dùng được biểu diễn bằng enum |
| `User` – `Trainer` | 1 – 0..1 | Hồ sơ huấn luyện viên gắn với một tài khoản người dùng qua `userId` |
| `User` – `Notification` | 1 – 0..* | Một người dùng nhận nhiều thông báo |
| `User` – `Subscription` | 1 – 0..* | Một người dùng có thể đăng ký nhiều gói tập theo thời gian |
| `Package` – `Subscription` | 1 – 0..* | Mỗi gói tập được nhiều lượt đăng ký sử dụng |
| `Trainer` – `Subscription` | 0..1 – 0..* | Huấn luyện viên phụ trách nhiều hội viên; một gói có thể chưa được phân công |
| `Subscription` – `Invoice` | 1 – 0..1 | Một gói tập đã đăng ký phát sinh tối đa một hóa đơn |
| `User` – `Invoice` | 1 – 0..* | Một người dùng có thể có nhiều hóa đơn thanh toán |
| `User` – `WorkoutPlan` | 1 – 0..* | Hội viên sở hữu nhiều kế hoạch tập (bản cũ được lưu lịch sử) |
| `Trainer` – `WorkoutPlan` | 1 – 0..* | Huấn luyện viên thiết lập kế hoạch cho hội viên |
| `WorkoutPlan` – `WorkoutDetail` | 1 – 1..* | Kế hoạch gồm nhiều hạng mục bài tập (composition, xóa kèm) |
| `Exercise` – `WorkoutDetail` | 1 – 0..* | Một bài tập có thể xuất hiện trong nhiều hạng mục kế hoạch |

## Ghi chú triển khai

- `BaseModel` là lớp trừu tượng cung cấp khóa chính `id` cùng `createdAt`/`updatedAt`; tất cả entity kế thừa trừ `Trainer`.
- `Trainer` dùng `userId` làm khóa chính đồng thời là khóa ngoại tham chiếu `User.id`, tự lưu `createdAt`/`updatedAt`.
- `Setting` dùng `settingKey` làm khóa nghiệp vụ để tra cứu và cập nhật cấu hình.
- `User.passwordHash` lưu mật khẩu đã băm; vai trò được quản lý bằng `UserRoleEnum` (`ADMIN`, `CUSTOMER`, `MEMBER`, `RECEPTIONIST`, `CASHIER`, `TRAINER`).
- Các khóa ngoại trong tầng dữ liệu: `trainers.userId`, `subscriptions.userId`, `subscriptions.packageId`, `subscriptions.trainerId`, `invoices.userId`, `invoices.subscriptionId`, `notifications.userId`, `workout_plans.memberId`, `workout_plans.trainerId`, `workout_details.planId`, `workout_details.exerciseId`.
