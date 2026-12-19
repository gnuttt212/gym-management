# Tài liệu Phân tích Nghiệp vụ & Mô hình hóa Use Case
**Dự án:** Hệ thống Quản lý Phòng tập Gym

## 1. Tổng quan nghiệp vụ hệ thống
Hệ thống **Quản lý Phòng tập Gym** nhằm số hóa toàn bộ quy trình vận hành cốt lõi của phòng tập, bao gồm quản lý định danh khách hàng, bán mới và gia hạn gói tập qua hai kênh (trực tuyến và tại quầy), quản lý thu ngân và hóa đơn, phân công huấn luyện viên cá nhân, lập kế hoạch tập luyện tuân thủ quy định vận hành, quản trị tài khoản nhân viên và theo dõi số liệu kinh doanh.

**Trọng tâm kiến trúc nghiệp vụ đã thống nhất:**
- **Tách bạch Định danh (Tài khoản khách hàng) và Quyền lợi (Tư cách Hội viên):** Người dùng đăng ký tài khoản cá nhân trước; tư cách *Hội viên* chỉ được kích hoạt khi thanh toán gói tập thành công. Thiết kế nghiệp vụ này giúp tránh dữ liệu ảo, hỗ trợ gia hạn gói tập mượt mà và sẵn sàng mở rộng sang mô hình đa chi nhánh về sau.
- **Thanh toán ngay mới kích hoạt (Phương án 2):** Giao dịch mua mới hoặc gia hạn chỉ ghi nhận hoàn tất gói tập (đăng ký mới: *Chờ phân công HLV*; gia hạn khi đã có HLV: giữ nguyên HLV & *Đang hoạt động*), xuất hóa đơn lưu giá snapshot và lưu lịch sử thanh toán sau khi thanh toán thành công; đồng thời kích hoạt bất đồng bộ hai tác vụ nền là tự động phân công huấn luyện viên (`UC-08`) và gửi email xác nhận (`UC-16`).
- **Phân quyền rõ ràng theo vai trò:** Tách biệt rạch ròi giữa tác nghiệp tiếp nhận (Lễ tân), thu tiền và đối soát hóa đơn (Thu ngân), chuyên môn huấn luyện (Huấn luyện viên) và quản trị cấu hình/nhân sự/báo cáo tổng hợp (Quản trị viên).

## 2. Danh sách Actor và mô tả vai trò
### A. Primary Actors (Tác nhân chính)
- **Khách hàng (Customer):** Cá nhân đã đăng ký tài khoản định danh trên hệ thống (chưa mua gói tập hoặc gói tập đã hết hạn). Có quyền đăng nhập, cập nhật thông tin cá nhân cơ bản khi đăng ký và thực hiện đăng ký/gia hạn gói tập trực tuyến.
- **Hội viên (Member):** Kế thừa từ *Khách hàng* (*Generalization*: Hội viên là một Khách hàng đang sở hữu gói tập còn thời hạn). Ngoài các quyền của Khách hàng (đăng nhập, gia hạn gói tập), Hội viên được quyền xem kế hoạch tập luyện cá nhân do huấn luyện viên thiết lập.
- **Lễ tân (Receptionist):** Nhân viên trực quầy, tiếp nhận khách hàng đến đăng ký trực tiếp, hỗ trợ tạo/tra cứu tài khoản khách hàng và khởi tạo yêu cầu mua mới hoặc gia hạn gói tập tại quầy.
- **Bộ phận thu ngân (Cashier):** Nhân viên quản lý tài chính tại quầy, thực hiện thu tiền và xác nhận thanh toán cho các giao dịch đăng ký/gia hạn tại quầy, đồng thời tra cứu hóa đơn và lịch sử thanh toán của hội viên (không xem báo cáo thống kê tổng hợp).
- **Huấn luyện viên (Personal Trainer):** Nhân viên chuyên môn phụ trách các hội viên được phân công; thực hiện thiết lập và cập nhật kế hoạch tập luyện chi tiết cho từng hội viên.
- **Quản trị viên (Administrator):** Người quản lý vận hành hệ thống; thực hiện tạo và quản lý tài khoản nội bộ nhân viên, gán/điều chuyển huấn luyện viên thủ công (bao gồm các gói tập đang *Chờ phân công HLV*), quản lí giá gói tập, quản lí danh mục bài tập, thiết lập quy định giới hạn ngày tập và xem báo cáo thống kê.

### B. External Systems (Hệ thống bên ngoài / Supporting Actors)
- **Payment Service:** Hệ thống trung gian bên ngoài tiếp nhận yêu cầu thanh toán online từ Khách hàng/Hội viên và phản hồi trạng thái giao dịch (thành công/thất bại).
- **Email Service:** Dịch vụ gửi thư điện tử bên ngoài thực hiện gửi email xác nhận bất đồng bộ đến hộp thư của hội viên ngay sau khi giao dịch thanh toán và hóa đơn đã được ghi nhận thành công.

## 3. Danh sách Business Rules (Quy tắc nghiệp vụ)
| Mã quy tắc | Nhóm nghiệp vụ | Nội dung quy tắc nghiệp vụ |
| ------ | ------ | ------ |
| **BR-01** | Định danh & Tài khoản | Thông tin đăng ký tài khoản khách hàng bắt buộc gồm: Họ tên, giới tính, năm sinh, số điện thoại và **Email** (dùng để nhận thông báo xác nhận). |
| **BR-02** | Kích hoạt Hội viên | Tư cách **Hội viên** chỉ được kích hoạt/duy trì khi giao dịch thanh toán gói tập đang áp dụng (ví dụ: 1, 3, 6, 12 tháng) ở trạng thái **Thành công**. |
| **BR-03** | Xuất hóa đơn & Email | (1) Ngay khi thanh toán thành công (cả kênh trực tuyến lẫn xác nhận tại quầy), hệ thống lập **01 hóa đơn *Đã thanh toán*** kèm giá snapshot và lưu lịch sử thanh toán trong cùng giao dịch dữ liệu (mỗi gói đăng ký có tối đa 01 hóa đơn; thanh toán lỗi/hủy không sinh hóa đơn). (2) Hệ thống ghi nhận yêu cầu gửi email (*Chờ gửi*) và gửi **bất đồng bộ** qua `UC-16` có giới hạn số lần thử lại; lỗi gửi email không hủy gói tập hay hóa đơn. |
| **BR-04** | Tính thời hạn gói tập | Mua mới hoặc gia hạn khi gói cũ **đã hết hạn**: thời hạn tính từ ngày thanh toán thành công. Gia hạn khi gói cũ **còn hạn**: thời hạn gói mới được cộng dồn nối tiếp ngày hết hạn hiện tại. |
| **BR-05** | Phân công Huấn luyện viên | Khi tài khoản lần đầu kích hoạt tư cách Hội viên, hệ thống tự động gán **Huấn luyện viên đang hoạt động, chưa đạt số hội viên tối đa cho phép và phụ trách ít hội viên hoạt động nhất** (cân bằng tải). Quá trình tự động phân công chạy **bất đồng bộ** ở nền; nếu chưa gán xong hoặc toàn bộ HLV đều đầy, gói tập giữ trạng thái *Chờ phân công HLV* (vẫn được tính là còn hạn gói) để Quản trị viên phân công thủ công tại `UC-09`. Quản trị viên có quyền gán hoặc điều chuyển HLV thủ công bất kỳ lúc nào. |
| **BR-06** | Vòng đời Kế hoạch tập | Huấn luyện viên chỉ được tạo/sửa kế hoạch tập cho Hội viên đang còn hạn gói tập và thuộc danh sách phụ trách của mình. Tại một thời điểm, mỗi Hội viên chỉ có **01 kế hoạch tập đang áp dụng**; các bản cũ được lưu vào lịch sử tập luyện. |
| **BR-07** | Giới hạn số ngày tập/tuần | Hệ thống đếm tổng số **ngày trong tuần duy nhất (không trùng lặp)** xuất hiện trong kế hoạch tập. Nếu tổng số ngày vượt quá mức tối đa do Quản trị viên quy định, hệ thống từ chối lưu và báo lỗi. Quy định mới không hồi tố với các lịch đã lưu trước đó. |
| **BR-08** | Ràng buộc dữ liệu bài tập | Trong kế hoạch tập, Số hiệp và Số lần/hiệp phải là số nguyên dương ($> 0$). Không được trùng cùng một bài tập trong cùng một ngày của tuần trên cùng một kế hoạch. |
| **BR-09** | Tính toàn vẹn Giá & Danh mục | Thay đổi giá gói tập chỉ áp dụng cho các giao dịch phát sinh từ thời điểm cập nhật trở đi (không ảnh hưởng hóa đơn đã thanh toán). Xóa bài tập khỏi danh mục là thao tác **ngừng áp dụng (ẩn)** khỏi các lịch mới, giữ nguyên dữ liệu trên các kế hoạch cũ. |
| **BR-10** | Phân quyền Thống kê | Chỉ **Quản trị viên** được xem 3 biểu đồ thống kê (hội viên đăng ký mới theo tháng, doanh thu theo tháng, số hội viên đang hoạt động). Thu ngân chỉ được tra cứu hóa đơn và lịch sử thanh toán chi tiết. |
| **BR-11** | Tài khoản nội bộ nhân viên | Chỉ **Quản trị viên** có quyền tạo, cập nhật thông tin, gán vai trò (Lễ tân, Thu ngân, Huấn luyện viên, Quản trị viên) và khóa/mở khóa tài khoản nhân viên nội bộ. Tài khoản bị khóa không thể đăng nhập hệ thống nhưng vẫn giữ nguyên dữ liệu lịch sử nghiệp vụ. Khi chuyển vai trò nhân viên từ Huấn luyện viên sang vai trò khác, dữ liệu phân công và kế hoạch tập luyện lịch sử vẫn được bảo toàn. |

## 4. Danh sách Use Case & Phân tích quan hệ UML
### A. Danh sách Use Case
| Mã UC | Tên Use Case | Actor tham gia | Mục tiêu & Mô tả nghiệp vụ |
| ------ | ------ | ------ | ------ |
| **UC-01** | Đăng ký tài khoản khách hàng | Khách hàng, Lễ tân | Tạo hồ sơ định danh cá nhân (bắt buộc có Email) trên hệ thống trước khi mua gói tập. |
| **UC-02** | Đăng nhập hệ thống | Tất cả Primary Actors | Xác thực tài khoản và điều hướng người dùng vào đúng phân hệ theo vai trò được cấp. |
| **UC-03** | Đăng ký gói tập trực tuyến | Khách hàng, Payment Service | Khách hàng chưa từng thanh toán thành công gói tập nào chọn gói lần đầu và thanh toán online để trở thành Hội viên. |
| **UC-04** | Gia hạn gói tập trực tuyến | Khách hàng, Hội viên, Payment Service | Người dùng đã có tài khoản và từng mua gói tập mua tiếp gói online khi gói sắp hết hạn hoặc đã hết hạn. |
| **UC-05** | Tiếp nhận đăng ký gói tập tại quầy | Lễ tân | Lễ tân tra cứu tài khoản khách hàng, chọn gói tập (mua mới/gia hạn) và tạo yêu cầu thu phí chuyển sang Thu ngân. |
| **UC-06** | Xác nhận thanh toán tại quầy | Bộ phận thu ngân | Thu ngân thu tiền mặt/chuyển khoản tại quầy, xác nhận hoàn tất giao dịch và lập hóa đơn để kích hoạt/gia hạn gói tập. |
| **UC-07** | Tra cứu hóa đơn và lịch sử thanh toán | Bộ phận thu ngân | Xem thông tin chi tiết hóa đơn và lịch sử thanh toán của từng hội viên (bao gồm cả giao dịch trực tuyến và tại quầy). |
| **UC-08** | Tự động phân công huấn luyện viên | *(Hệ thống thực hiện)* | Kích hoạt bất đồng bộ sau thanh toán lần đầu; chỉ chọn và gán Huấn luyện viên đang hoạt động, chưa đạt giới hạn số hội viên tối đa và ít hội viên hoạt động nhất. |
| **UC-09** | Phân công huấn luyện viên thủ công | Quản trị viên | Quản trị viên chủ động chỉ định hoặc thay đổi Huấn luyện viên cá nhân cho một Hội viên (bao gồm xử lý các gói tập đang ở trạng thái *Chờ phân công HLV* khi `UC-08` không còn HLV khả dụng). |
| **UC-10** | Thiết lập kế hoạch tập luyện | Huấn luyện viên | Tạo mới hoặc cập nhật lịch tập luyện chi tiết (bài tập, số hiệp, số lần/hiệp, ngày tập trong tuần) cho hội viên được phân công. |
| **UC-11** | Xem kế hoạch tập luyện cá nhân | Hội viên | Hội viên tra cứu giáo án và lịch tập luyện trong tuần hiện đang áp dụng của bản thân. |
| **UC-12** | Quản lí giá gói tập | Quản trị viên | Điều chỉnh đơn giá cho các kỳ hạn gói tập (ví dụ: 1, 3, 6, 12 tháng) áp dụng cho các lượt đăng ký mới. |
| **UC-13** | Quản lí danh mục bài tập | Quản trị viên | Thêm bài tập mới, chỉnh sửa thông tin hoặc ngừng áp dụng bài tập trong thư viện của phòng tập. |
| **UC-14** | Giới hạn ngày tập | Quản trị viên | Thay đổi giới hạn số ngày tập tối đa trong một tuần dùng để kiểm soát khi lập lịch tập. |
| **UC-15** | Xem báo cáo thống kê | Quản trị viên | Theo dõi trực quan các biểu đồ: hội viên mới theo tháng, doanh thu theo tháng và số hội viên đang hoạt động. |
| **UC-15.1** | Thống kê hội viên đăng ký theo tháng | Quản trị viên | Xem biểu đồ và số liệu thống kê hội viên đăng ký mới theo từng tháng. |
| **UC-15.2** | Thống kê doanh thu theo tháng | Quản trị viên | Xem biểu đồ và số liệu tổng doanh thu từ hóa đơn đã thanh toán theo từng tháng. |
| **UC-15.3** | Thống kê hội viên đang hoạt động | Quản trị viên | Xem biểu đồ và số lượng hội viên có gói tập đang còn thời hạn. |
| **UC-16** | Gửi email xác nhận gói tập | Email Service | Tạo nội dung và gửi email xác nhận đăng ký/gia hạn gói tập bất đồng bộ qua Email Service dựa trên gói tập và hóa đơn đã thanh toán; lưu vết trạng thái gửi để theo dõi và thử lại. Không bao gồm lập hóa đơn hay kích hoạt gói tập. |
| **UC-17** | Quản lý tài khoản nội bộ nhân viên | Quản trị viên | Tạo tài khoản mới, phân quyền vai trò (Lễ tân, Thu ngân, Huấn luyện viên, Quản trị viên), cập nhật thông tin và khóa/mở khóa tài khoản nhân viên. |

### B. Phân tích quan hệ UML (`Generalization`, `<<include>>`, `<<extend>>`)
- **Generalization (`Hội viên` kế thừa `Khách hàng`):** Phản ánh chính xác quy tắc tách định danh và quyền lợi. Hội viên thừa hưởng toàn bộ hành vi của Khách hàng (`UC-02`, `UC-04`) và có thêm quyền chuyên biệt (`UC-11`).
- **Generalization (`UC-15.1`, `UC-15.2`, `UC-15.3` kế thừa `UC-15: Xem báo cáo thống kê`):** Ba biểu đồ thống kê chi tiết kế thừa từ hành vi xem báo cáo thống kê tổng quát.
- **`<<include>>` từ `UC-03`, `UC-04`, `UC-06` đến `UC-16` (Gửi email xác nhận gói tập):** Hành vi gửi email xác nhận bất đồng bộ (kèm lưu vết trạng thái gửi) sau khi giao dịch thanh toán và hóa đơn đã được ghi nhận thành công là **bắt buộc** và được tái sử dụng giống hệt nhau trên mọi kênh.
- **`<<include>>` từ `UC-03` (Đăng ký gói tập trực tuyến) đến `UC-08` (Tự động phân công huấn luyện viên):** Vì `UC-03` là đăng ký gói tập lần đầu, việc kích hoạt bất đồng bộ yêu cầu tự động phân công HLV là **bắt buộc** trong giao dịch `UC-03` (không chặn trang kết quả của khách hàng).
- **`<<extend>>` từ `UC-08` (Tự động phân công huấn luyện viên) vào `UC-06` (Xác nhận thanh toán tại quầy):** Tại quầy, Thu ngân xác nhận thanh toán cho cả trường hợp mua mới lẫn gia hạn. Hành vi tự động phân công HLV chỉ được kích hoạt bất đồng bộ tại điểm mở rộng sau khi đã lưu giao dịch và hóa đơn nếu *[Hội viên chưa được gán Huấn luyện viên]*.
- **`<<extend>>` từ `UC-01` (Đăng ký tài khoản khách hàng) vào `UC-05` (Tiếp nhận đăng ký gói tập tại quầy):** Khi khách đến quầy mua gói, nếu khách đã có tài khoản thì Lễ tân chỉ cần chọn gói; nếu *[Khách hàng chưa có tài khoản]*, Lễ tân mới thực hiện bổ sung bước tạo tài khoản khách hàng.

## 5. Mô tả chi tiết 4 Use Case được chọn (2 Core, 1 CRUD, 1 Báo cáo thống kê)

### Use Case 1 (Core 1): `UC-03` – Đăng ký gói tập trực tuyến
| Tên Trường | Ý Nghĩa |
| ------ | ------ |
| **Use case Id** | UC-03 |
| **Tên use case** | Đăng ký gói tập trực tuyến |
| **Mô tả vắn tắt** | Cho phép khách hàng đã có tài khoản định danh chọn một gói tập đang áp dụng và thanh toán trực tuyến qua Payment Service lần đầu. Khi thanh toán thành công, hệ thống kích hoạt tư cách Hội viên, tạo gói đăng ký ở trạng thái *Chờ phân công HLV*, lập hóa đơn *Đã thanh toán* kèm giá snapshot, đồng thời kích hoạt bất đồng bộ hai tác vụ nền: tự động phân công huấn luyện viên (`UC-08`) và gửi email xác nhận (`UC-16`). |
| **Actor chính** | Khách hàng |
| **Actor phụ** | Payment Service (trực tiếp); Email Service (gián tiếp thông qua `UC-16`) |
| **Tiền điều kiện** | Khách hàng đã có tài khoản định danh hợp lệ (đủ họ tên, giới tính, năm sinh, số điện thoại, email), tài khoản đang ở trạng thái hoạt động và đã đăng nhập hệ thống (`UC-02`). Tài khoản **chưa từng thanh toán thành công gói tập nào** (chưa có hồ sơ huấn luyện viên phụ trách; nếu đã từng mua và hết hạn thì sử dụng `UC-04`). Hệ thống có ít nhất một gói tập đang áp dụng. |
| **Hậu điều kiện** | **Thành công:** Tài khoản được kích hoạt tư cách *Hội viên*; tạo 01 bản ghi gói đăng ký ở trạng thái *Chờ phân công HLV* với thời hạn tính từ ngày thanh toán thành công (`BR-04`); lập 01 hóa đơn trạng thái *Đã thanh toán* lưu giá snapshot tại thời điểm giao dịch và ghi nhận lịch sử thanh toán (tối đa 01 hóa đơn cho mỗi gói đăng ký); ghi nhận yêu cầu gửi email xác nhận (*Chờ gửi*) và 02 yêu cầu tác vụ nền cho `UC-08`, `UC-16`. Trạng thái gói tập chuyển sang *Đang hoạt động* khi `UC-08` phân công xong HLV.<br>**Thất bại / Hủy:** Tài khoản giữ nguyên trạng thái *Khách hàng*; không tạo gói đăng ký hoạt động và không lập hóa đơn. |
| **Luồng hoạt động** | **B1.** Khách hàng truy cập chức năng đăng ký gói tập trực tuyến.<br>**B2.** Hệ thống hiển thị danh sách các gói tập đang áp dụng (ví dụ: 1, 3, 6, 12 tháng) kèm kỳ hạn và bảng giá hiện hành.<br>**B3.** Khách hàng chọn gói tập mong muốn và xác nhận thanh toán.<br>**B4.** Hệ thống kiểm tra tài khoản đủ điều kiện đăng ký lần đầu và gói tập còn áp dụng, lấy đơn giá hiện hành từ cơ sở dữ liệu (không tin giá gửi từ trình duyệt), khởi tạo yêu cầu thanh toán và chuyển hướng khách hàng sang Payment Service.<br>**B5.** Khách hàng hoàn tất thanh toán trên Payment Service; Payment Service gửi phản hồi kết quả giao dịch thành công kèm mã tham chiếu giao dịch về hệ thống.<br>**B6.** Hệ thống xác thực tính hợp lệ/chữ ký của phản hồi từ Payment Service và kiểm tra chống xử lý trùng theo mã tham chiếu giao dịch.<br>**B7.** Trong **cùng một giao dịch dữ liệu**, hệ thống thực hiện nguyên tử các bước: (a) kích hoạt tư cách *Hội viên* cho tài khoản; (b) tạo gói đăng ký trạng thái *Chờ phân công HLV* với ngày bắt đầu là ngày thanh toán thành công và ngày hết hạn tính theo kỳ hạn gói (`BR-04`); (c) lập 01 hóa đơn trạng thái *Đã thanh toán* kèm giá snapshot tại thời điểm giao dịch và lưu lịch sử thanh toán (`BR-03`, `BR-09`); (d) ghi nhận bản ghi thông báo email (*Chờ gửi*) cùng 02 yêu cầu tác vụ nền cho `UC-08` và `UC-16`.<br>**B8.** Ngay sau khi dữ liệu ở B7 được lưu thành công (không chờ tác vụ nền hoàn tất), hệ thống hiển thị trang đăng ký thành công gồm thông tin gói tập, hóa đơn đã thanh toán, trạng thái **"Đang chờ phân công huấn luyện viên"** và thông báo email xác nhận đang được gửi.<br>**B9.** Ở luồng nền bất đồng bộ, hệ thống xử lý độc lập hai tác vụ:<br>• Thực hiện **`UC-08`: Tự động phân công huấn luyện viên** (`BR-05`); khi chọn được huấn luyện viên hợp lệ còn khả dụng, gán huấn luyện viên và chuyển gói tập sang *Đang hoạt động*.<br>• Thực hiện **`UC-16`: Gửi email xác nhận gói tập** (`BR-03`) qua Email Service. |
| **Luồng thay thế** | **B3.1.** Khách hàng hủy thao tác trước khi chuyển hướng sang cổng thanh toán: hệ thống dừng yêu cầu, giữ nguyên trạng thái tài khoản là *Khách hàng* và kết thúc use case.<br>**B4.1.** Tài khoản đã từng mua gói tập hoặc gói tập vừa ngừng áp dụng: hệ thống từ chối tạo giao dịch, thông báo lý do (nếu đã từng mua thì hướng dẫn chuyển sang chức năng gia hạn/mua tiếp gói tập `UC-04`) và kết thúc use case.<br>**B5.1.** Thanh toán thất bại hoặc khách hàng hủy giao dịch trên Payment Service: hệ thống ghi log kết quả thất bại để đối soát (**không sinh bản ghi hóa đơn**, không kích hoạt Hội viên), giữ nguyên trạng thái *Khách hàng*, thông báo lỗi cho khách hàng và kết thúc use case.<br>**B6.1.** Phản hồi từ Payment Service không hợp lệ hoặc sai chữ ký xác thực: hệ thống từ chối xử lý, ghi log cảnh báo bảo mật và không thay đổi dữ liệu.<br>**B6.2.** Phản hồi trùng lặp (mã tham chiếu giao dịch đã được ghi nhận thành công trước đó): hệ thống bỏ qua việc tạo trùng gói tập/hóa đơn và trả xác nhận đã xử lý cho Payment Service (hoặc hiển thị lại trang kết quả thành công nếu khách hàng tải lại trang).<br>**B9.1.** Khi chạy `UC-08` mà không còn huấn luyện viên nào khả dụng (tất cả đều đạt giới hạn số hội viên tối đa): hệ thống giữ nguyên gói tập ở trạng thái *Chờ phân công HLV*, đóng tác vụ nền (**không thử lại vô hạn**) và ghi cảnh báo để Quản trị viên phân công thủ công tại `UC-09`; không ảnh hưởng hóa đơn hay việc gửi email xác nhận. |
| **Luồng ngoại lệ** | **E1.** Mất kết nối hoặc quá thời gian chờ phản hồi từ Payment Service: hệ thống không lập hóa đơn ngay. Nếu khách hàng chưa bị trừ tiền thì thông báo để thử lại; nếu khách hàng đã bị trừ tiền nhưng hệ thống chưa nhận phản hồi, giao dịch chờ đối soát hoặc nhận lại callback từ Payment Service.<br>**E2.** Lỗi lưu cơ sở dữ liệu tại B7: hệ thống hoàn tác toàn bộ các thao tác trong B7 để đảm bảo không phát sinh dữ liệu lệch (có gói nhưng thiếu hóa đơn hoặc ngược lại), ghi log lỗi nghiêm trọng để đối soát và nhận lại callback vì khách hàng có thể đã bị trừ tiền.<br>**E3.** Lỗi khi gửi email tại B9 (`UC-16`): không hủy hoặc hoàn tác gói tập và hóa đơn đã lập; việc lưu vết lỗi và thử lại được xử lý theo quy định tại `UC-16`. |

### Use Case 2 (Core 2): `UC-10` – Thiết lập kế hoạch tập luyện
| Tên Trường | Ý Nghĩa |
| ------ | ------ |
| **Use case Id** | UC-10 |
| **Tên use case** | Thiết lập kế hoạch tập luyện |
| **Mô tả vắn tắt** | Cho phép Huấn luyện viên tạo mới hoặc cập nhật kế hoạch tập luyện chi tiết (bài tập, số hiệp, số lần/hiệp, ngày tập trong tuần) cho Hội viên đang còn hạn gói tập và thuộc danh sách phụ trách của mình. |
| **Actor chính** | Huấn luyện viên |
| **Actor phụ** | Không có |
| **Tiền điều kiện** | Huấn luyện viên đã đăng nhập (`UC-02`); Hội viên được chọn nằm trong danh sách phụ trách của HLV này và có gói tập đang còn hạn (`BR-06`). |
| **Hậu điều kiện** | **Thành công:** Kế hoạch tập luyện cũ (nếu có) được chuyển sang trạng thái *Lịch sử*; kế hoạch mới được lưu ở trạng thái *Đang áp dụng* cùng toàn bộ chi tiết bài tập và hiển thị cho Hội viên xem (`UC-11`).<br>**Thất bại / Từ chối:** Dữ liệu kế hoạch tập hiện tại của Hội viên được giữ nguyên. |
| **Luồng hoạt động** | **B1.** Huấn luyện viên chọn một Hội viên trong danh sách phụ trách và mở chức năng lập/cập nhật kế hoạch tập luyện.<br>**B2.** Hệ thống xác minh Hội viên còn hạn gói tập và thuộc quyền phụ trách của HLV đang đăng nhập (`BR-06`), sau đó tải danh mục bài tập đang áp dụng (`BR-09`) và quy định **giới hạn ngày tập** hiện hành (`BR-07`).<br>**B3.** Huấn luyện viên thêm các hạng mục tập luyện gồm: chọn bài tập, nhập số hiệp, số lần/hiệp và chọn các ngày tập trong tuần.<br>**B4.** Huấn luyện viên nhấn **Lưu kế hoạch tập luyện**.<br>**B5.** Hệ thống **kiểm tra lại quyền phụ trách (`BR-06`), tình trạng còn hạn gói tập và lấy lại giới hạn ngày tập từ máy chủ** (không tin dữ liệu gửi từ trình duyệt), sau đó kiểm tra tính hợp lệ của dữ liệu (`BR-08`) và đếm tổng số ngày tập duy nhất trong tuần (`BR-07`).<br>**B6.** Khi dữ liệu hợp lệ, trong **cùng một giao dịch dữ liệu**, hệ thống thực hiện nguyên tử: chuyển kế hoạch cũ (nếu có) sang trạng thái *Lịch sử*, tạo kế hoạch mới làm bản *Đang áp dụng*, lưu toàn bộ chi tiết bài tập (`BR-06`) và thông báo thành công. |
| **Luồng thay thế** | **B1.1.** Gói tập của Hội viên đã hết hạn **hoặc Hội viên không thuộc danh sách phụ trách của HLV đang đăng nhập** (kể cả gói đang ở trạng thái *Chờ phân công HLV*): hệ thống từ chối thao tác lập/sửa kế hoạch, thông báo lý do và kết thúc use case (`BR-06`). |
| **Luồng ngoại lệ** | **B5.1.** Tổng số ngày tập duy nhất trong tuần vượt quá quy định tối đa: hệ thống chặn thao tác lưu, hiển thị cảnh báo số ngày tối đa cho phép, giữ nguyên dữ liệu đã nhập và yêu cầu HLV điều chỉnh lại lịch (`BR-07`).<br>**B5.2.** Số hiệp/số lần không hợp lệ hoặc trùng bài tập trong cùng một ngày: hệ thống báo lỗi chi tiết tại dòng vi phạm, giữ nguyên dữ liệu đã nhập và yêu cầu chỉnh sửa (`BR-08`).<br>**E1.** Lỗi lưu cơ sở dữ liệu tại B6: hệ thống hoàn tác toàn bộ thao tác lưu, giữ nguyên dữ liệu HLV đang nhập trên biểu mẫu và thông báo để thử lại. |

### Use Case 3 (CRUD): `UC-13` – Quản lí danh mục bài tập
| Tên Trường | Ý Nghĩa |
| ------ | ------ |
| **Use case Id** | UC-13 |
| **Tên use case** | Quản lí danh mục bài tập |
| **Mô tả vắn tắt** | Cho phép Quản trị viên xem danh sách, thêm mới, chỉnh sửa và xóa (xóa cứng hoặc ngừng áp dụng nếu bài tập đã được dùng trong lịch tập) các bài tập trong thư viện của phòng tập. |
| **Actor chính** | Quản trị viên |
| **Actor phụ** | Không có |
| **Tiền điều kiện** | Quản trị viên đã đăng nhập hệ thống (`UC-02`). |
| **Hậu điều kiện** | Danh mục bài tập được cập nhật chính xác (thêm mới, chỉnh sửa, xóa hẳn hoặc ẩn *Ngừng áp dụng*) mà không làm sai lệch lịch sử tập luyện của hội viên. |
| **Luồng hoạt động** | **B1.** Quản trị viên truy cập chức năng **Quản lí danh mục bài tập**.<br>**B2.** Hệ thống hiển thị danh sách các bài tập hiện có trong thư viện kèm thông tin nhóm cơ/mô tả và trạng thái áp dụng (*Đang áp dụng* / *Ngừng áp dụng*).<br>**B3.** Quản trị viên chọn một trong các thao tác cập nhật: **Thêm bài tập mới**, **Chỉnh sửa bài tập** hoặc **Xóa bài tập**.<br>**B4.** *Thao tác Thêm mới / Chỉnh sửa:* Quản trị viên nhập tên bài tập, nhóm cơ/mô tả và nhấn **Lưu**; hệ thống kiểm tra tên bài tập không rỗng và không trùng lặp rồi lưu thay đổi.<br>**B5.** *Thao tác Xóa:* Quản trị viên chọn bài tập cần xóa và xác nhận; hệ thống kiểm tra bài tập đã từng được sử dụng trong kế hoạch tập luyện nào chưa (`BR-09`). Nếu chưa từng sử dụng, hệ thống xóa hẳn khỏi cơ sở dữ liệu; nếu đã từng sử dụng, hệ thống chuyển trạng thái bài tập sang **Ngừng áp dụng** (ẩn khỏi danh sách chọn khi lập kế hoạch mới nhưng bảo toàn dữ liệu trên các kế hoạch cũ).<br>**B6.** Hệ thống cập nhật lại danh sách bài tập và thông báo thao tác thành công. |
| **Luồng thay thế** | **B5.1.** Quản trị viên hủy hộp thoại xác nhận xóa: hệ thống giữ nguyên trạng thái bài tập và quay lại bước B2. |
| **Luồng ngoại lệ** | **B4.1.** Tên bài tập để trống hoặc trùng với bài tập đang tồn tại: hệ thống báo lỗi dữ liệu, **giữ nguyên dữ liệu đã nhập trên biểu mẫu** và yêu cầu chỉnh sửa.<br>**E1.** Xảy ra xung đột toàn vẹn dữ liệu khi xóa cứng (ví dụ bài tập vừa kịp được Huấn luyện viên đưa vào kế hoạch tập luyện ngay thời điểm xác nhận xóa) hoặc lỗi kết nối cơ sở dữ liệu: hệ thống hoàn tác thao tác, thông báo nguyên nhân để Quản trị viên tải lại và chuyển sang *Ngừng áp dụng* (hoặc thử lại). |

### Use Case 4 (Báo cáo thống kê): `UC-15.2` – Thống kê doanh thu theo tháng
| Tên Trường | Ý Nghĩa |
| ------ | ------ |
| **Use case Id** | UC-15.2 |
| **Tên use case** | Thống kê doanh thu theo tháng |
| **Mô tả vắn tắt** | Cho phép Quản trị viên xem biểu đồ cột và bảng số liệu tổng hợp doanh thu theo 12 tháng của năm được chọn từ toàn bộ hóa đơn đã thanh toán (trực tuyến và tại quầy). |
| **Actor chính** | Quản trị viên |
| **Actor phụ** | Không có |
| **Tiền điều kiện** | Quản trị viên đã đăng nhập hệ thống (`UC-02`, `BR-10`). |
| **Hậu điều kiện** | Không làm thay đổi dữ liệu hệ thống; biểu đồ cột và bảng thống kê doanh thu theo tháng của năm được chọn hiển thị đầy đủ cho Quản trị viên. |
| **Luồng hoạt động** | **B1.** Quản trị viên truy cập phân hệ **Xem báo cáo thống kê**, chọn chức năng **Thống kê doanh thu theo tháng** và chọn năm cần tra cứu.<br>**B2.** Hệ thống truy vấn toàn bộ các hóa đơn có trạng thái **Đã thanh toán** trong năm được chọn (bao gồm cả giao dịch trực tuyến và tại quầy).<br>**B3.** Hệ thống gom nhóm dữ liệu theo từng tháng (từ tháng 1 đến tháng 12), tính tổng doanh thu mỗi tháng (gán giá trị `0` cho các tháng chưa phát sinh giao dịch) và tính tổng doanh thu cả năm.<br>**B4.** Hệ thống trả dữ liệu thống kê 12 tháng về giao diện hiển thị.<br>**B5.** Giao diện sử dụng thư viện **Chart.js** vẽ biểu đồ cột trực quan thể hiện biến động doanh thu từng tháng, đồng thời hiển thị bảng số liệu chi tiết kèm tổng doanh thu cả năm. |
| **Luồng thay thế** | **B1.1.** Quản trị viên chưa chọn năm cụ thể: hệ thống tự động mặc định lấy năm hiện tại.<br>**B2.1.** Năm được chọn chưa có hóa đơn thanh toán nào: hệ thống hiển thị thông báo *"Chưa có dữ liệu doanh thu trong năm đã chọn"* và biểu đồ có giá trị `0` cho cả 12 tháng. |
| **Luồng ngoại lệ** | **E1.** Lỗi truy vấn cơ sở dữ liệu tại B2: hệ thống hiển thị thông báo lỗi và cho phép quản trị viên tải lại báo cáo.<br>**E2.** Thư viện Chart.js không thể tải hoặc khởi tạo biểu đồ tại B5: hệ thống vẫn hiển thị đầy đủ bảng số liệu chi tiết 12 tháng và thông báo không thể hiển thị biểu đồ. |

---

### Đặc tả Use Case phụ trợ (Tác vụ nền được kích hoạt bất đồng bộ)

#### `UC-08` – Tự động phân công huấn luyện viên
| Tên Trường | Ý Nghĩa |
| ------ | ------ |
| **Use case Id** | UC-08 |
| **Tên use case** | Tự động phân công huấn luyện viên |
| **Mô tả vắn tắt** | Use case dùng chung (kích hoạt bất đồng bộ từ `UC-03`, và có điều kiện từ `UC-06` khi hội viên chưa có HLV) nhằm tự động tìm và gán Huấn luyện viên đang hoạt động, còn chỉ tiêu nhận hội viên và có ít hội viên hoạt động nhất cho gói đăng ký mới. |
| **Actor chính** | Không có *(tác vụ nền nội bộ được kích hoạt tự động sau khi thanh toán thành công ở `UC-03`, `UC-06`)* |
| **Actor phụ** | Không có |
| **Tiền điều kiện** | Giao dịch thanh toán gói tập đã được lưu thành công; bản ghi gói đăng ký tồn tại ở trạng thái *Chờ phân công HLV* (chưa có HLV phụ trách); yêu cầu tác vụ nền tương ứng đã được ghi nhận trong cùng giao dịch thanh toán. |
| **Hậu điều kiện** | **Thành công:** Gán Huấn luyện viên hợp lệ vào gói đăng ký và chuyển trạng thái gói sang *Đang hoạt động*; tác vụ nền hoàn tất.<br>**Không còn HLV khả dụng:** Giữ nguyên gói tập ở trạng thái *Chờ phân công HLV* (vẫn tính còn hạn gói), ghi cảnh báo chờ Quản trị viên phân công thủ công (`UC-09`) và đóng tác vụ nền. |
| **Luồng hoạt động** | **B1.** Tiến trình nền lấy một yêu cầu tự động phân công đang chờ từ hàng đợi tác vụ.<br>**B2.** Hệ thống đọc lại thông tin gói đăng ký và xác nhận gói vẫn đang ở trạng thái *Chờ phân công HLV* và chưa được gán huấn luyện viên.<br>**B3.** Hệ thống nạp danh sách Huấn luyện viên đang hoạt động kèm số hội viên còn hạn đang phụ trách dưới cơ chế bảo vệ tính nhất quán (tránh nhiều tác vụ chạy song song cùng gán vượt giới hạn tối đa).<br>**B4.** Hệ thống lọc các Huấn luyện viên chưa đạt giới hạn số hội viên tối đa và chọn người có ít hội viên hoạt động nhất (`BR-05`).<br>**B5.** Trong cùng một giao dịch dữ liệu, hệ thống gán Huấn luyện viên đã chọn vào gói đăng ký, chuyển trạng thái gói sang *Đang hoạt động* và đánh dấu tác vụ nền hoàn tất. |
| **Luồng thay thế** | **B2.1.** Yêu cầu bị giao trùng lặp hoặc Quản trị viên đã phân công thủ công trước đó (gói đã có HLV hoặc không còn ở trạng thái *Chờ phân công HLV*): hệ thống bỏ qua việc gán lại để tránh xử lý trùng và đánh dấu tác vụ nền hoàn tất.<br>**B4.1.** Không còn Huấn luyện viên nào khả dụng (tất cả đều đạt giới hạn số hội viên tối đa hoặc chưa có HLV hoạt động): hệ thống giữ nguyên trạng thái *Chờ phân công HLV*, ghi cảnh báo để Quản trị viên phân công thủ công tại `UC-09` và đánh dấu tác vụ nền hoàn tất (**không thử lại vô hạn**). |
| **Luồng ngoại lệ** | **E1.** Lỗi kết nối cơ sở dữ liệu hoặc lỗi hạ tầng tạm thời: hệ thống ghi nhận lỗi và tăng số lần đã thử. Nếu chưa đạt giới hạn số lần thử, hệ thống lùi thời gian chờ và đưa yêu cầu trở lại hàng đợi để tự động thử lại.<br>**E2.** Đã vượt quá số lần thử tối đa: hệ thống ngừng tự động thử lại, ghi log cảnh báo để bộ phận vận hành kiểm tra; gói tập tiếp tục giữ nguyên *Chờ phân công HLV* để Quản trị viên xử lý tại `UC-09`. |

#### `UC-16` – Gửi email xác nhận gói tập
| Tên Trường | Ý Nghĩa |
| ------ | ------ |
| **Use case Id** | UC-16 |
| **Tên use case** | Gửi email xác nhận gói tập |
| **Mô tả vắn tắt** | Use case dùng chung (kích hoạt bất đồng bộ từ `UC-03`, `UC-04`, `UC-06`) thực hiện tạo nội dung email xác nhận từ thông tin gói tập và hóa đơn đã thanh toán, gửi qua Email Service tới hộp thư hội viên và lưu vết trạng thái gửi để theo dõi/thử lại. **Không bao gồm nghiệp vụ lập hóa đơn hay kích hoạt gói tập.** |
| **Actor chính** | Không có *(tác vụ nền nội bộ được kích hoạt tự động sau khi thanh toán thành công ở `UC-03`, `UC-04`, `UC-06`)* |
| **Actor phụ** | Email Service |
| **Tiền điều kiện** | Giao dịch thanh toán gói tập đã được lưu thành công (gói đăng ký và hóa đơn trạng thái *Đã thanh toán* đã tồn tại); tài khoản hội viên có địa chỉ Email; bản ghi thông báo (*Chờ gửi*) và yêu cầu tác vụ nền tương ứng đã được tạo sẵn trong cùng giao dịch thanh toán. |
| **Hậu điều kiện** | **Thành công:** Email xác nhận được gửi tới hộp thư của hội viên qua Email Service; bản ghi thông báo cập nhật sang trạng thái *Đã gửi* kèm thời điểm gửi; tác vụ nền hoàn tất.<br>**Thất bại sau khi hết lượt thử lại:** Bản ghi thông báo cập nhật sang trạng thái *Gửi lỗi* kèm lý do lỗi để bộ phận vận hành theo dõi/gửi lại thủ công. **Gói tập và hóa đơn đã lập không bị ảnh hưởng.** |
| **Luồng hoạt động** | **B1.** Tiến trình nền lấy một yêu cầu gửi email xác nhận đang chờ từ hàng đợi tác vụ.<br>**B2.** Hệ thống kiểm tra trạng thái bản ghi thông báo; nếu chưa gửi thành công, nạp thông tin hội viên (họ tên, email), thông tin gói tập (tên gói, ngày bắt đầu, ngày hết hạn, trạng thái phân công HLV hiện tại) và hóa đơn (mã hóa đơn/mã giao dịch, số tiền đã thanh toán, thời điểm thanh toán).<br>**B3.** Hệ thống tạo nội dung email xác nhận: nếu gói tập đang ở trạng thái *Chờ phân công HLV* (ví dụ đăng ký mới `UC-03`) thì ghi rõ hệ thống đang tự động sắp xếp và sẽ cập nhật sau; nếu đã có huấn luyện viên (ví dụ gia hạn `UC-04`) thì hiển thị tên huấn luyện viên phụ trách.<br>**B4.** Hệ thống gọi Email Service để gửi email tới địa chỉ Email của hội viên.<br>**B5.** Email Service xác nhận đã chấp nhận gửi; hệ thống cập nhật bản ghi thông báo sang trạng thái *Đã gửi* kèm thời điểm gửi và đánh dấu tác vụ nền hoàn tất. |
| **Luồng thay thế** | **B2.1.** Tác vụ nền bị giao trùng lặp (bản ghi thông báo đã ở trạng thái *Đã gửi*): hệ thống bỏ qua việc gửi lại để tránh gửi lặp cho hội viên và đánh dấu tác vụ nền hoàn tất. |
| **Luồng ngoại lệ** | **E1.** Mất kết nối hoặc Email Service gặp lỗi tạm thời / quá thời gian chờ: hệ thống ghi nhận lý do lỗi và tăng số lần đã thử. Nếu chưa đạt giới hạn số lần thử, hệ thống lùi thời gian chờ và đưa yêu cầu trở lại hàng đợi để tự động thử lại.<br>**E2.** Đã vượt quá số lần thử tối đa hoặc gặp lỗi từ chối vĩnh viễn (ví dụ sai định dạng địa chỉ email): hệ thống ngừng tự động thử lại, chuyển bản ghi thông báo sang trạng thái *Gửi lỗi* kèm chi tiết lỗi và ghi log cảnh báo để nhân viên vận hành xử lý gửi lại sau. Hiệu lực gói tập và hóa đơn đã thanh toán được giữ nguyên tuyệt đối. |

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

> *Lưu ý:* `UC-08` và `UC-16` được kích hoạt bất đồng bộ ở luồng nền sau khi giao dịch thanh toán và hóa đơn đã được ghi nhận thành công (không chặn màn hình phản hồi cho Khách hàng/Thu ngân).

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
- **Hủy yêu cầu đăng ký tại quầy (`UC-06` nhánh `3a`):** Hiện vòng đời gói đăng ký chưa có trạng thái *Đã hủy* riêng; cần chốt rõ việc xóa bản ghi chờ thanh toán hay bổ sung trạng thái hủy để lưu vết đối soát.
- **Nhật ký các lần thử thanh toán online thất bại:** Hiện hệ thống chỉ lập hóa đơn khi thanh toán thành công (tối đa 01 hóa đơn cho mỗi gói đăng ký); các lần thanh toán lỗi/hủy trên Payment Service chỉ ghi log ứng dụng, chưa tách bảng lịch sử giao dịch cổng thanh toán riêng.
- **Thao tác gửi lại email lỗi thủ công:** Hệ thống đã lưu vết trạng thái *Gửi lỗi* và lý do lỗi để đối soát; màn hình quản trị cho nhân viên chủ động bấm gửi lại thủ công nằm ngoài phạm vi cốt lõi hiện tại.
- **Mở rộng đa chi nhánh (Phase sau):** Khi nâng cấp sang mô hình chuỗi nhiều cơ sở, hệ thống chỉ cần bổ sung thuộc tính *Chi nhánh* vào giao dịch mua gói và hồ sơ Huấn luyện viên để lọc điều kiện trước khi chạy quy tắc cân bằng tải ở `UC-08`, giữ nguyên toàn bộ cấu trúc Use Case hiện có.
