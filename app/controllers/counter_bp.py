from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError

from app.decorators import role_required
from app.extensions import db
from app.models.package import Invoice, Package, Subscription
from app.models.user import User, UserRoleEnum
from app.services.async_tasks import dispatch_pending_jobs_safe
from app.services.payment_service import (
    complete_paid_subscription,
    generate_transaction_ref,
)

counter_bp = Blueprint('counter', __name__, url_prefix='/counter')

EMAIL_PATTERN = re.compile(r'[^@\s]+@[^@\s]+\.[^@\s]+')
PHONE_PATTERN = re.compile(r'[0-9+\-\s().]{8,20}')
ALLOWED_GENDERS = ('Nam', 'Nữ', 'Khác')


@counter_bp.route('/customers/register', methods=['GET', 'POST'])
@role_required(UserRoleEnum.RECEPTIONIST)
def register_customer():
    """UC-01 (Lễ tân): Tạo tài khoản khách hàng tại quầy."""
    if request.method == 'POST':
        form_data = {
            'full_name': request.form.get('full_name', '').strip(),
            'email': request.form.get('email', '').strip(),
            'phone': request.form.get('phone', '').strip(),
            'gender': request.form.get('gender', '').strip(),
            'birth_year': request.form.get('birth_year', '').strip(),
        }
        password = request.form.get('password', '') or 'Gym@123456'

        if not all(form_data.values()):
            flash('Vui lòng điền đầy đủ tất cả thông tin bắt buộc.', 'danger')
            return (
                render_template(
                    'counter/register_customer.html', form_data=form_data
                ),
                400,
            )

        if (
            len(form_data['email']) > 120
            or not EMAIL_PATTERN.fullmatch(form_data['email'])
        ):
            flash('Email không hợp lệ.', 'danger')
            return (
                render_template(
                    'counter/register_customer.html', form_data=form_data
                ),
                400,
            )

        if not PHONE_PATTERN.fullmatch(form_data['phone']):
            flash('Số điện thoại không hợp lệ.', 'danger')
            return (
                render_template(
                    'counter/register_customer.html', form_data=form_data
                ),
                400,
            )

        if form_data['gender'] not in ALLOWED_GENDERS:
            flash('Giới tính không hợp lệ.', 'danger')
            return (
                render_template(
                    'counter/register_customer.html', form_data=form_data
                ),
                400,
            )

        if len(password) < 6:
            flash('Mật khẩu phải có ít nhất 6 ký tự.', 'danger')
            return (
                render_template(
                    'counter/register_customer.html', form_data=form_data
                ),
                400,
            )

        try:
            birth_year_int = int(form_data['birth_year'])
            current_year = date.today().year
            if not (1930 <= birth_year_int <= current_year - 10):
                raise ValueError
        except ValueError:
            flash('Năm sinh không hợp lệ.', 'danger')
            return (
                render_template(
                    'counter/register_customer.html', form_data=form_data
                ),
                400,
            )

        if User.get_by_email(form_data['email']):
            flash('Email này đã được đăng ký.', 'danger')
            return (
                render_template(
                    'counter/register_customer.html', form_data=form_data
                ),
                400,
            )

        try:
            customer = User.register_customer(
                full_name=form_data['full_name'],
                email=form_data['email'],
                password=password,
                phone=form_data['phone'],
                gender=form_data['gender'],
                birth_year=birth_year_int,
            )
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash('Email này đã được đăng ký.', 'danger')
            return (
                render_template(
                    'counter/register_customer.html', form_data=form_data
                ),
                400,
            )

        flash(
            f'Đã tạo tài khoản cho {customer.full_name} ({customer.email}).',
            'success',
        )
        return redirect(url_for('counter.subscriptions', q=customer.email))

    return render_template('counter/register_customer.html', form_data={})


@counter_bp.route('/subscriptions')
@role_required(UserRoleEnum.RECEPTIONIST)
def subscriptions():
    """UC-05 (Lễ tân): Tra cứu khách hàng & tiếp nhận đăng ký gói tập tại quầy."""
    keyword = request.args.get('q', '').strip()
    stmt = select(User).where(
        User.role.in_([UserRoleEnum.CUSTOMER, UserRoleEnum.MEMBER]),
        User.status == 'ACTIVE',
    )
    if keyword:
        pattern = f'%{keyword}%'
        stmt = stmt.where(
            or_(
                User.full_name.ilike(pattern),
                User.email.ilike(pattern),
                User.phone.ilike(pattern),
            )
        )
    customers = list(db.session.scalars(stmt.order_by(User.full_name)).all())
    packages = Package.get_active_packages()

    pending_subs = list(
        db.session.scalars(
            select(Subscription)
            .where(Subscription.status == 'PENDING_PAYMENT')
            .order_by(Subscription.id.desc())
        ).all()
    )

    latest_sub_map = {
        c.id: Subscription.get_latest_valid_by_member(c.id) for c in customers
    }
    return render_template(
        'counter/subscriptions.html',
        keyword=keyword,
        customers=customers,
        latest_sub_map=latest_sub_map,
        packages=packages,
        pending_subs=pending_subs,
    )


@counter_bp.route('/subscriptions/create', methods=['POST'])
@role_required(UserRoleEnum.RECEPTIONIST)
def create_subscription_request():
    """UC-05: Tạo yêu cầu đăng ký gói tập PENDING_PAYMENT chuyển sang Thu ngân."""
    user_id_raw = request.form.get('user_id', '').strip()
    package_id_raw = request.form.get('package_id', '').strip()
    try:
        user_id = int(user_id_raw)
        package_id = int(package_id_raw)
    except (TypeError, ValueError):
        flash('Thông tin khách hàng hoặc gói tập không hợp lệ.', 'danger')
        return redirect(url_for('counter.subscriptions'))

    customer = User.get_by_id(user_id)
    if (
        customer is None
        or customer.role not in (UserRoleEnum.CUSTOMER, UserRoleEnum.MEMBER)
        or customer.status == 'LOCKED'
    ):
        flash('Không tìm thấy tài khoản khách hàng hợp lệ.', 'danger')
        return redirect(url_for('counter.subscriptions'))

    package = Package.get_by_id(package_id)
    if package is None or not package.is_active:
        flash('Gói tập không tồn tại hoặc đã ngừng áp dụng.', 'danger')
        return redirect(url_for('counter.subscriptions'))

    sub = Subscription.create_subscription(
        user_id=customer.id,
        package_id=package.id,
        start_date=None,
        end_date=None,
        status='PENDING_PAYMENT',
        trainer_id=None,
    )
    db.session.commit()
    flash(
        f'Đã tạo yêu cầu #{sub.id} ({package.name}) cho {customer.full_name}. Chuyển sang Thu ngân xác nhận.',
        'success',
    )
    return redirect(url_for('counter.subscriptions'))


@counter_bp.route('/subscriptions/<int:sub_id>/cancel', methods=['POST'])
@role_required(UserRoleEnum.RECEPTIONIST, UserRoleEnum.CASHIER)
def cancel_subscription_request(sub_id: int):
    sub = Subscription.get_by_id(sub_id, for_update=True)
    if sub is None or sub.status != 'PENDING_PAYMENT':
        flash('Chỉ có thể hủy yêu cầu đang chờ thanh toán.', 'warning')
        return redirect(request.referrer or url_for('main.index'))

    sub.status = 'CANCELLED'
    db.session.commit()
    flash(f'Đã hủy yêu cầu đăng ký #{sub.id}.', 'info')
    return redirect(request.referrer or url_for('main.index'))


@counter_bp.route('/payments')
@role_required(UserRoleEnum.CASHIER)
def pending_payments():
    """UC-06 (Thu ngân): Danh sách yêu cầu tại quầy chờ thu tiền."""
    pending_subs = list(
        db.session.scalars(
            select(Subscription)
            .where(Subscription.status == 'PENDING_PAYMENT')
            .order_by(Subscription.id.asc())
        ).all()
    )
    return render_template(
        'counter/pending_payments.html', pending_subs=pending_subs
    )


@counter_bp.route('/payments/<int:sub_id>/confirm', methods=['POST'])
@role_required(UserRoleEnum.CASHIER)
def confirm_payment(sub_id: int):
    """UC-06 (Thu ngân): Xác nhận thanh toán tiền mặt/chuyển khoản tại quầy."""
    payment_method = request.form.get('payment_method', '').strip().upper()
    if payment_method not in ('CASH', 'BANK_TRANSFER'):
        flash('Vui lòng chọn phương thức thanh toán hợp lệ.', 'danger')
        return redirect(url_for('counter.pending_payments'))

    sub = Subscription.get_by_id(sub_id, for_update=True)
    if sub is None:
        flash('Không tìm thấy yêu cầu đăng ký.', 'danger')
        return redirect(url_for('counter.pending_payments'))

    if sub.status != 'PENDING_PAYMENT':
        flash('Yêu cầu này đã được xử lý trước đó.', 'warning')
        return redirect(url_for('counter.pending_payments'))

    package = Package.get_by_id(sub.package_id)
    user = User.get_by_id(sub.user_id)
    if package is None or user is None:
        flash('Dữ liệu gói tập hoặc khách hàng không hợp lệ.', 'danger')
        return redirect(url_for('counter.pending_payments'))

    expected_amount = Decimal(str(package.price)).quantize(Decimal('0.01'))
    ref = generate_transaction_ref('CTR')

    try:
        updated_sub, invoice, _notif_id, _job_ids = complete_paid_subscription(
            user=user,
            package=package,
            amount=expected_amount,
            payment_method=payment_method,
            transaction_ref=ref,
            gateway_response={'channel': 'COUNTER', 'method': payment_method},
            existing_subscription=sub,
        )
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash('Giao dịch bị trùng hoặc đã được xác nhận trước đó.', 'warning')
        return redirect(url_for('counter.pending_payments'))

    dispatch_pending_jobs_safe()
    db.session.refresh(updated_sub)
    flash(
        f'Đã xác nhận thanh toán hóa đơn {invoice.transaction_ref} cho {user.full_name} '
        f'(Hạn đến {updated_sub.end_date.strftime("%d/%m/%Y")}).',
        'success',
    )
    return redirect(url_for('counter.pending_payments'))


@counter_bp.route('/invoices')
@role_required(UserRoleEnum.CASHIER)
def invoices():
    """UC-07 (Thu ngân): Tra cứu hóa đơn và lịch sử thanh toán (không xem thống kê tổng hợp)."""
    keyword = request.args.get('q', '').strip()
    status = request.args.get('status', '').strip()
    date_from_str = request.args.get('date_from', '').strip()
    date_to_str = request.args.get('date_to', '').strip()

    date_from: date | None = None
    date_to: date | None = None
    try:
        if date_from_str:
            date_from = date.fromisoformat(date_from_str)
        if date_to_str:
            date_to = date.fromisoformat(date_to_str)
    except ValueError:
        flash('Định dạng ngày lọc không hợp lệ (YYYY-MM-DD).', 'warning')

    results = Invoice.search_invoices(
        keyword=keyword or None,
        status=status or None,
        date_from=date_from,
        date_to=date_to,
    )
    return render_template(
        'counter/invoices.html',
        invoices=results,
        keyword=keyword,
        status=status,
        date_from=date_from_str,
        date_to=date_to_str,
    )
