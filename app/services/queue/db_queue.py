from __future__ import annotations

from app.models.job_queue import JobQueue
from app.services.queue.base import MessageQueue


class DbMessageQueue(MessageQueue):
    """Hàng đợi lưu trong bảng job_queue, ghi trong transaction của caller."""

    def enqueue(
        self,
        job_type: str,
        payload: dict | None = None,
        max_attempts: int = 3,
    ) -> int:
        job = JobQueue.enqueue(job_type, payload, max_attempts)
        return job.id
