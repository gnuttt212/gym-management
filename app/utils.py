from decimal import Decimal
from urllib.parse import urlparse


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
