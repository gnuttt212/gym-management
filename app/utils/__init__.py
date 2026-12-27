from decimal import Decimal
from urllib.parse import urlparse

ROLE_LABELS = {
    'ADMIN': 'Quản trị viên',
    'CUSTOMER': 'Khách hàng',
    'MEMBER': 'Hội viên',
    'RECEPTIONIST': 'Lễ tân',
    'CASHIER': 'Thu ngân',
    'TRAINER': 'Huấn luyện viên',
}


def is_safe_next_url(target: str | None) -> bool:
    """Chỉ chấp nhận đường dẫn nội bộ (bắt đầu bằng '/', không phải '//')."""
    if (
        not target
        or not target.startswith('/')
        or target.startswith('//')
        or '\\' in target
        or any(ch in target for ch in ('\r', '\n'))
    ):
        return False
    parsed = urlparse(target)
    return parsed.scheme == '' and parsed.netloc == ''


def to_decimal(value: Decimal | float | str) -> Decimal:
    """Chuyển sang Decimal qua str() để tránh sai số nhị phân của float."""
    return Decimal(str(value))


_to_decimal = to_decimal


def relative_request_url(req) -> str:
    """Trả đường dẫn nội bộ tương đối (kèm query string nếu có) để dùng làm next."""
    if req.query_string:
        return f"{req.path}?{req.query_string.decode('utf-8', 'ignore')}"
    return req.path


def set_no_store_headers(response):
    response.headers['Cache-Control'] = 'no-store'
    return response
