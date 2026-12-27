from app.models import Package, Subscription, User, UserRoleEnum
from app.utils.db import db_transaction

CUSTOMER_ROLES = (UserRoleEnum.CUSTOMER, UserRoleEnum.MEMBER)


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
