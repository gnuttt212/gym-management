from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import cast

from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.decorators import role_required
from app.extensions import db
from app.models.package import Invoice, Package, Subscription
from app.models.user import User, UserRoleEnum
from app.models.workout import WorkoutDetail, WorkoutPlan
from app.services.async_tasks import dispatch_pending_jobs_safe
from app.services.payment_service import (
    complete_paid_subscription,
    create_payment_url,
    sign_payment_payload,
    verify_payment_signature,
)
from app.utils import DAYS_OF_WEEK

member_bp = Blueprint('member', __name__)


def _has_previous_paid_subscription(user_id: int) -> bool:
    stmt = (
        select(Invoice.id)
        .where(Invoice.user_id == user_id, Invoice.payment_status == 'PAID')
        .limit(1)
    )
    return db.session.execute(stmt).first() is not None


@member_bp.route('/packages/register')
@member_bp.route('/member/packages')
@role_required(UserRoleEnum.CUSTOMER, UserRoleEnum.MEMBER)
def packages():
    user = cast(User, current_user)
    active_packages = Package.get_active_packages()
    latest_sub = Subscription.get_latest_valid_by_member(user.id)
    is_renewal = _has_previous_paid_subscription(user.id)
    return render_template(
        'member/packages.html',
        packages=active_packages,
        latest_sub=latest_sub,
        is_renewal=is_renewal,
    )


@member_bp.route('/packages/checkout', methods=['POST'])
@role_required(UserRoleEnum.CUSTOMER, UserRoleEnum.MEMBER)
def checkout():
    user = cast(User, current_user)
    package_id_raw = request.form.get('package_id', '').strip()
    try:
        package_id = int(package_id_raw)
    except (TypeError, ValueError):
        flash('Gói tập không hợp lệ.', 'danger')
        return redirect(url_for('member.packages'))

    package = Package.get_by_id(package_id)
    if package is None or not package.is_active:
        flash('Gói tập không tồn tại hoặc đã ngừng áp dụng.', 'danger')
        return redirect(url_for('member.packages'))

    payment_url, _ref = create_payment_url(user.id, package)
    return redirect(payment_url)


@member_bp.route('/member/payment-gateway')
@role_required(UserRoleEnum.CUSTOMER, UserRoleEnum.MEMBER)
def payment_gateway():
    user = cast(User, current_user)
    package_id_raw = request.args.get('package_id', '').strip()
    ref = request.args.get('ref', '').strip()
    init_sig = request.args.get('sig', '').strip()

    try:
        package_id = int(package_id_raw)
    except (TypeError, ValueError):
        flash('Yêu cầu thanh toán không hợp lệ.', 'danger')
        return redirect(url_for('member.packages'))

    package = Package.get_by_id(package_id)
    if package is None or not package.is_active or not ref:
        flash('Gói tập hoặc mã giao dịch không hợp lệ.', 'danger')
        return redirect(url_for('member.packages'))

    amount_str = str(Decimal(str(package.price)).quantize(Decimal('0.01')))
    if not verify_payment_signature(
        user.id, package.id, amount_str, ref, 'INIT', init_sig
    ):
        flash('Chữ ký yêu cầu thanh toán không hợp lệ.', 'danger')
        return redirect(url_for('member.packages'))

    if Invoice.exists_by_transaction_ref(ref):
        flash('Giao dịch này đã được xử lý trước đó.', 'warning')
        return redirect(url_for('member.my_invoices'))

    latest_sub = Subscription.get_latest_valid_by_member(user.id)
    is_renewal = _has_previous_paid_subscription(user.id)

    signatures = {
        status: sign_payment_payload(user.id, package.id, amount_str, ref, status)
        for status in ('SUCCESS', 'FAILED', 'CANCELLED')
    }
    return render_template(
        'member/payment_gateway.html',
        package=package,
        amount_str=amount_str,
        transaction_ref=ref,
        signatures=signatures,
        latest_sub=latest_sub,
        is_renewal=is_renewal,
    )


@member_bp.route('/packages/payment/callback', methods=['POST'])
@role_required(UserRoleEnum.CUSTOMER, UserRoleEnum.MEMBER)
def payment_callback():
    user = cast(User, current_user)
    status = request.form.get('status', '').strip().upper()
    package_id_raw = request.form.get('package_id', '').strip()
    amount_raw = request.form.get('amount', '').strip()
    ref = request.form.get('transaction_ref', '').strip()
    signature = request.form.get('signature', '').strip()

    try:
        package_id = int(package_id_raw)
        amount = Decimal(amount_raw).quantize(Decimal('0.01'))
    except Exception:
        flash('Dữ liệu phản hồi thanh toán không hợp lệ.', 'danger')
        return redirect(url_for('member.packages'))

    if status not in ('SUCCESS', 'FAILED', 'CANCELLED') or not ref:
        flash('Trạng thái giao dịch không hợp lệ.', 'danger')
        return redirect(url_for('member.packages'))

    if not verify_payment_signature(
        user.id, package_id, str(amount), ref, status, signature
    ):
        flash('Xác thực chữ ký thanh toán thất bại.', 'danger')
        return redirect(url_for('member.packages'))

    if Invoice.exists_by_transaction_ref(ref):
        flash('Giao dịch này đã được ghi nhận trước đó.', 'warning')
        return redirect(url_for('member.my_invoices'))

    if status != 'SUCCESS':
        msg = (
            'Giao dịch thanh toán đã bị hủy.'
            if status == 'CANCELLED'
            else 'Thanh toán thất bại. Vui lòng thử lại.'
        )
        return render_template(
            'member/payment_result.html',
            success=False,
            message=msg,
            transaction_ref=ref,
        )

    package = Package.get_by_id(package_id)
    if package is None or not package.is_active:
        return render_template(
            'member/payment_result.html',
            success=False,
            message='Gói tập không còn hiệu lực.',
            transaction_ref=ref,
        )

    expected_amount = Decimal(str(package.price)).quantize(Decimal('0.01'))
    if amount != expected_amount:
        return render_template(
            'member/payment_result.html',
            success=False,
            message='Số tiền thanh toán không khớp với giá gói tập.',
            transaction_ref=ref,
        )

    try:
        subscription, invoice, _notif_id, _job_ids = complete_paid_subscription(
            user=user,
            package=package,
            amount=expected_amount,
            payment_method='ONLINE',
            transaction_ref=ref,
            gateway_response={
                'gateway': 'MOCK_PAYMENT_GATEWAY',
                'status': status,
                'transaction_ref': ref,
            },
        )
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash('Giao dịch đã được xử lý trước đó.', 'warning')
        return redirect(url_for('member.my_invoices'))

    dispatch_pending_jobs_safe()
    db.session.refresh(subscription)
    db.session.refresh(invoice)

    return render_template(
        'member/payment_result.html',
        success=True,
        message='Thanh toán thành công! Gói tập của bạn đã được kích hoạt.',
        subscription=subscription,
        invoice=invoice,
        package=package,
        transaction_ref=ref,
    )


@member_bp.route('/member/workout-plan')
@role_required(UserRoleEnum.MEMBER, UserRoleEnum.CUSTOMER)
def my_workout_plan():
    user = cast(User, current_user)
    latest_sub = Subscription.get_latest_valid_by_member(user.id)
    active_plan = WorkoutPlan.get_active_by_member(user.id)
    grouped_details: list[tuple[str, str, list[WorkoutDetail]]] = []
    if active_plan is not None:
        details = WorkoutDetail.get_by_plan_id(active_plan.id)
        by_day: dict[str, list[WorkoutDetail]] = defaultdict(list)
        for item in details:
            by_day[item.day_of_week or 'OTHER'].append(item)
        for code, label in DAYS_OF_WEEK:
            if code in by_day:
                grouped_details.append((code, label, by_day[code]))
        if 'OTHER' in by_day:
            grouped_details.append(('OTHER', 'Khác', by_day['OTHER']))

    history_plans = WorkoutPlan.get_history_by_member(user.id)
    return render_template(
        'member/workout_plan.html',
        latest_sub=latest_sub,
        active_plan=active_plan,
        grouped_details=grouped_details,
        history_plans=history_plans,
    )


@member_bp.route('/member/invoices')
@role_required(UserRoleEnum.CUSTOMER, UserRoleEnum.MEMBER)
def my_invoices():
    user = cast(User, current_user)
    invoices = Invoice.get_by_member(user.id)
    return render_template('member/invoices.html', invoices=invoices)
