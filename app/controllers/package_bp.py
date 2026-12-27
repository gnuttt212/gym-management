import logging

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required

from app.extensions import csrf
from app.models.package import Invoice, Package, Subscription
from app.models.user import UserRoleEnum
from app.services import payment_service
from app.utils.decorators import role_required

package_bp = Blueprint('package', __name__, url_prefix='/packages')
logger = logging.getLogger(__name__)


@package_bp.route('/')
def index():
    packages = Package.get_active_packages()
    current_subscription = None
    has_active_subscription = False
    has_purchase_history = False
    can_purchase = False
    pending_counter_request = None
    pending_counter_code = None
    if current_user.is_authenticated and current_user.role in (
        UserRoleEnum.CUSTOMER,
        UserRoleEnum.MEMBER,
    ):
        current_subscription = Subscription.get_latest_valid_by_member(
            current_user.id
        )
        has_active_subscription = current_subscription is not None
        has_purchase_history = (
            has_active_subscription
            or Subscription.has_any_by_member(current_user.id)
        )
        can_purchase = not has_active_subscription
        pending_counter_request = Subscription.get_pending_payment_by_user(
            current_user.id
        )
        if pending_counter_request is not None:
            pending_counter_code = Subscription.get_pending_code(
                pending_counter_request.id
            )
    return render_template(
        'packages/index.html',
        packages=packages,
        current_subscription=current_subscription,
        can_purchase=can_purchase,
        has_active_subscription=has_active_subscription,
        has_purchase_history=has_purchase_history,
        pending_counter_request=pending_counter_request,
        pending_counter_code=pending_counter_code,
    )


def _start_checkout(package, flow: str):
    # Nối trực tiếp để giữ literal {CHECKOUT_SESSION_ID} cho Stripe thay thế.
    success_url = (
        url_for('package.payment_success', _external=True)
        + '?session_id={CHECKOUT_SESSION_ID}'
    )
    cancel_url = url_for('package.payment_cancel', _external=True)
    try:
        checkout_url = payment_service.create_checkout_session(
            user_id=current_user.id,
            customer_email=current_user.email,
            package=package,
            success_url=success_url,
            cancel_url=cancel_url,
            secret_key=current_app.config.get('STRIPE_SECRET_KEY', ''),
            flow=flow,
        )
    except (
        payment_service.PaymentConfigError,
        payment_service.PaymentGatewayError,
    ) as exc:
        logger.warning('Không thể tạo phiên thanh toán Stripe: %s', exc)
        flash(
            'Không thể khởi tạo thanh toán trực tuyến. Vui lòng thử lại sau.',
            'danger',
        )
        return redirect(url_for('package.index'))
    return redirect(checkout_url)


@package_bp.route('/<int:package_id>/checkout', methods=['POST'])
@role_required(UserRoleEnum.CUSTOMER, UserRoleEnum.MEMBER)
def checkout(package_id):
    package = Package.get_by_id(package_id)
    if package is None or not package.is_active:
        flash(
            'Gói tập không tồn tại hoặc đã ngừng kinh doanh.',
            'warning',
        )
        return redirect(url_for('package.index'))
    if Subscription.get_pending_payment_by_user(current_user.id) is not None:
        flash(
            'Bạn đang có yêu cầu thanh toán tại quầy chờ xử lý. '
            'Vui lòng hoàn tất hoặc hủy yêu cầu tại quầy trước khi '
            'thanh toán trực tuyến.',
            'warning',
        )
        return redirect(url_for('package.index'))
    if Subscription.has_active_subscription(current_user.id):
        flash(
            'Bạn đang có gói tập hợp lệ. Vui lòng sử dụng chức năng gia hạn.',
            'warning',
        )
        return redirect(url_for('package.index'))
    return _start_checkout(package, 'new_purchase')


@package_bp.route('/<int:package_id>/renew', methods=['POST'])
@role_required(UserRoleEnum.CUSTOMER, UserRoleEnum.MEMBER)
def renew(package_id):
    package = Package.get_by_id(package_id)
    if package is None or not package.is_active:
        flash(
            'Gói tập không tồn tại hoặc đã ngừng kinh doanh.',
            'warning',
        )
        return redirect(url_for('package.index'))
    if Subscription.get_pending_payment_by_user(current_user.id) is not None:
        flash(
            'Bạn đang có yêu cầu thanh toán tại quầy chờ xử lý. '
            'Vui lòng hoàn tất hoặc hủy yêu cầu tại quầy trước khi '
            'thanh toán trực tuyến.',
            'warning',
        )
        return redirect(url_for('package.index'))
    current_subscription = Subscription.get_latest_valid_by_member(
        current_user.id
    )
    if current_subscription is None and not Subscription.has_any_by_member(
        current_user.id
    ):
        flash('Bạn chưa có gói tập để gia hạn.', 'warning')
        return redirect(url_for('package.index'))
    if (
        current_subscription is not None
        and current_subscription.package_id != package.id
    ):
        flash('Chỉ có thể gia hạn gói tập hiện tại.', 'warning')
        return redirect(url_for('package.index'))
    return _start_checkout(package, 'renewal')


@package_bp.route('/payment/webhook', methods=['POST'])
@csrf.exempt
def payment_webhook():
    payload = request.get_data()
    sig_header = request.headers.get('Stripe-Signature')
    webhook_secret = current_app.config.get('STRIPE_WEBHOOK_SECRET', '')
    try:
        result = payment_service.handle_stripe_webhook(
            payload, sig_header, webhook_secret
        )
    except payment_service.PaymentVerificationError as exc:
        logger.warning('Webhook Stripe không hợp lệ: %s', exc)
        return 'Bad Request', 400
    except Exception:
        logger.exception('Lỗi hệ thống khi xử lý webhook Stripe')
        return 'Internal Server Error', 500
    logger.info(
        'Đã xử lý webhook Stripe: status=%s',
        getattr(result, 'status', None),
    )
    return 'OK', 200


@package_bp.route('/payment/success')
@login_required
def payment_success():
    session_id = request.args.get('session_id', '').strip()
    invoice = Invoice.get_by_transaction_ref(session_id)
    if invoice is None:
        return render_template(
            'packages/success.html',
            invoice=None,
            subscription=None,
            session_id=session_id,
        )
    if invoice.user_id != current_user.id:
        abort(403)
    return render_template(
        'packages/success.html',
        invoice=invoice,
        subscription=invoice.subscription,
        session_id=session_id,
    )


@package_bp.route('/payment/cancel')
@login_required
def payment_cancel():
    return render_template('packages/cancel.html')
