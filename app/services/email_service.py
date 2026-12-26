"""Gửi email thông báo giao dịch qua console hoặc SMTP."""

import logging
from datetime import datetime

from flask import current_app
from flask_mail import Message

from app.extensions import mail
from app.models import Invoice, Notification, Subscription, User
from app.utils.db import db_transaction

logger = logging.getLogger(__name__)


def _find_notification(
    notification_id: int, user_id: int
) -> Notification | None:
    for notification in Notification.get_by_user(user_id):
        if notification.id == notification_id:
            return notification
    return None


def _build_body(notification, user, subscription, invoice) -> str:
    greeting_name = user.full_name if user is not None else "Quý khách"
    lines = [f"Xin chào {greeting_name},", ""]
    if notification.content:
        lines.append(notification.content)

    if subscription is not None:
        package = subscription.package
        if package is not None:
            lines.append(f"Gói tập: {package.name}")
        if subscription.start_date and subscription.end_date:
            lines.append(
                "Thời hạn: "
                f"{subscription.start_date:%d/%m/%Y} - "
                f"{subscription.end_date:%d/%m/%Y}"
            )
        if subscription.status == Subscription.PENDING_ASSIGNMENT:
            status_text = "Chờ phân công HLV"
        elif subscription.status == Subscription.ACTIVE:
            status_text = "Đang hoạt động"
        else:
            status_text = subscription.status
        if (
            subscription.trainer is not None
            and subscription.trainer.user is not None
        ):
            status_text = (
                f"{status_text} "
                f"(HLV: {subscription.trainer.user.full_name})"
            )
        lines.append(f"Trạng thái phân công: {status_text}")

    if invoice is not None:
        lines.append(f"Số tiền: {invoice.amount}")
        if invoice.transaction_ref:
            lines.append(f"Mã giao dịch: {invoice.transaction_ref}")
    return "\n".join(lines)


def send_notification_email(
    notification_id: int,
    user_id: int,
    subscription_id: int,
    invoice_id: int,
    is_final_attempt: bool = False,
) -> dict:
    """Gửi email xác nhận thanh toán và cập nhật trạng thái thông báo."""
    notification = _find_notification(notification_id, user_id)
    if notification is None:
        logger.warning(
            "Không tìm thấy thông báo %s để gửi email", notification_id
        )
        return {"status": "not_found"}
    if notification.status == "SENT":
        return {"status": "already_sent"}

    user = User.get_by_id(user_id)
    subscription = Subscription.get_by_id(subscription_id)
    invoice = next(
        (
            item
            for item in Invoice.get_by_member(user_id)
            if item.id == invoice_id
        ),
        None,
    )
    subject = notification.title
    body = _build_body(notification, user, subscription, invoice)
    backend = (
        current_app.config.get("MAIL_BACKEND", "console").strip().lower()
    )

    try:
        if backend == "smtp":
            recipient = user.email if user is not None else ""
            msg = Message(
                subject=subject,
                recipients=[recipient] if recipient else [],
                body=body,
            )
            mail.send(msg)
        else:
            recipient = user.email if user is not None else str(user_id)
            logger.info(
                "Email [console] tới=%s tiêu đề=%s\n%s",
                recipient,
                subject,
                body,
            )
    except Exception as exc:
        if is_final_attempt:
            with db_transaction():
                Notification.update_status(
                    notification_id, "FAILED", str(exc), None
                )
        else:
            logger.warning("Gửi email thất bại, sẽ thử lại: %s", exc)
        raise

    with db_transaction():
        Notification.update_status(
            notification_id, "SENT", None, datetime.utcnow()
        )
    return {"status": "sent"}
