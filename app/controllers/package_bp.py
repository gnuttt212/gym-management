from flask import Blueprint, render_template
from flask_login import current_user

from app.models.package import Package, Subscription
from app.models.user import UserRoleEnum

package_bp = Blueprint('package', __name__, url_prefix='/packages')


@package_bp.route('/')
def index():
    packages = Package.get_active_packages()
    has_active_subscription = False
    can_purchase = False
    if current_user.is_authenticated and current_user.role in (
        UserRoleEnum.CUSTOMER,
        UserRoleEnum.MEMBER,
    ):
        has_active_subscription = Subscription.has_active_subscription(
            current_user.id
        )
        can_purchase = not has_active_subscription
    return render_template(
        'packages/index.html',
        packages=packages,
        can_purchase=can_purchase,
        has_active_subscription=has_active_subscription,
    )
