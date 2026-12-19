from __future__ import annotations

from datetime import datetime

from flask import current_app
from flask_mail import Message

from app.extensions import db, mail
from app.models.notification import Notification
from app.models.package import Invoice, Package, Subscription
from app.models.user import User
from app.utils import PAYMENT_METHOD_LABELS, format_vnd


def build_confirmation_email_content(
    user: User,
    subscription: Subscription,
    invoice: Invoice,
    package: Package,
    is_renewal: bool = False,
) -> tuple[str, str]:
    """Tạo tiêu đề và nội dung email xác nhận gói tập (UC-16)."""
    action_label = 'gia hạn' if is_renewal else 'đăng ký'
    title = f'[GYM Manager] Xác nhận {action_label} gói tập {package.name}'
    method_label = PAYMENT_METHOD_LABELS.get(
        invoice.payment_method or '', invoice.payment_method or 'Không rõ'
    )
    start_str = (
        subscription.start_date.strftime('%d/%m/%Y')
        if subscription.start_date
        else 'N/A'
    )
    end_str = (
        subscription.end_date.strftime('%d/%m/%Y')
        if subscription.end_date
        else 'N/A'
    )
    content = (
        f'Xin chào {user.full_name},\n\n'
        f'GYM Manager xác nhận bạn đã {action_label} thành công gói tập.\n'
        f'- Gói tập: {package.name} ({package.duration_months} tháng)\n'
        f'- Thời hạn: từ {start_str} đến {end_str}\n'
        f'- Số tiền thanh toán: {format_vnd(invoice.amount)}\n'
        f'- Phương thức: {method_label}\n'
        f'- Mã giao dịch: {invoice.transaction_ref or f"INV-{invoice.id}"}\n\n'
        f'Cảm ơn bạn đã đồng hành cùng GYM Manager!'
    )
    return title, content


def queue_confirmation_email(
    user: User,
    subscription: Subscription,
    invoice: Invoice,
    package: Package,
    is_renewal: bool = False,
) -> Notification:
    """Tạo bản ghi Notification EMAIL ở trạng thái PENDING (gọi trong transaction thanh toán)."""
    title, content = build_confirmation_email_content(
        user, subscription, invoice, package, is_renewal=is_renewal
    )
    return Notification.create_notification(
        user_id=user.id,
        channel='EMAIL',
        notif_type='SUBSCRIPTION_CONFIRMATION',
        title=title,
        content=content,
        meta_data={
            'subscription_id': subscription.id,
            'invoice_id': invoice.id,
            'package_id': package.id,
            'transaction_ref': invoice.transaction_ref,
            'is_renewal': is_renewal,
        },
    )


def send_notification_email(notification_id: int) -> tuple[bool, str | None]:
    """Gửi email cho 1 Notification và cập nhật SENT / FAILED (UC-16).

    Khi chưa cấu hình SMTP (môi trường dev/testing), hệ thống ghi log mô phỏng
    và đánh dấu SENT với metadata simulated=True.
    """
    notif = db.session.get(Notification, notification_id)
    if notif is None or notif.user is None:
        return False, 'Không tìm thấy thông báo hoặc người nhận.'

    if notif.status == 'SENT':
        return True, None

    mail_username = current_app.config.get('MAIL_USERNAME')
    mail_sender = (
        current_app.config.get('MAIL_DEFAULT_SENDER')
        or mail_username
        or 'noreply@gym-manager.local'
    )
    is_testing = bool(current_app.config.get('TESTING'))
    simulate_mail = is_testing or not mail_username

    try:
        if simulate_mail:
            current_app.logger.info(
                '[EMAIL SIMULATED] To=%s | Subject=%s',
                notif.user.email,
                notif.title,
            )
            meta = dict(notif.meta_data or {})
            meta['simulated'] = True
            notif.meta_data = meta
        else:
            msg = Message(
                subject=notif.title or 'Thông báo từ GYM Manager',
                sender=mail_sender,
                recipients=[notif.user.email],
                body=notif.content or '',
            )
            mail.send(msg)

        Notification.update_status(
            notification_id=notif.id,
            status='SENT',
            error_message=None,
            sent_at=datetime.now(),
        )
        return True, None
    except Exception as exc:
        err = str(exc)
        current_app.logger.warning(
            'Gửi email thất bại cho notification #%s: %s', notif.id, err
        )
        Notification.update_status(
            notification_id=notif.id,
            status='FAILED',
            error_message=err,
            sent_at=None,
        )
        return False, err
