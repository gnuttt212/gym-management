import re
from datetime import date

from dateutil.relativedelta import relativedelta
from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user
from sqlalchemy.exc import IntegrityError

from app.models import Invoice, Package, Subscription, User, UserRoleEnum
from app.services import counter_service
from app.utils.db import db_transaction
from app.utils.decorators import role_required
from app.utils.validation import validate_registration

counter_bp = Blueprint('counter', __name__, url_prefix='/counter')

_CUSTOMER_ROLES = (UserRoleEnum.CUSTOMER, UserRoleEnum.MEMBER)
_DEFAULT_FORM_DATA = {
    'full_name': '',
    'email': '',
    'phone': '',
    'gender': '',
    'birth_year': '',
}
_INVOICE_STATUS_LABELS = {
    'PAID': 'Đã thanh toán',
    'PENDING': 'Chờ thanh toán',
    'FAILED': 'Thất bại',
    'CANCELLED': 'Đã hủy',
}
_INVOICE_STATUS_OPTIONS = [
    ('', 'Tất cả trạng thái'),
    *[
        (status, label)
        for status, label in _INVOICE_STATUS_LABELS.items()
    ],
]
_PAYMENT_METHOD_LABELS = {
    'STRIPE': 'Trực tuyến (Stripe)',
    'CASH': 'Tại quầy - Tiền mặt',
    'BANK_TRANSFER': 'Tại quầy - Chuyển khoản',
}
_SUBSCRIPTION_STATUS_LABELS = {
    Subscription.ACTIVE: 'Đang hoạt động',
    Subscription.PENDING_ASSIGNMENT: 'Chờ phân công HLV',
    Subscription.PENDING_PAYMENT: 'Chờ thanh toán',
    Subscription.EXPIRED: 'Đã hết hạn',
    Subscription.CANCELLED: 'Đã hủy',
}
_GATEWAY_FIELD_LABELS = {
    'event_type': 'Loại sự kiện',
    'payment_intent': 'Payment Intent',
    'payment_status': 'Trạng thái thanh toán cổng',
    'currency': 'Tiền tệ',
}


def _parse_filter_date(raw: str) -> date | None:
    if not raw:
        return None
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', raw):
        raise ValueError(raw)
    return date.fromisoformat(raw)


def _build_gateway_details(raw: object) -> list[tuple[str, str]]:
    if not isinstance(raw, dict):
        return []
    details = []
    for key, label in _GATEWAY_FIELD_LABELS.items():
        value = raw.get(key)
        if value is None or value == '' or isinstance(value, (dict, list)):
            continue
        details.append((label, str(value)))
    return details


def _parse_positive_int(raw: str) -> int | None:
    text = raw.strip()
    if not text or not (text.isascii() and text.isdigit()):
        return None
    try:
        value = int(text)
    except ValueError:
        return None
    return value if value >= 1 else None


def _receptionist_context(q, customer_id, form_data=None) -> dict:
    raw_customer_id = '' if customer_id is None else str(customer_id)
    parsed_id = _parse_positive_int(raw_customer_id)
    selected_customer = None
    if parsed_id is not None:
        candidate = User.get_by_id(parsed_id)
        if candidate is not None and candidate.role in _CUSTOMER_ROLES:
            selected_customer = candidate
    search_results = User.search_customers(q)
    if selected_customer is not None and all(
        user.id != selected_customer.id for user in search_results
    ):
        search_results.insert(0, selected_customer)
    active_packages = Package.get_active_packages()
    valid_subscription = None
    pending_request = None
    pending_code = None
    if selected_customer is not None:
        valid_subscription = Subscription.get_latest_valid_by_member(
            selected_customer.id
        )
        pending_request = Subscription.get_pending_payment_by_user(
            selected_customer.id
        )
        if pending_request is not None:
            pending_code = Subscription.get_pending_code(pending_request.id)
    base_date = (
        valid_subscription.end_date
        if valid_subscription is not None and valid_subscription.end_date
        else date.today()
    )
    projected_end_dates = {
        pkg.id: base_date + relativedelta(months=pkg.duration_months)
        for pkg in active_packages
    }
    context_form = dict(_DEFAULT_FORM_DATA)
    if form_data:
        for key in context_form:
            context_form[key] = form_data.get(key, '')
    return {
        'active_packages': active_packages,
        'search_results': search_results,
        'selected_customer': selected_customer,
        'valid_subscription': valid_subscription,
        'pending_request': pending_request,
        'pending_code': pending_code,
        'projected_end_dates': projected_end_dates,
        'search_query': q or '',
        'form_data': context_form,
        'today': date.today(),
    }


@counter_bp.route('/')
@role_required(UserRoleEnum.RECEPTIONIST, UserRoleEnum.CASHIER)
def index():
    if current_user.role == UserRoleEnum.CASHIER:
        active_tab = (
            'paid' if request.args.get('tab') == 'paid' else 'pending'
        )
        q = request.args.get('q', '').strip()
        if active_tab == 'paid':
            invoices = Invoice.search_invoices(q, 'PAID', None, None)
            subscriptions = []
        else:
            subscriptions = Subscription.get_pending_payment_list(q)
            invoices = []
        return render_template(
            'counter/cashier.html',
            active_tab=active_tab,
            search_query=q,
            subscriptions=subscriptions,
            invoices=invoices,
            pending_code=Subscription.get_pending_code,
        )
    q = request.args.get('q', '').strip()
    customer_id = request.args.get('customer_id', '')
    context = _receptionist_context(q, customer_id)
    return render_template('counter/receptionist.html', **context)


@counter_bp.route('/invoices')
@role_required(UserRoleEnum.CASHIER)
def invoices():
    q = request.args.get('q', '').strip()
    status = request.args.get('status', '').strip()
    date_from_raw = request.args.get('date_from', '').strip()
    date_to_raw = request.args.get('date_to', '').strip()
    filters = {
        'q': q,
        'status': status,
        'date_from': date_from_raw,
        'date_to': date_to_raw,
    }
    errors = []
    if status and status not in _INVOICE_STATUS_LABELS:
        errors.append('Trạng thái hóa đơn không hợp lệ.')

    date_from = None
    date_to = None
    try:
        date_from = _parse_filter_date(date_from_raw)
    except ValueError:
        errors.append(
            'Ngày bắt đầu không hợp lệ (định dạng YYYY-MM-DD).'
        )
    try:
        date_to = _parse_filter_date(date_to_raw)
    except ValueError:
        errors.append(
            'Ngày kết thúc không hợp lệ (định dạng YYYY-MM-DD).'
        )
    if (
        date_from is not None
        and date_to is not None
        and date_from > date_to
    ):
        errors.append('Ngày bắt đầu không được sau ngày kết thúc.')

    if errors:
        invoice_list = []
    else:
        invoice_list = Invoice.search_invoices(
            q or None, status or None, date_from, date_to
        )
    return (
        render_template(
            'counter/invoices.html',
            invoices=invoice_list,
            filters=filters,
            filter_errors=errors,
            status_options=_INVOICE_STATUS_OPTIONS,
            payment_method_labels=_PAYMENT_METHOD_LABELS,
            status_labels=_INVOICE_STATUS_LABELS,
            has_filters=any(
                (q, status, date_from_raw, date_to_raw)
            ),
        ),
        422 if errors else 200,
    )


@counter_bp.route('/invoices/<int:invoice_id>')
@role_required(UserRoleEnum.CASHIER)
def invoice_detail(invoice_id):
    invoice = Invoice.get_by_id(invoice_id)
    if invoice is None:
        abort(404)
    history = Invoice.get_by_member(invoice.user_id)
    return render_template(
        'counter/invoice_detail.html',
        invoice=invoice,
        history=history,
        gateway_details=_build_gateway_details(invoice.gateway_response),
        payment_method_labels=_PAYMENT_METHOD_LABELS,
        status_labels=_INVOICE_STATUS_LABELS,
        subscription_status_labels=_SUBSCRIPTION_STATUS_LABELS,
    )


def _render_receptionist_error(form_data, q='', customer_id=''):
    context = _receptionist_context(q, customer_id, form_data)
    return (
        render_template('counter/receptionist.html', **context),
        422,
    )


@counter_bp.route('/customers', methods=['POST'])
@role_required(UserRoleEnum.RECEPTIONIST)
def create_customer():
    form_data = {
        'full_name': request.form.get('full_name', '').strip(),
        'email': request.form.get('email', '').strip(),
        'phone': request.form.get('phone', '').strip(),
        'gender': request.form.get('gender', '').strip(),
        'birth_year': request.form.get('birth_year', '').strip(),
    }
    password = request.form.get('password', '')
    confirm_password = request.form.get('confirm_password', '')
    q = request.form.get('q', '').strip()
    customer_id = request.form.get('customer_id', '').strip()
    error, birth_year = validate_registration(
        form_data, password, confirm_password
    )
    if error is None and User.get_by_email(form_data['email']):
        error = 'Email này đã được đăng ký. Vui lòng sử dụng email khác.'
    if error is not None:
        flash(error, 'danger')
        return _render_receptionist_error(form_data, q, customer_id)

    try:
        with db_transaction():
            user = User.register_customer(
                full_name=form_data['full_name'],
                email=form_data['email'],
                password=password,
                phone=form_data['phone'],
                gender=form_data['gender'],
                birth_year=birth_year,
                avatar=None,
            )
            new_id = user.id
            new_name = user.full_name
    except IntegrityError:
        flash(
            'Email này đã được đăng ký. Vui lòng sử dụng email khác.',
            'danger',
        )
        return _render_receptionist_error(form_data, q, customer_id)

    flash(f'Đã tạo khách hàng {new_name}.', 'success')
    return redirect(url_for('counter.index', customer_id=new_id))


@counter_bp.route('/requests', methods=['POST'])
@role_required(UserRoleEnum.RECEPTIONIST)
def create_request():
    customer_id = _parse_positive_int(
        request.form.get('customer_id', '')
    )
    package_id = _parse_positive_int(request.form.get('package_id', ''))
    if customer_id is None or package_id is None:
        flash('Dữ liệu yêu cầu thanh toán không hợp lệ.', 'warning')
        return redirect(url_for('counter.index'))

    status = counter_service.create_payment_request(customer_id, package_id)
    if status == 'created':
        customer = User.get_by_id(customer_id)
        package = Package.get_by_id(package_id)
        customer_name = customer.full_name if customer else 'khách hàng'
        package_name = package.name if package else 'gói tập'
        flash(
            f'Đã tạo yêu cầu thanh toán cho {customer_name} - '
            f'{package_name}.',
            'success',
        )
        return redirect(url_for('counter.index', customer_id=customer_id))
    if status == 'already_pending':
        flash('Khách hàng đã có yêu cầu chờ thanh toán.', 'warning')
        return redirect(url_for('counter.index', customer_id=customer_id))
    if status == 'customer_locked':
        flash(
            'Tài khoản khách hàng đang bị khóa, không thể tạo yêu cầu '
            'thanh toán.',
            'danger',
        )
        return redirect(url_for('counter.index', customer_id=customer_id))
    if status == 'package_inactive':
        flash('Gói tập đã ngừng kinh doanh.', 'warning')
    elif status == 'package_not_found':
        flash('Gói tập không tồn tại.', 'danger')
    elif status == 'customer_not_found':
        flash('Không tìm thấy khách hàng.', 'warning')
    elif status == 'invalid_customer_role':
        flash(
            'Chỉ có thể tạo yêu cầu cho khách hàng hoặc hội viên.',
            'warning',
        )
    return redirect(url_for('counter.index'))


def _redirect_to_pending(q):
    params = {'tab': 'pending'}
    if q:
        params['q'] = q
    return redirect(url_for('counter.index', **params))


@counter_bp.route(
    '/requests/<int:subscription_id>/confirm', methods=['POST']
)
@role_required(UserRoleEnum.CASHIER)
def confirm_payment(subscription_id):
    payment_method = request.form.get('payment_method', '').strip()
    q = request.form.get('q', '').strip()
    result = counter_service.confirm_payment(subscription_id, payment_method)
    if result.status == 'success':
        status_label = (
            'Chờ phân công HLV'
            if result.subscription_status == Subscription.PENDING_ASSIGNMENT
            else 'Đang hoạt động'
        )
        flash(
            f'Đã xác nhận thanh toán cho {result.customer_name} - '
            f'{result.package_name}. Trạng thái gói: {status_label}.',
            'success',
        )
    elif result.status == 'already_processed':
        flash(
            'Yêu cầu đã được xử lý hoặc không còn chờ thanh toán.',
            'warning',
        )
    elif result.status == 'invalid_payment_method':
        flash('Phương thức thanh toán không hợp lệ.', 'danger')
    elif result.status == 'customer_locked':
        flash(
            'Tài khoản khách hàng đang bị khóa, không thể xác nhận '
            'thanh toán.',
            'danger',
        )
    elif result.status == 'invalid_customer_role':
        flash(
            'Khách hàng không hợp lệ để xác nhận thanh toán.',
            'danger',
        )
    elif result.status == 'package_not_found':
        flash('Không tìm thấy gói tập của yêu cầu.', 'danger')
    elif result.status == 'not_found':
        abort(404)
    return _redirect_to_pending(q)


@counter_bp.route(
    '/requests/<int:subscription_id>/cancel', methods=['POST']
)
@role_required(UserRoleEnum.CASHIER)
def cancel_request(subscription_id):
    q = request.form.get('q', '').strip()
    status = counter_service.cancel_payment(subscription_id)
    if status == 'cancelled':
        flash('Đã hủy yêu cầu thanh toán.', 'success')
    elif status == 'not_pending':
        flash(
            'Yêu cầu đã được xử lý hoặc không còn chờ thanh toán.',
            'warning',
        )
    elif status == 'not_found':
        abort(404)
    return _redirect_to_pending(q)
