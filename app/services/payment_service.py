from __future__ import annotations

import hashlib
import hmac
import secrets
from decimal import Decimal

from flask import current_app, url_for

from app.extensions import db
from app.models.job_queue import JobQueue
from app.models.package import (
    ACTIVE_STATUS,
    PENDING_ASSIGNMENT_STATUS,
    Invoice,
    Package,
    Subscription,
)
from app.models.user import User
from app.services.email_service import queue_confirmation_email
from app.utils import compute_subscription_dates


def generate_transaction_ref(prefix: str = 'ONL') -> str:
    """Sinh mã giao dịch duy nhất."""
    return f'{prefix}-{secrets.token_hex(6).upper()}'


def sign_payment_payload(
    user_id: int,
    package_id: int,
    amount: Decimal | str,
    transaction_ref: str,
    status: str,
) -> str:
    """Ký HMAC-SHA256 cho payload cổng thanh toán mô phỏng."""
    secret = str(current_app.config.get('SECRET_KEY', 'dev-secret-key')).encode(
        'utf-8'
    )
    amount_str = str(Decimal(str(amount)).quantize(Decimal('0.01')))
    message = (
        f'{user_id}|{package_id}|{amount_str}|{transaction_ref}|{status}'
    ).encode('utf-8')
    return hmac.new(secret, message, hashlib.sha256).hexdigest()


def verify_payment_signature(
    user_id: int,
    package_id: int,
    amount: Decimal | str,
    transaction_ref: str,
    status: str,
    signature: str | None,
) -> bool:
    if not signature:
        return False
    expected = sign_payment_payload(
        user_id, package_id, amount, transaction_ref, status
    )
    return hmac.compare_digest(expected, signature)


def create_payment_url(
    user_id: int,
    package: Package,
    transaction_ref: str | None = None,
) -> tuple[str, str]:
    """Tạo URL chuyển hướng tới cổng thanh toán trực tuyến mô phỏng."""
    ref = transaction_ref or generate_transaction_ref('ONL')
    amount_str = str(Decimal(str(package.price)).quantize(Decimal('0.01')))
    init_sig = sign_payment_payload(
        user_id, package.id, amount_str, ref, 'INIT'
    )
    payment_url = url_for(
        'member.payment_gateway',
        package_id=package.id,
        ref=ref,
        sig=init_sig,
    )
    return payment_url, ref


def complete_paid_subscription(
    *,
    user: User,
    package: Package,
    amount: Decimal,
    payment_method: str,
    transaction_ref: str,
    gateway_response: dict | None = None,
    existing_subscription: Subscription | None = None,
) -> tuple[Subscription, Invoice, int, list[int]]:
    """Hoàn tất thanh toán gói tập trong 1 transaction (BR-02, BR-03, BR-04, BR-05).

    Trả về: (subscription, invoice, notification_id, job_ids)
    """
    latest_valid = Subscription.get_latest_valid_by_member(user.id)
    is_renewal = latest_valid is not None
    # Gia hạn khi đã có HLV -> giữ nguyên HLV & ACTIVE; mua mới / chưa có HLV -> PENDING_ASSIGNMENT
    keep_trainer_id = (
        latest_valid.trainer_id
        if (latest_valid is not None and latest_valid.trainer_id is not None)
        else None
    )
    start_date, end_date = compute_subscription_dates(
        duration_months=package.duration_months,
        latest_valid_end_date=(
            latest_valid.end_date if latest_valid is not None else None
        ),
    )

    User.activate_member_role(user.id)

    if keep_trainer_id is not None:
        sub_status = ACTIVE_STATUS
        assigned_trainer_id = keep_trainer_id
    else:
        sub_status = PENDING_ASSIGNMENT_STATUS
        assigned_trainer_id = None

    if existing_subscription is not None:
        existing_subscription.package_id = package.id
        existing_subscription.trainer_id = assigned_trainer_id
        existing_subscription.start_date = start_date
        existing_subscription.end_date = end_date
        existing_subscription.status = sub_status
        db.session.flush()
        subscription = existing_subscription
    else:
        subscription = Subscription.create_subscription(
            user_id=user.id,
            package_id=package.id,
            start_date=start_date,
            end_date=end_date,
            status=sub_status,
            trainer_id=assigned_trainer_id,
        )

    invoice = Invoice.create_invoice(
        user_id=user.id,
        subscription_id=subscription.id,
        amount=amount,
        payment_method=payment_method,
        payment_status='PAID',
        transaction_ref=transaction_ref,
        gateway_response=gateway_response,
    )

    notification = queue_confirmation_email(
        user=user,
        subscription=subscription,
        invoice=invoice,
        package=package,
        is_renewal=is_renewal,
    )

    job_ids: list[int] = []
    if sub_status == PENDING_ASSIGNMENT_STATUS:
        trainer_job = JobQueue.enqueue(
            job_type='trainer.assign',
            payload={'subscription_id': subscription.id},
            max_attempts=3,
        )
        job_ids.append(trainer_job.id)

    email_job = JobQueue.enqueue(
        job_type='email.send_confirmation',
        payload={'notification_id': notification.id},
        max_attempts=3,
    )
    job_ids.append(email_job.id)

    return subscription, invoice, notification.id, job_ids
