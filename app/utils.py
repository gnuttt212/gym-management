from __future__ import annotations

from contextlib import contextmanager
from datetime import date, timedelta
from decimal import Decimal
from urllib.parse import urlparse

from dateutil.relativedelta import relativedelta

from app.extensions import db

DAYS_OF_WEEK = [
    ('MON', 'Thứ 2'),
    ('TUE', 'Thứ 3'),
    ('WED', 'Thứ 4'),
    ('THU', 'Thứ 5'),
    ('FRI', 'Thứ 6'),
    ('SAT', 'Thứ 7'),
    ('SUN', 'Chủ nhật'),
]
DAY_CODE_SET = {code for code, _ in DAYS_OF_WEEK}
DAY_LABEL_MAP = dict(DAYS_OF_WEEK)

ROLE_LABELS = {
    'ADMIN': 'Quản trị viên',
    'CUSTOMER': 'Khách hàng',
    'MEMBER': 'Hội viên',
    'RECEPTIONIST': 'Lễ tân',
    'CASHIER': 'Thu ngân',
    'TRAINER': 'Huấn luyện viên',
}

SUBSCRIPTION_STATUS_LABELS = {
    'PENDING_PAYMENT': 'Chờ thanh toán',
    'PENDING_ASSIGNMENT': 'Chờ phân công HLV',
    'ACTIVE': 'Đang hoạt động',
    'EXPIRED': 'Hết hạn',
    'CANCELLED': 'Đã hủy',
}

PAYMENT_STATUS_LABELS = {
    'PENDING': 'Chờ thanh toán',
    'PAID': 'Đã thanh toán',
    'FAILED': 'Thất bại',
    'CANCELLED': 'Đã hủy',
}

PAYMENT_METHOD_LABELS = {
    'ONLINE': 'Thanh toán trực tuyến',
    'CASH': 'Tiền mặt',
    'BANK_TRANSFER': 'Chuyển khoản',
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


def _to_decimal(value: Decimal | float | str) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def format_vnd(amount: Decimal | float | int | None) -> str:
    """Format monetary value as Vietnamese Dong string."""
    if amount is None:
        return '0 đ'
    try:
        num = int(Decimal(str(amount)).quantize(Decimal('1')))
        return f'{num:,.0f} đ'.replace(',', '.')
    except Exception:
        return f'{amount} đ'


def compute_subscription_dates(
    duration_months: int,
    latest_valid_end_date: date | None = None,
    payment_date: date | None = None,
) -> tuple[date, date]:
    """Tính thời hạn gói tập theo BR-04.

    - Mua mới / gói cũ đã hết hạn: tính từ ngày thanh toán thành công.
    - Gia hạn khi gói cũ còn hạn: cộng dồn nối tiếp ngày hết hạn hiện tại.
    """
    today = payment_date or date.today()
    if latest_valid_end_date is not None and latest_valid_end_date >= today:
        start_date = latest_valid_end_date + timedelta(days=1)
        end_date = latest_valid_end_date + relativedelta(months=duration_months)
    else:
        start_date = today
        end_date = today + relativedelta(months=duration_months)
    return start_date, end_date


@contextmanager
def db_transaction():
    """Wrap database operations in a single atomic transaction."""
    try:
        yield db.session
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
