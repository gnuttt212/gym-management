from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    String,
    Text,
    select,
)
from sqlalchemy.orm import relationship

from app.extensions import db
from app.models.base import BaseModel


class Notification(BaseModel):
    __tablename__ = 'notifications'

    user_id = Column(ForeignKey('users.id'), nullable=False)
    channel = Column(String(20), nullable=False)
    type = Column(String(30), nullable=False)
    title = Column(String(200), nullable=False)
    content = Column(Text)
    meta_data = Column(JSON)
    status = Column(String(20), nullable=False, default='PENDING')
    is_read = Column(Boolean, nullable=False, default=False)
    error_message = Column(Text)
    sent_at = Column(DateTime)

    user = relationship('User')

    @classmethod
    def create_notification(
        cls,
        user_id: int,
        channel: str,
        notif_type: str,
        title: str,
        content: str,
        meta_data: dict | None = None,
    ) -> Notification:
        notification = cls(
            user_id=user_id,
            channel=channel,
            type=notif_type,
            title=title,
            content=content,
            meta_data=meta_data,
            status='PENDING',
            is_read=False,
        )
        db.session.add(notification)
        db.session.flush()
        return notification

    @classmethod
    def update_status(
        cls,
        notification_id: int,
        status: str,
        error_message: str | None,
        sent_at: datetime | None,
    ) -> Notification | None:
        notification = db.session.get(cls, notification_id)
        if notification is None:
            return None
        notification.status = status
        notification.error_message = error_message
        notification.sent_at = sent_at
        db.session.flush()
        return notification

    @classmethod
    def get_by_user(
        cls, user_id: int, channel: str | None = None
    ) -> list[Notification]:
        stmt = select(cls).where(cls.user_id == user_id)
        if channel is not None:
            stmt = stmt.where(cls.channel == channel)
        stmt = stmt.order_by(cls.created_at.desc(), cls.id.desc())
        return list(db.session.scalars(stmt).all())

    @classmethod
    def get_failed_emails(cls) -> list[Notification]:
        stmt = (
            select(cls)
            .where(cls.channel == 'EMAIL', cls.status == 'FAILED')
            .order_by(cls.id)
        )
        return list(db.session.scalars(stmt).all())
