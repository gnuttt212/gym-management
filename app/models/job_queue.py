from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Column, DateTime, Integer, String, Text, func, select

from app.extensions import db
from app.models.base import BaseModel


class JobQueue(BaseModel):
    __tablename__ = 'job_queue'

    job_type = Column(String(50), nullable=False, index=True)
    payload = Column(JSON)
    status = Column(String(20), nullable=False, default='PENDING', index=True)
    attempts = Column(Integer, nullable=False, default=0)
    max_attempts = Column(Integer, nullable=False, default=3)
    last_error = Column(Text)
    scheduled_at = Column(DateTime, nullable=False, default=func.now())

    @classmethod
    def enqueue(
        cls,
        job_type: str,
        payload: dict | None = None,
        max_attempts: int = 3,
    ) -> JobQueue:
        job = cls(
            job_type=job_type,
            payload=payload,
            status='PENDING',
            attempts=0,
            max_attempts=max_attempts,
        )
        db.session.add(job)
        db.session.flush()
        return job

    @classmethod
    def claim_next(cls, job_type: str | None = None) -> JobQueue | None:
        stmt = select(cls).where(
            cls.status == 'PENDING',
            cls.scheduled_at <= datetime.now(),
        )
        if job_type is not None:
            stmt = stmt.where(cls.job_type == job_type)
        stmt = (
            stmt.order_by(cls.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        job = db.session.execute(stmt).scalar_one_or_none()
        if job is None:
            return None
        job.status = 'PROCESSING'
        job.attempts += 1
        db.session.flush()
        return job

    @classmethod
    def mark_done(cls, job_id: int) -> JobQueue | None:
        job = db.session.get(cls, job_id)
        if job is None:
            return None
        job.status = 'DONE'
        job.last_error = None
        db.session.flush()
        return job

    @classmethod
    def mark_failed(cls, job_id: int, error_message: str) -> JobQueue | None:
        job = db.session.get(cls, job_id)
        if job is None:
            return None
        job.last_error = error_message
        if job.attempts < job.max_attempts:
            job.status = 'PENDING'
        else:
            job.status = 'FAILED'
        db.session.flush()
        return job
