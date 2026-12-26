"""Tích hợp Stripe Checkout và xử lý webhook thanh toán."""

import logging
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

import stripe
from dateutil.relativedelta import relativedelta
from sqlalchemy.exc import IntegrityError

from app.models import Invoice, Notification, Package, Subscription, User
from app.utils.db import db_transaction
from app.workers.dispatch import dispatch_task
from app.workers.tasks import assign_trainer_task, send_email_task

logger = logging.getLogger(__name__)


class PaymentConfigError(Exception):
    """Thiếu cấu hình thanh toán cần thiết."""


class PaymentVerificationError(Exception):
    """Webhook không hợp lệ hoặc không xác thực được."""


class PaymentGatewayError(Exception):
    """Lỗi khi gọi cổng thanh toán Stripe."""


@dataclass
class FulfillmentResult:
    status: str
    invoice_id: int | None = None
    subscription_id: int | None = None
    already_processed: bool = False


def _as_dict(value) -> dict:
    if isinstance(value, dict):
        return value
    to_dict_recursive = getattr(value, "to_dict_recursive", None)
    if callable(to_dict_recursive):
        return to_dict_recursive()
    try:
        return dict(value)
    except (TypeError, ValueError):
        return {}


def _parse_int(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def create_checkout_session(
    user_id: int,
    customer_email: str,
    package: Package,
    success_url: str,
    cancel_url: str,
    secret_key: str,
    flow: str = "new_purchase",
) -> str:
    """Tạo Stripe Checkout Session và trả về URL thanh toán."""
    if not secret_key or not secret_key.strip():
        raise PaymentConfigError("Thiếu cấu hình Stripe secret key.")

    stripe.api_key = secret_key.strip()
    try:
        session = stripe.checkout.Session.create(
            mode="payment",
            # Chỉ nhận thẻ để webhook completed luôn có payment_status='paid'.
            payment_method_types=["card"],
            customer_email=customer_email,
            line_items=[
                {
                    "price_data": {
                        "currency": "vnd",
                        "unit_amount": int(package.price),
                        "product_data": {"name": package.name},
                    },
                    "quantity": 1,
                }
            ],
            client_reference_id=str(user_id),
            metadata={
                "user_id": str(user_id),
                "package_id": str(package.id),
                "flow": flow,
            },
            success_url=success_url,
            cancel_url=cancel_url,
        )
    except Exception as exc:
        raise PaymentGatewayError(
            "Không thể tạo phiên thanh toán Stripe."
        ) from exc

    session_data = session if isinstance(session, dict) else None
    url = getattr(session, "url", None)
    if not isinstance(url, str) and session_data is not None:
        url = session_data.get("url")
    if not isinstance(url, str) or not url.strip():
        raise PaymentGatewayError("Stripe không trả về URL thanh toán.")
    return url.strip()


def verify_webhook_event(
    payload: bytes, sig_header: str | None, webhook_secret: str
) -> dict:
    """Xác thực Stripe-Signature và trả event dạng dict."""
    if not webhook_secret or not webhook_secret.strip():
        raise PaymentVerificationError(
            "Thiếu cấu hình Stripe webhook secret."
        )
    if not sig_header:
        raise PaymentVerificationError("Thiếu Stripe-Signature.")
    if not payload:
        raise PaymentVerificationError("Payload webhook rỗng.")
    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, webhook_secret.strip()
        )
    except Exception as exc:
        raise PaymentVerificationError(
            "Chữ ký hoặc payload webhook không hợp lệ."
        ) from exc
    return _as_dict(event)


def fulfill_checkout_session(session_obj: dict) -> FulfillmentResult:
    """Ghi nhận thanh toán Stripe thành công vào DB và đẩy task nền."""
    session = _as_dict(session_obj)
    metadata = _as_dict(session.get("metadata"))
    payment_status = session.get("payment_status")
    flow = metadata.get("flow")

    if payment_status != "paid" or flow not in ("new_purchase", "renewal"):
        logger.warning(
            "Bỏ qua checkout session %s (payment_status=%s, flow=%s)",
            session.get("id"),
            payment_status,
            flow,
        )
        return FulfillmentResult(status="ignored")

    transaction_ref = session.get("id")
    if not isinstance(transaction_ref, str) or not transaction_ref.strip():
        logger.error("Checkout session thiếu id giao dịch Stripe.")
        return FulfillmentResult(status="permanent_error")
    transaction_ref = transaction_ref.strip()

    currency = (session.get("currency") or "").strip().lower()
    user_id = _parse_int(metadata.get("user_id"))
    package_id = _parse_int(metadata.get("package_id"))
    amount_total = _parse_int(session.get("amount_total"))
    if (
        currency != "vnd"
        or user_id is None
        or package_id is None
        or amount_total is None
        or amount_total < 0
    ):
        logger.error(
            "Checkout session %s có dữ liệu không hợp lệ "
            "(currency=%s, user_id=%s, package_id=%s, amount_total=%s)",
            transaction_ref,
            session.get("currency"),
            metadata.get("user_id"),
            metadata.get("package_id"),
            session.get("amount_total"),
        )
        return FulfillmentResult(status="permanent_error")

    # Idempotency: Stripe có thể gửi lặp cùng session.id; không tạo trùng.
    if Invoice.exists_by_transaction_ref(transaction_ref):
        return FulfillmentResult(status="duplicate", already_processed=True)

    user = User.get_by_id(user_id)
    package = Package.get_by_id(package_id)
    if user is None or package is None or user.status == "LOCKED":
        logger.error(
            "Checkout session %s không tìm thấy user/package hợp lệ "
            "hoặc user bị khóa (user_id=%s, package_id=%s)",
            transaction_ref,
            user_id,
            package_id,
        )
        return FulfillmentResult(status="permanent_error")

    try:
        with db_transaction():
            today = date.today()
            existing_valid = Subscription.get_latest_valid_by_member(
                user_id, for_update=(flow == "renewal")
            )
            if flow == "renewal":
                if existing_valid is not None:
                    start_date = existing_valid.end_date + timedelta(days=1)
                    end_date = existing_valid.end_date + relativedelta(
                        months=package.duration_months
                    )
                    assigned_trainer_id = existing_valid.trainer_id
                else:
                    start_date = today
                    end_date = start_date + relativedelta(
                        months=package.duration_months
                    )
                    assigned_trainer_id = None
            else:
                start_date = today
                end_date = start_date + relativedelta(
                    months=package.duration_months
                )
                assigned_trainer_id = (
                    existing_valid.trainer_id
                    if existing_valid is not None
                    else None
                )
                if existing_valid is not None:
                    logger.warning(
                        "User %s đã có gói hợp lệ (%s) nhưng thanh toán thêm "
                        "session %s; vẫn ghi nhận giao dịch mới",
                        user_id,
                        existing_valid.id,
                        transaction_ref,
                    )
            subscription_status = (
                Subscription.ACTIVE
                if assigned_trainer_id is not None
                else Subscription.PENDING_ASSIGNMENT
            )
            User.activate_member_role(user_id)
            subscription = Subscription.create_subscription(
                user_id=user_id,
                package_id=package.id,
                start_date=start_date,
                end_date=end_date,
                status=subscription_status,
                trainer_id=assigned_trainer_id,
            )
            # Tin amount_total của Stripe để khớp tiền kể cả khi Admin đổi giá.
            invoice = Invoice.create_invoice(
                user_id=user_id,
                subscription_id=subscription.id,
                amount=Decimal(amount_total),
                payment_method="STRIPE",
                payment_status="PAID",
                transaction_ref=transaction_ref,
                gateway_response={
                    "event_type": "checkout.session.completed",
                    "payment_intent": session.get("payment_intent"),
                    "payment_status": payment_status,
                    "currency": session.get("currency"),
                },
            )
            if flow == "renewal":
                notification_title = "Gia hạn gói tập thành công"
                notification_content = (
                    f"Bạn đã gia hạn thành công gói {package.name} "
                    f"với số tiền {amount_total} VND. "
                    f"Thời hạn mới đến {end_date:%d/%m/%Y}. "
                    f"Mã giao dịch: {transaction_ref}."
                )
            else:
                notification_title = "Thanh toán gói tập thành công"
                notification_content = (
                    f"Bạn đã thanh toán thành công gói {package.name} "
                    f"với số tiền {amount_total} VND. "
                    f"Mã giao dịch: {transaction_ref}."
                )
            notification = Notification.create_notification(
                user_id=user_id,
                channel="EMAIL",
                notif_type="PAYMENT_SUCCESS",
                title=notification_title,
                content=notification_content,
                meta_data={
                    "subscription_id": subscription.id,
                    "invoice_id": invoice.id,
                    "transaction_ref": transaction_ref,
                },
            )
            subscription_id = subscription.id
            invoice_id = invoice.id
            notification_id = notification.id
    except IntegrityError:
        # Hai webhook đồng thời có thể cùng vượt qua kiểm tra tồn tại ở trên.
        logger.warning(
            "Webhook trùng transaction_ref %s khi ghi hóa đơn", transaction_ref
        )
        return FulfillmentResult(status="duplicate", already_processed=True)

    # Chỉ đẩy task sau khi giao dịch đã commit để worker đọc được dữ liệu.
    dispatch_task(
        send_email_task,
        notification_id,
        user_id,
        subscription_id,
        invoice_id,
    )
    if assigned_trainer_id is None:
        dispatch_task(assign_trainer_task, subscription_id)
    return FulfillmentResult(
        status="success",
        invoice_id=invoice_id,
        subscription_id=subscription_id,
    )


def handle_stripe_webhook(
    payload: bytes, sig_header: str | None, webhook_secret: str
) -> FulfillmentResult:
    """Xác thực webhook và định tuyến theo loại sự kiện Stripe."""
    event = verify_webhook_event(payload, sig_header, webhook_secret)
    event_type = event.get("type")
    if event_type == "checkout.session.completed":
        data = _as_dict(event.get("data"))
        session_obj = _as_dict(data.get("object"))
        return fulfill_checkout_session(session_obj)
    if event_type in (
        "checkout.session.expired",
        "checkout.session.async_payment_failed",
    ):
        logger.warning("Bỏ qua sự kiện Stripe %s", event_type)
        return FulfillmentResult(status="ignored")
    logger.info("Bỏ qua sự kiện Stripe không được xử lý: %s", event_type)
    return FulfillmentResult(status="ignored")
