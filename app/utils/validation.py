import re
from datetime import date

EMAIL_PATTERN = re.compile(r'[^@\s]+@[^@\s]+\.[^@\s]+')
PHONE_PATTERN = re.compile(r'[0-9+\-\s().]{8,20}')
ALLOWED_GENDERS = ('Nam', 'Nữ', 'Khác')


def validate_registration(
    form_data: dict[str, str], password: str, confirm_password: str
) -> tuple[str | None, int | None]:
    """Kiểm tra dữ liệu đăng ký/tạo khách hàng, trả lỗi hoặc năm sinh."""
    if not all(form_data.values()) or not password or not confirm_password:
        return 'Vui lòng điền đầy đủ tất cả thông tin bắt buộc.', None

    if len(form_data['full_name']) > 100:
        return 'Họ và tên không được vượt quá 100 ký tự.', None

    if len(form_data['email']) > 120 or not EMAIL_PATTERN.fullmatch(
        form_data['email']
    ):
        return 'Email không hợp lệ.', None

    if len(form_data['phone']) > 20 or not PHONE_PATTERN.fullmatch(
        form_data['phone']
    ):
        return 'Số điện thoại không hợp lệ.', None

    if form_data['gender'] not in ALLOWED_GENDERS:
        return 'Giới tính không hợp lệ.', None

    if password != confirm_password:
        return 'Mật khẩu xác nhận không khớp.', None

    if len(password) < 6:
        return 'Mật khẩu phải có ít nhất 6 ký tự.', None

    try:
        birth_year = int(form_data['birth_year'])
        current_year = date.today().year
        if not (1930 <= birth_year <= current_year - 10):
            raise ValueError
    except ValueError:
        return 'Năm sinh không hợp lệ.', None

    return None, birth_year
