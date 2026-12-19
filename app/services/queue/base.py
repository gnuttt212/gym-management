from __future__ import annotations

from abc import ABC, abstractmethod


class MessageQueue(ABC):
    """Giao diện hàng đợi công việc nền."""

    @abstractmethod
    def enqueue(
        self,
        job_type: str,
        payload: dict | None = None,
        max_attempts: int = 3,
    ) -> int:
        """Đưa job vào hàng đợi và trả về id của job."""
        raise NotImplementedError
