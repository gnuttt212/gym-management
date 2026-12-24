import logging

logger = logging.getLogger(__name__)


def dispatch_task(task, *args, **kwargs) -> bool:
    """Đẩy task vào Celery sau khi transaction đã commit; lỗi broker chỉ log."""
    try:
        task.delay(*args, **kwargs)
    except Exception as exc:
        name = getattr(task, 'name', repr(task))
        logger.error(
            'Không thể đẩy task %s vào hàng đợi: %s', name, exc, exc_info=True
        )
        return False
    return True
