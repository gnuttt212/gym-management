"""Worker xử lý job trong bảng job_queue.

Chạy: python -m app.workers.queue_worker
"""
from __future__ import annotations

import logging
import signal
import time
from collections.abc import Callable, Mapping
from typing import Any

from flask import Flask

from app.extensions import db
from app.models.job_queue import JobQueue
from app.utils.db import db_transaction

logger = logging.getLogger(__name__)

JobHandler = Callable[[dict[str, Any], bool], None]
HANDLERS: dict[str, JobHandler] = {}

_MAX_ERROR_LENGTH = 2000


def register_handler(job_type: str, handler: JobHandler) -> None:
    HANDLERS[job_type] = handler


def _normalize_payload(payload: Any) -> dict[str, Any]:
    # enqueue mặc định payload=None nên None được coi là payload rỗng hợp lệ.
    if payload is None:
        return {}
    if not isinstance(payload, dict):
        raise ValueError(f'payload phải là dict (nhận {type(payload).__name__}).')
    return payload


def _claim_job() -> tuple[int, str, Any, int, int] | None:
    with db_transaction():
        job = JobQueue.claim_next()
        if job is None:
            return None
        # Sao chép ra biến cục bộ trước khi commit để tránh expired attribute.
        return (
            job.id,
            job.job_type,
            job.payload,
            job.attempts,
            job.max_attempts,
        )


def process_one(handlers: Mapping[str, JobHandler] | None = None) -> bool:
    """Claim và xử lý tối đa một job; trả về True nếu đã claim được job."""
    registry = HANDLERS if handlers is None else handlers

    claimed = _claim_job()
    if claimed is None:
        return False
    job_id, job_type, raw_payload, attempts, max_attempts = claimed

    try:
        payload = _normalize_payload(raw_payload)
        handler = registry.get(job_type)
        if handler is None:
            raise ValueError(f"Không có handler cho job_type '{job_type}'.")
        handler(payload, attempts >= max_attempts)
    except Exception as exc:
        logger.exception('Xử lý job %s (%s) thất bại', job_id, job_type)
        error_message = f'{type(exc).__name__}: {exc}'[:_MAX_ERROR_LENGTH]
        # Xoá session để không commit phần dở dang hoặc lỗi session handler để lại.
        db.session.remove()
        with db_transaction():
            JobQueue.mark_failed(job_id, error_message)
    else:
        db.session.remove()
        with db_transaction():
            JobQueue.mark_done(job_id)
    return True


def run_forever(
    poll_interval: float = 2.0,
    app: Flask | None = None,
    handlers: Mapping[str, JobHandler] | None = None,
) -> None:
    """Poll job_queue liên tục cho tới khi nhận SIGINT/SIGTERM."""
    if app is None:
        from app import create_app

        app = create_app()

    stop = False

    def _handle_signal(signum, _frame):
        nonlocal stop
        logger.info('Nhận tín hiệu %s, dừng worker sau job hiện tại.', signum)
        stop = True

    previous_handlers = {}
    for sig in (signal.SIGINT, signal.SIGTERM):
        previous_handlers[sig] = signal.signal(sig, _handle_signal)

    try:
        with app.app_context():
            while not stop:
                try:
                    processed = process_one(handlers)
                except Exception:
                    logger.exception('Lỗi vòng poll; xoá session và tiếp tục.')
                    db.session.remove()
                    processed = False
                if not processed and not stop:
                    time.sleep(poll_interval)
    finally:
        for sig, previous in previous_handlers.items():
            signal.signal(sig, previous)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s %(levelname)s %(name)s: %(message)s',
    )
    run_forever()


if __name__ == '__main__':
    main()
