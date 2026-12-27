import logging
from dataclasses import dataclass
from datetime import date

from sqlalchemy.exc import IntegrityError

from app.models import (
    Invoice,
    Notification,
    Package,
    Subscription,
    User,
    UserRoleEnum,
)
from app.services.payment_fulfillment import (
    build_payment_message,
    compute_renewal_window,
)
from app.utils import to_decimal
from app.utils.db import db_transaction
from app.workers.dispatch import dispatch_task
from app.workers.tasks import assign_trainer_task, send_email_task

logger = logging.getLogger(__name__)

CUSTOMER_ROLES = (UserRoleEnum.CUSTOMER, UserRoleEnum.MEMBER)
ALLOWED_COUNTER_METHODS = ("CASH", "BANK_TRANSFER")


@dataclass
class CounterPaymentResult:
    status: str
    subscription_id: int | None = None
    invoice_id: int | None = None
    notification_id: int | None = None
    subscription_status: str | None = None
    customer_name: str | None = None
    package_name: str | None = None
    transaction_ref: str | None = None


def create_payment_request(customer_id: int, package_id: int) -> str:
    with db_transaction():
        user = User.get_by_id(customer_id, for_update=True)
        if user is None:
            return "customer_not_found"
        if user.role not in CUSTOMER_ROLES:
            return "invalid_customer_role"
        if user.status == "LOCKED":
            return "customer_locked"
        package = Package.get_by_id(package_id)
        if package is None:
            return "package_not_found"
        if not package.is_active:
            return "package_inactive"
        pending = Subscription.get_pending_payment_by_user(
            customer_id, for_update=True
        )
        if pending is not None:
            return "already_pending"
        Subscription.create_pending_payment(customer_id, package_id)
        return "created"


def cancel_payment(subscription_id: int) -> str:
    subscription = Subscription.get_by_id(subscription_id)
    if subscription is None:
        return "not_found"
    user_id = subscription.user_id
    with db_transaction():
        user = User.get_by_id(user_id, for_update=True)
        if user is None:
            return "not_found"
        cancelled = Subscription.cancel_pending_payment(subscription_id)
        if cancelled is None:
            return "not_pending"
        return "cancelled"


def confirm_payment(
    subscription_id: int, payment_method: str
) -> CounterPaymentResult:
    if payment_method not in ALLOWED_COUNTER_METHODS:
        return CounterPaymentResult(status="invalid_payment_method")
    subscription = Subscription.get_by_id(subscription_id)
    if subscription is None:
        return CounterPaymentResult(status="not_found")
    user_id = subscription.user_id
    try:
        with db_transaction():
            user = User.get_by_id(user_id, for_update=True)
            if user is None:
                return CounterPaymentResult(status="not_found")
            pending = Subscription.get_by_id(
                subscription_id, for_update=True
            )
            if pending is None or pending.user_id != user.id:
                return CounterPaymentResult(status="not_found")
            if pending.status != Subscription.PENDING_PAYMENT:
                return CounterPaymentResult(status="already_processed")
            if user.status == "LOCKED":
                return CounterPaymentResult(status="customer_locked")
            if user.role not in CUSTOMER_ROLES:
                return CounterPaymentResult(status="invalid_customer_role")
            package = Package.get_by_id(pending.package_id)
            if package is None:
                return CounterPaymentResult(status="package_not_found")
            existing_valid = Subscription.get_latest_valid_by_member(
                user.id, for_update=True
            )
            start_date, end_date, trainer_id, subscription_status = (
                compute_renewal_window(existing_valid, package, date.today())
            )
            completed = Subscription.complete_pending_payment(
                pending.id,
                start_date,
                end_date,
                trainer_id,
                subscription_status,
            )
            if completed is None:
                return CounterPaymentResult(status="already_processed")
            User.activate_member_role(user.id)
            amount = to_decimal(package.price)
            transaction_ref = Subscription.get_pending_code(pending.id)
            invoice = Invoice.create_invoice(
                user_id=user.id,
                subscription_id=pending.id,
                amount=amount,
                payment_method=payment_method,
                payment_status="PAID",
                transaction_ref=transaction_ref,
                gateway_response=None,
            )
            is_renewal = Subscription.has_any_by_member(
                user.id, exclude_id=pending.id
            )
            title, content = build_payment_message(
                is_renewal, package, amount, end_date, transaction_ref
            )
            notification = Notification.create_notification(
                user_id=user.id,
                channel="EMAIL",
                notif_type="PAYMENT_SUCCESS",
                title=title,
                content=content,
                meta_data={
                    "subscription_id": pending.id,
                    "invoice_id": invoice.id,
                    "transaction_ref": transaction_ref,
                },
            )
            result = CounterPaymentResult(
                status="success",
                subscription_id=pending.id,
                invoice_id=invoice.id,
                notification_id=notification.id,
                subscription_status=subscription_status,
                customer_name=user.full_name,
                package_name=package.name,
                transaction_ref=transaction_ref,
            )
            needs_trainer = trainer_id is None
    except IntegrityError:
        logger.warning(
            "Xác nhận thanh toán quầy trùng cho subscription %s",
            subscription_id,
        )
        return CounterPaymentResult(status="already_processed")

    dispatch_task(
        send_email_task,
        result.notification_id,
        user_id,
        result.subscription_id,
        result.invoice_id,
    )
    if needs_trainer:
        dispatch_task(assign_trainer_task, result.subscription_id)
    return result
