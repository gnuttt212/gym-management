from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel


class Notification(BaseModel):
    __tablename__ = 'notifications'

    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), nullable=False)
    channel: Mapped[str | None] = mapped_column(String(20))
    type: Mapped[str | None] = mapped_column(String(30))
    title: Mapped[str | None] = mapped_column(String(200))
    content: Mapped[str | None] = mapped_column(Text)
    meta_data: Mapped[dict | None] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default='PENDING')
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    error_message: Mapped[str | None] = mapped_column(Text)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime)

    user = relationship('User')

    @classmethod
    def create_notification(
        cls,
        user_id: int,
        channel: str,
        type: str,
        title: str,
        content: str,
        meta_data: dict,
    ) -> 'Notification':
        raise NotImplementedError('Notification.create_notification is not implemented yet')

    @classmethod
    def mark_as_read(cls, notification_id: int) -> bool:
        raise NotImplementedError('Notification.mark_as_read is not implemented yet')

    @classmethod
    def get_unread_by_user(cls, user_id: int) -> list['Notification']:
        raise NotImplementedError('Notification.get_unread_by_user is not implemented yet')

    @classmethod
    def get_failed_notifications(cls) -> list['Notification']:
        raise NotImplementedError('Notification.get_failed_notifications is not implemented yet')
