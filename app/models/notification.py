from __future__ import annotations

from datetime import datetime

from ..extensions import db


class Notification(db.Model):
    __tablename__ = 'notifications'

    notification_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey('users.user_id'), nullable=False
    )
    channel = db.Column(db.String(20))
    type = db.Column(db.String(30))
    title = db.Column(db.String(200))
    content = db.Column(db.Text)
    meta_data = db.Column(db.JSON)
    status = db.Column(db.String(20), nullable=False, default='PENDING')
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    error_message = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    sent_at = db.Column(db.DateTime, nullable=True)

    user = db.relationship('User', back_populates='notifications')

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
