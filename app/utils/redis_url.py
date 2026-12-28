from __future__ import annotations


def normalize_celery_broker_url(url: str) -> str:
    """Bật xác thực chứng chỉ TLS khi Celery dùng rediss://."""
    if url.startswith('rediss://') and 'ssl_cert_reqs=' not in url:
        separator = '&' if '?' in url else '?'
        return f'{url}{separator}ssl_cert_reqs=required'
    return url


def resolve_celery_broker_url(
    explicit: str, redis_url: str, host: str, port: str | int
) -> str:
    """Chọn broker URL Celery: CELERY_BROKER_URL, rồi REDIS_URL, rồi host/port."""
    url = (explicit or '').strip()
    if not url:
        url = (redis_url or '').strip() or f'redis://{host}:{port}/0'
    return normalize_celery_broker_url(url)
