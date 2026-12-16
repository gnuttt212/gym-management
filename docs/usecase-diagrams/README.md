# Tài liệu Phân tích Nghiệp vụ & Mô hình hóa Use Case
**Dự án:** Hệ thống Quản lý Phòng tập Gym

## 1. Tổng quan nghiệp vụ hệ thống
Hệ thống **Quản lý Phòng tập Gym** nhằm số hóa toàn bộ quy trình vận hành cốt lõi của phòng tập, bao gồm quản lý định danh khách hàng, bán mới và gia hạn gói tập qua hai kênh (trực tuyến và tại quầy), quản lý thu ngân và hóa đơn, phân công huấn luyện viên cá nhân, lập kế hoạch tập luyện tuân thủ quy định vận hành, quản trị tài khoản nhân viên và theo dõi số liệu kinh doanh.

**Trọng tâm kiến trúc nghiệp vụ đã thống nhất:**
- **Tách bạch Định danh (Tài khoản khách hàng) và Quyền lợi (Tư cách Hội viên):** Người dùng đăng ký tài khoản cá nhân trước; tư cách *Hội viên* chỉ được kích hoạt khi thanh toán gói tập thành công. Thiết kế nghiệp vụ này giúp tránh dữ liệu ảo, hỗ trợ gia hạn gói tập mượt mà và sẵn sàng mở rộng sang mô hình đa chi nhánh về sau.
- **Thanh toán ngay mới kích hoạt (Phương án 2):** Giao dịch mua mới hoặc gia hạn chỉ ghi nhận hoàn tất, xuất hóa đơn, lưu lịch sử thanh toán, gán huấn luyện viên và gửi email xác nhận sau khi thanh toán thành công.
- **Phân quyền rõ ràng theo vai trò:** Tách biệt rạch ròi giữa tác nghiệp tiếp nhận (Lễ tân), thu tiền và đối soát hóa đơn (Thu ngân), chuyên môn huấn luyện (Huấn luyện viên) và quản trị cấu hình/nhân sự/báo cáo tổng hợp (Quản trị viên).

## 2. Danh sách Actor và mô tả vai trò
### A. Primary Actors (Tác nhân chính)
- **Khách hàng (Customer):** Cá nhân đã đăng ký tài khoản định danh trên hệ thống (chưa mua gói tập hoặc gói tập đã hết hạn). Có quyền đăng nhập, cập nhật thông tin cá nhân cơ bản khi đăng ký và thực hiện đăng ký/gia hạn gói tập trực tuyến.
- **Hội viên (Member):** Kế thừa từ *Khách hàng* (*Generalization*: Hội viên là một Khách hàng đang sở hữu gói tập còn thời hạn). Ngoài các quyền của Khách hàng (đăng nhập, gia hạn gói tập), Hội viên được quyền xem kế hoạch tập luyện cá nhân do huấn luyện viên thiết lập.
- **Lễ tân (Receptionist):** Nhân viên trực quầy, tiếp nhận khách hàng đến đăng ký trực tiếp, hỗ trợ tạo/tra cứu tài khoản khách hàng và khởi tạo yêu cầu mua mới hoặc gia hạn gói tập tại quầy.
- **Bộ phận thu ngân (Cashier):** Nhân viên quản lý tài chính tại quầy, thực hiện thu tiền và xác nhận thanh toán cho các giao dịch đăng ký/gia hạn tại quầy, đồng thời tra cứu hóa đơn và lịch sử thanh toán của hội viên (không xem báo cáo thống kê tổng hợp).
- **Huấn luyện viên (Personal Trainer):** Nhân viên chuyên môn phụ trách các hội viên được phân công; thực hiện thiết lập và cập nhật kế hoạch tập luyện chi tiết cho từng hội viên.
- **Quản trị viên (Administrator):** Người quản lý vận hành hệ thống; thực hiện tạo và quản lý tài khoản nội bộ nhân viên, gán/điều chuyển huấn luyện viên thủ công, quản lí giá gói tập, quản lí danh mục bài tập, thiết lập quy định giới hạn ngày tập và xem báo cáo thống kê.

### B. External Systems (Hệ thống bên ngoài / Supporting Actors)
- **Payment Service:** Hệ thống trung gian bên ngoài tiếp nhận yêu cầu thanh toán online từ Khách hàng/Hội viên và phản hồi trạng thái giao dịch (thành công/thất bại).
- **Email Service:** Dịch vụ gửi thư điện tử bên ngoài thực hiện gửi email xác nhận tự động đến hộp thư của hội viên ngay khi giao dịch mua mới hoặc gia hạn gói tập hoàn tất.

## 3. Danh sách Business Rules (Quy tắc nghiệp vụ)
| Mã quy tắc | Nhóm nghiệp vụ | Nội dung quy tắc nghiệp vụ |
| ------ | ------ | ------ |
| **BR-01** | Định danh & Tài khoản | Thông tin đăng ký tài khoản khách hàng bắt buộc gồm: Họ tên, giới tính, năm sinh, số điện thoại và **Email** (dùng để nhận thông báo xác nhận). |
| **BR-02** | Kích hoạt Hội viên | Tư cách **Hội viên** chỉ được kích hoạt/duy trì khi giao dịch thanh toán gói tập (1, 3, 6 hoặc 12 tháng) ở trạng thái **Thành công**. |
| **BR-03** | Xuất hóa đơn & Email | Ngay khi thanh toán thành công (cả kênh trực tuyến lẫn xác nhận tại quầy), hệ thống tự động tạo hóa đơn, lưu lịch sử thanh toán và gửi email xác nhận cho hội viên. |
| **BR-04** | Tính thời hạn gói tập | Mua mới hoặc gia hạn khi gói cũ **đã hết hạn**: thời hạn tính từ ngày thanh toán thành công. Gia hạn khi gói cũ **còn hạn**: thời hạn gói mới được cộng dồn nối tiếp ngày hết hạn hiện tại. |
| **BR-05** | Phân công Huấn luyện viên | Khi tài khoản lần đầu kích hoạt tư cách Hội viên, hệ thống tự động gán **Huấn luyện viên đang phụ trách ít hội viên hoạt động nhất** (cân bằng tải). Quản trị viên có quyền gán hoặc điều chuyển HLV thủ công bất kỳ lúc nào. |
| **BR-06** | Vòng đời Kế hoạch tập | Huấn luyện viên chỉ được tạo/sửa kế hoạch tập cho Hội viên đang còn hạn gói tập và thuộc danh sách phụ trách của mình. Tại một thời điểm, mỗi Hội viên chỉ có **01 kế hoạch tập đang áp dụng**; các bản cũ được lưu vào lịch sử tập luyện. |
| **BR-07** | Giới hạn số ngày tập/tuần | Hệ thống đếm tổng số **ngày trong tuần duy nhất (không trùng lặp)** xuất hiện trong kế hoạch tập. Nếu tổng số ngày vượt quá mức tối đa do Quản trị viên quy định, hệ thống từ chối lưu và báo lỗi. Quy định mới không hồi tố với các lịch đã lưu trước đó. |
| **BR-08** | Ràng buộc dữ liệu bài tập | Trong kế hoạch tập, Số hiệp và Số lần/hiệp phải là số nguyên dương ($> 0$). Không được trùng cùng một bài tập trong cùng một ngày của tuần trên cùng một kế hoạch. |
| **BR-09** | Tính toàn vẹn Giá & Danh mục | Thay đổi giá gói tập chỉ áp dụng cho các giao dịch phát sinh từ thời điểm cập nhật trở đi (không ảnh hưởng hóa đơn đã thanh toán). Xóa bài tập khỏi danh mục là thao tác **ngừng áp dụng (ẩn)** khỏi các lịch mới, giữ nguyên dữ liệu trên các kế hoạch cũ. |
| **BR-10** | Phân quyền Thống kê | Chỉ **Quản trị viên** được xem 3 biểu đồ thống kê (hội viên đăng ký mới theo tháng, doanh thu theo tháng, số hội viên đang hoạt động). Thu ngân chỉ được tra cứu hóa đơn và lịch sử thanh toán chi tiết. |
| **BR-11** | Tài khoản nội bộ nhân viên | Chỉ **Quản trị viên** có quyền tạo, cập nhật thông tin, gán vai trò (Lễ tân, Thu ngân, Huấn luyện viên, Quản trị viên) và khóa/mở khóa tài khoản nhân viên nội bộ. Tài khoản bị khóa không thể đăng nhập hệ thống nhưng vẫn giữ nguyên dữ liệu lịch sử nghiệp vụ. |

## 4. Danh sách Use Case & Phân tích quan hệ UML
### A. Danh sách Use Case
| Mã UC | Tên Use Case | Actor tham gia | Mục tiêu & Mô tả nghiệp vụ |
| ------ | ------ | ------ | ------ |
| **UC-01** | Đăng ký tài khoản khách hàng | Khách hàng, Lễ tân | Tạo hồ sơ định danh cá nhân (bắt buộc có Email) trên hệ thống trước khi mua gói tập. |
| **UC-02** | Đăng nhập hệ thống | Tất cả Primary Actors | Xác thực tài khoản và điều hướng người dùng vào đúng phân hệ theo vai trò được cấp. |
| **UC-03** | Đăng ký gói tập trực tuyến | Khách hàng, Payment Service | Khách hàng chọn gói tập lần đầu và thanh toán online để trở thành Hội viên. |
| **UC-04** | Gia hạn gói tập trực tuyến | Khách hàng, Hội viên, Payment Service | Người dùng đã có tài khoản mua tiếp gói tập online khi gói sắp hết hạn hoặc đã hết hạn. |
| **UC-05** | Tiếp nhận đăng ký gói tập tại quầy | Lễ tân | Lễ tân tra cứu tài khoản khách hàng, chọn gói tập (mua mới/gia hạn) và tạo yêu cầu thu phí chuyển sang Thu ngân. |
| **UC-06** | Xác nhận thanh toán tại quầy | Bộ phận thu ngân | Thu ngân thu tiền mặt/chuyển khoản tại quầy và xác nhận hoàn tất giao dịch để kích hoạt/gia hạn gói tập. |
| **UC-07** | Tra cứu hóa đơn và lịch sử thanh toán | Bộ phận thu ngân | Xem thông tin chi tiết hóa đơn và lịch sử thanh toán của từng hội viên (bao gồm cả giao dịch trực tuyến và tại quầy). |
| **UC-08** | Tự động phân công huấn luyện viên | *(Hệ thống thực hiện)* | Tự động chọn và gán Huấn luyện viên có ít hội viên hoạt động nhất cho Hội viên mới kích hoạt lần đầu. |
| **UC-09** | Phân công huấn luyện viên thủ công | Quản trị viên | Quản trị viên chủ động chỉ định hoặc thay đổi Huấn luyện viên cá nhân cho một Hội viên. |
| **UC-10** | Thiết lập kế hoạch tập luyện | Huấn luyện viên | Tạo mới hoặc cập nhật lịch tập luyện chi tiết (bài tập, số hiệp, số lần/hiệp, ngày tập trong tuần) cho hội viên được phân công. |
| **UC-11** | Xem kế hoạch tập luyện cá nhân | Hội viên | Hội viên tra cứu giáo án và lịch tập luyện trong tuần hiện đang áp dụng của bản thân. |
| **UC-12** | Quản lí giá gói tập | Quản trị viên | Điều chỉnh đơn giá cho các kỳ hạn gói tập (1, 3, 6, 12 tháng) áp dụng cho các lượt đăng ký mới. |
| **UC-13** | Quản lí danh mục bài tập | Quản trị viên | Thêm bài tập mới, chỉnh sửa thông tin hoặc ngừng áp dụng bài tập trong thư viện của phòng tập. |
| **UC-14** | Giới hạn ngày tập | Quản trị viên | Thay đổi giới hạn số ngày tập tối đa trong một tuần dùng để kiểm soát khi lập lịch tập. |
| **UC-15** | Xem báo cáo thống kê | Quản trị viên | Theo dõi trực quan các biểu đồ: hội viên mới theo tháng, doanh thu theo tháng và số hội viên đang hoạt động. |
| **UC-15.1** | Thống kê hội viên đăng ký theo tháng | Quản trị viên | Xem biểu đồ và số liệu thống kê hội viên đăng ký mới theo từng tháng. |
| **UC-15.2** | Thống kê doanh thu theo tháng | Quản trị viên | Xem biểu đồ và số liệu tổng doanh thu từ hóa đơn đã thanh toán theo từng tháng. |
| **UC-15.3** | Thống kê hội viên đang hoạt động | Quản trị viên | Xem biểu đồ và số lượng hội viên có gói tập đang còn thời hạn. |
| **UC-16** | Gửi email xác nhận gói tập | Email Service | Tự động tạo hóa đơn, lưu lịch sử thanh toán và gửi email xác nhận đăng ký/gia hạn thành công cho hội viên. |
| **UC-17** | Quản lý tài khoản nội bộ nhân viên | Quản trị viên | Tạo tài khoản mới, phân quyền vai trò (Lễ tân, Thu ngân, Huấn luyện viên, Quản trị viên), cập nhật thông tin và khóa/mở khóa tài khoản nhân viên. |

### B. Phân tích quan hệ UML (`Generalization`, `<<include>>`, `<<extend>>`)
- **Generalization (`Hội viên` kế thừa `Khách hàng`):** Phản ánh chính xác quy tắc tách định danh và quyền lợi. Hội viên thừa hưởng toàn bộ hành vi của Khách hàng (`UC-02`, `UC-04`) và có thêm quyền chuyên biệt (`UC-11`).
- **Generalization (`UC-15.1`, `UC-15.2`, `UC-15.3` kế thừa `UC-15: Xem báo cáo thống kê`):** Ba biểu đồ thống kê chi tiết kế thừa từ hành vi xem báo cáo thống kê tổng quát.
- **`<<include>>` từ `UC-03`, `UC-04`, `UC-06` đến `UC-16` (Gửi email xác nhận gói tập):** Hành vi xuất hóa đơn, lưu lịch sử thanh toán và gửi email xác nhận là **bắt buộc** và được tái sử dụng giống hệt nhau mỗi khi giao dịch thanh toán thành công trên bất kỳ kênh nào.
- **`<<include>>` từ `UC-03` (Đăng ký gói tập trực tuyến) đến `UC-08` (Tự động phân công huấn luyện viên):** Vì `UC-03` là đăng ký gói tập lần đầu, việc tự động phân công HLV khi thanh toán xong luôn diễn ra bắt buộc.
- **`<<extend>>` từ `UC-08` (Tự động phân công huấn luyện viên) vào `UC-06` (Xác nhận thanh toán tại quầy):** Tại quầy, Thu ngân xác nhận thanh toán cho cả trường hợp mua mới lẫn gia hạn. Hành vi tự động phân công HLV chỉ mở rộng có điều kiện tại điểm mở rộng sau khi xác nhận thanh toán nếu *[Hội viên chưa được gán Huấn luyện viên]*.
- **`<<extend>>` từ `UC-01` (Đăng ký tài khoản khách hàng) vào `UC-05` (Tiếp nhận đăng ký gói tập tại quầy):** Khi khách đến quầy mua gói, nếu khách đã có tài khoản thì Lễ tân chỉ cần chọn gói; nếu *[Khách hàng chưa có tài khoản]*, Lễ tân mới thực hiện bổ sung bước tạo tài khoản khách hàng.

## 5. Mô tả chi tiết 4 Use Case được chọn (2 Core, 1 CRUD, 1 Báo cáo thống kê)

### Use Case 1 (Core 1): `UC-03` – Đăng ký gói tập trực tuyến
- **Actor:** Khách hàng (Primary), Payment Service (External), Email Service (External).
- **Điều kiện tiên quyết (Precondition):** Khách hàng đã có tài khoản và đã đăng nhập hệ thống (`UC-02`); tài khoản chưa từng kích hoạt gói tập.
- **Luồng sự kiện chính (Main Flow):**
  1. Khách hàng truy cập chức năng đăng ký gói tập trực tuyến.
  2. Hệ thống hiển thị danh sách các gói tập (1, 3, 6, 12 tháng) kèm bảng giá hiện hành.
  3. Khách hàng chọn gói tập mong muốn và xác nhận thanh toán.
  4. Hệ thống chuyển yêu cầu thanh toán sang **Payment Service**.
  5. Khách hàng hoàn tất thanh toán trên Payment Service; cổng thanh toán gửi phản hồi giao dịch **Thành công** về hệ thống.
  6. Hệ thống kích hoạt tư cách **Hội viên**, tính ngày bắt đầu và ngày hết hạn gói tập (`BR-04`).
  7. Hệ thống thực hiện **`UC-08: Tự động phân công huấn luyện viên`** (`BR-05`).
  8. Hệ thống thực hiện **`UC-16: Gửi email xác nhận gói tập`** (xuất hóa đơn, lưu lịch sử thanh toán và gửi email xác nhận) (`BR-03`).
- **Luồng thay thế (Alternative Flow):**
  - *3a. Khách hàng hủy trước khi thanh toán:* Hệ thống dừng giao dịch, giữ nguyên trạng thái tài khoản là *Khách hàng* và kết thúc use case.
  - *7a. Chưa có huấn luyện viên khả dụng:* Hệ thống vẫn kích hoạt gói tập, ghi nhận trạng thái chờ phân công HLV để Quản trị viên gán thủ công sau (`UC-09`) và tiếp tục bước 8.
- **Luồng ngoại lệ (Exception Flow):**
  - *5a. Thanh toán thất bại hoặc Khách hàng hủy giao dịch trên Payment Service:* Hệ thống ghi nhận giao dịch không thành công, giữ nguyên trạng thái tài khoản là *Khách hàng* (không tạo hóa đơn, không kích hoạt Hội viên) và thông báo để khách thử lại.
- **Kết quả sau cùng (Postcondition):** Tài khoản trở thành Hội viên đang hoạt động, có hóa đơn đã thanh toán, được gán HLV và nhận email xác nhận.

### Use Case 2 (Core 2): `UC-10` – Thiết lập kế hoạch tập luyện
- **Actor:** Huấn luyện viên (Primary).
- **Điều kiện tiên quyết (Precondition):** Huấn luyện viên đã đăng nhập (`UC-02`); Hội viên được chọn nằm trong danh sách phụ trách của HLV này và có gói tập đang còn hạn (`BR-06`).
- **Luồng sự kiện chính (Main Flow):**
  1. Huấn luyện viên chọn một Hội viên trong danh sách phụ trách và chọn chức năng lập/cập nhật kế hoạch tập luyện.
  2. Hệ thống tải danh mục bài tập đang áp dụng và quy định **giới hạn ngày tập** hiện hành (`BR-07`, `BR-09`).
  3. Huấn luyện viên thêm các hạng mục tập luyện gồm: chọn bài tập, nhập số hiệp, số lần/hiệp và chọn các ngày tập trong tuần.
  4. Huấn luyện viên nhấn **Lưu kế hoạch tập luyện**.
  5. Hệ thống kiểm tra tính hợp lệ của dữ liệu (`BR-08`) và đếm tổng số ngày tập duy nhất trong tuần (`BR-07`).
  6. Dữ liệu hợp lệ: nếu hội viên đã có kế hoạch cũ, hệ thống chuyển kế hoạch cũ sang trạng thái *Lịch sử*, lưu kế hoạch mới làm bản *Đang áp dụng* và thông báo thành công (`BR-06`).
- **Luồng thay thế (Alternative Flow):**
  - *1a. Gói tập của hội viên đã hết hạn:* Hệ thống từ chối thao tác lập/sửa kế hoạch, thông báo gói tập đã hết hạn và kết thúc use case (`BR-06`).
- **Luồng ngoại lệ (Exception Flow):**
  - *5a. Tổng số ngày tập duy nhất trong tuần vượt quá quy định tối đa:* Hệ thống chặn thao tác lưu, hiển thị cảnh báo số ngày tối đa cho phép và yêu cầu HLV điều chỉnh lại lịch (`BR-07`).
  - *5b. Số hiệp/số lần không hợp lệ hoặc trùng bài tập trong cùng một ngày:* Hệ thống báo lỗi chi tiết tại dòng vi phạm và yêu cầu nhập lại (`BR-08`).
- **Kết quả sau cùng (Postcondition):** Kế hoạch tập luyện mới có hiệu lực và hiển thị cho Hội viên xem (`UC-11`).

### Use Case 3 (CRUD): `UC-13` – Quản lí danh mục bài tập
- **Actor:** Quản trị viên (Primary).
- **Điều kiện tiên quyết (Precondition):** Quản trị viên đã đăng nhập hệ thống (`UC-02`).
- **Luồng sự kiện chính (Main Flow):**
  1. Quản trị viên truy cập chức năng **Quản lí danh mục bài tập**.
  2. Hệ thống hiển thị danh sách các bài tập hiện có trong thư viện kèm thông tin mô tả và trạng thái áp dụng (*Đang áp dụng* / *Ngừng áp dụng*).
  3. Quản trị viên chọn một trong các thao tác cập nhật: **Thêm bài tập mới**, **Chỉnh sửa bài tập** hoặc **Xóa bài tập**.
  4. *Thao tác Thêm mới / Chỉnh sửa:* Quản trị viên nhập tên bài tập, nhóm cơ/mô tả và nhấn **Lưu**; hệ thống kiểm tra tên bài tập không rỗng và không trùng lặp.
  5. *Thao tác Xóa:* Quản trị viên chọn bài tập cần xóa và xác nhận; hệ thống kiểm tra bài tập đã từng được sử dụng trong kế hoạch tập luyện nào chưa (`BR-09`). Nếu chưa từng sử dụng, hệ thống xóa hẳn khỏi cơ sở dữ liệu; nếu đã từng sử dụng, hệ thống chuyển trạng thái bài tập sang **Ngừng áp dụng** (ẩn khỏi danh sách chọn khi lập kế hoạch mới nhưng bảo toàn dữ liệu trên các kế hoạch cũ).
  6. Hệ thống cập nhật lại danh sách bài tập và thông báo thao tác thành công.
- **Luồng thay thế (Alternative Flow):**
  - *5a. Quản trị viên hủy hộp thoại xác nhận xóa:* Hệ thống giữ nguyên trạng thái bài tập và quay lại bước 2.
- **Luồng ngoại lệ (Exception Flow):**
  - *4a. Tên bài tập để trống hoặc trùng với bài tập đang tồn tại:* Hệ thống báo lỗi dữ liệu và yêu cầu nhập lại.
- **Kết quả sau cùng (Postcondition):** Danh mục bài tập được cập nhật chính xác (thêm mới, chỉnh sửa, xóa hẳn hoặc ẩn ngừng áp dụng) mà không làm sai lệch lịch sử tập luyện của hội viên.

### Use Case 4 (Báo cáo thống kê): `UC-15.2` – Thống kê doanh thu theo tháng
- **Actor:** Quản trị viên (Primary).
- **Điều kiện tiên quyết (Precondition):** Quản trị viên đã đăng nhập hệ thống (`UC-02`, `BR-10`).
- **Luồng sự kiện chính (Main Flow):**
  1. Quản trị viên truy cập phân hệ **Xem báo cáo thống kê**, chọn chức năng **Thống kê doanh thu theo tháng** và chọn năm cần tra cứu.
  2. Hệ thống truy vấn toàn bộ các hóa đơn có trạng thái **Đã thanh toán** trong năm được chọn (bao gồm cả giao dịch trực tuyến và tại quầy).
  3. Hệ thống gom nhóm dữ liệu theo từng tháng (từ tháng 1 đến tháng 12), tính tổng doanh thu mỗi tháng (gán giá trị `0` cho các tháng chưa phát sinh giao dịch) và tính tổng doanh thu cả năm.
  4. Hệ thống trả dữ liệu thống kê 12 tháng về giao diện hiển thị.
  5. Giao diện sử dụng thư viện **Chart.js** vẽ biểu đồ cột trực quan thể hiện biến động doanh thu từng tháng, đồng thời hiển thị bảng số liệu chi tiết kèm tổng doanh thu cả năm.
- **Luồng thay thế (Alternative Flow):**
  - *1a. Quản trị viên chưa chọn năm cụ thể:* Hệ thống tự động mặc định lấy năm hiện tại.
  - *2a. Năm được chọn chưa có hóa đơn thanh toán nào:* Hệ thống hiển thị thông báo *"Chưa có dữ liệu doanh thu trong năm đã chọn"* và biểu đồ có giá trị `0` cho cả 12 tháng.
- **Luồng ngoại lệ (Exception Flow):**
  - *2b. Lỗi truy vấn cơ sở dữ liệu:* Hệ thống hiển thị thông báo lỗi và cho phép quản trị viên tải lại báo cáo.
  - *5a. Thư viện Chart.js không thể tải hoặc khởi tạo biểu đồ:* Hệ thống vẫn hiển thị đầy đủ bảng số liệu chi tiết 12 tháng và thông báo không thể hiển thị biểu đồ.
- **Kết quả sau cùng (Postcondition):** Không làm thay đổi dữ liệu hệ thống; biểu đồ cột và bảng thống kê doanh thu theo tháng của năm được chọn hiển thị đầy đủ cho Quản trị viên.

## 6. Use Case Diagrams (Mermaid `usecase-beta`)

### Hình vẽ Astah UML

- [Sơ đồ tổng quan nghiệp vụ vận hành](usecase_system.png)
- [Sơ đồ phân hệ Quản trị hệ thống](usecase_admin.png)

### Sơ đồ 1: Tổng quan nghiệp vụ vận hành (Không bao gồm phân hệ Quản trị)

> Hình vẽ Astah: [Sơ đồ tổng quan nghiệp vụ vận hành](usecase_system.png)

```mermaid
usecase-beta
  direction LR
  actor Customer("Khách hàng")
  actor Member("Hội viên")
  actor Receptionist("Lễ tân")
  actor Cashier("Bộ phận thu ngân")
  actor PT("Huấn luyện viên")
  actor PaymentGW("Payment Service")
  actor EmailSys("Email Service")

  systemBoundary "Hệ thống Quản lý Phòng tập Gym - Phân hệ Vận hành"
    UC01("UC-01: Đăng ký tài khoản khách hàng")
    UC02("UC-02: Đăng nhập hệ thống")
    UC03("UC-03: Đăng ký gói tập trực tuyến")
    UC04("UC-04: Gia hạn gói tập trực tuyến")
    UC05("UC-05: Tiếp nhận đăng ký gói tập tại quầy")
    UC06("UC-06: Xác nhận thanh toán tại quầy")
    UC07("UC-07: Tra cứu hóa đơn và lịch sử thanh toán")
    UC08("UC-08: Tự động phân công huấn luyện viên")
    UC10("UC-10: Thiết lập kế hoạch tập luyện")
    UC11("UC-11: Xem kế hoạch tập luyện cá nhân")
    UC16("UC-16: Gửi email xác nhận gói tập")
  end

  %% Generalization
  Member --|> Customer

  %% Associations - Khách hàng & Hội viên
  Customer -- UC01
  Customer -- UC02
  Customer -- UC03
  Customer -- UC04
  Member -- UC11

  %% Associations - Nhân viên vận hành
  Receptionist -- UC01
  Receptionist -- UC02
  Receptionist -- UC05

  Cashier -- UC02
  Cashier -- UC06
  Cashier -- UC07

  PT -- UC02
  PT -- UC10

  %% Associations - External Systems
  UC03 -- PaymentGW
  UC04 -- PaymentGW
  UC16 -- EmailSys

  %% Include & Extend Relationships
  UC03 ..> : include UC08
  UC03 ..> : include UC16
  UC04 ..> : include UC16
  UC06 ..> : include UC16

  UC01 ..> : extend UC05
  UC08 ..> : extend UC06

  note for UC01 "Mở rộng UC-05 khi khách chưa có tài khoản"
  note for UC08 "Mở rộng UC-06 khi hội viên chưa có HLV"
```

### Sơ đồ 2: Phân hệ Quản trị hệ thống

> Hình vẽ Astah: [Sơ đồ phân hệ Quản trị hệ thống](usecase_admin.png)

```mermaid
usecase-beta
  actor Admin("Quản trị viên")

  systemBoundary "Phân hệ Quản trị hệ thống"
    UC02("UC-02: Đăng nhập hệ thống")
    UC09("UC-09: Phân công huấn luyện viên thủ công")
    UC12("UC-12: Quản lí giá gói tập")
    UC13("UC-13: Quản lí danh mục bài tập")
    UC14("UC-14: Giới hạn ngày tập")
    UC17("UC-17: Quản lý tài khoản nội bộ nhân viên")

    UC15("UC-15: Xem báo cáo thống kê")
    UC15_1("UC-15.1: Thống kê hội viên đăng ký theo tháng")
    UC15_2("UC-15.2: Thống kê doanh thu theo tháng")
    UC15_3("UC-15.3: Thống kê hội viên đang hoạt động")
  end

  Admin -- UC02
  Admin -- UC09
  Admin -- UC12
  Admin -- UC13
  Admin -- UC14
  Admin -- UC15
  Admin -- UC17

  %% Quan hệ Generalization: 3 báo cáo chi tiết kế thừa từ UC-15
  UC15_1 --|> UC15
  UC15_2 --|> UC15
  UC15_3 --|> UC15
```

## 7. Danh sách những giả định và vấn đề chưa được xác nhận
Để giữ đúng trọng tâm phạm vi đề tài hiện tại mà không làm phình to hệ thống, các điểm sau đang được giữ ở trạng thái **Giả định (Assumption) / Phạm vi mở rộng tương lai**:
- **Tự quản lý hồ sơ & mật khẩu:** Các tiện ích phụ trợ như *Quên mật khẩu*, *Đổi mật khẩu* hoặc *Người dùng tự cập nhật số điện thoại/email cá nhân* chưa đưa vào phạm vi cốt lõi.
- **Ngoại lệ gói tập:** Các tình huống phát sinh trong thực tế kinh doanh như *Bảo lưu gói tập (tạm dừng thời hạn)*, *Chuyển nhượng gói tập* hoặc *Hoàn tiền hủy gói* chưa nằm trong phạm vi hiện tại.
- **Mở rộng đa chi nhánh (Phase sau):** Khi nâng cấp sang mô hình chuỗi nhiều cơ sở, hệ thống chỉ cần bổ sung thuộc tính *Chi nhánh* vào giao dịch mua gói và hồ sơ Huấn luyện viên để lọc điều kiện trước khi chạy quy tắc cân bằng tải ở `UC-08`, giữ nguyên toàn bộ cấu trúc Use Case hiện có.