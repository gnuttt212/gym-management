from __future__ import annotations

import re
from datetime import date
from typing import cast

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

from app.models.package import Package, Subscription
from app.models.setting import MAX_WORKOUT_DAYS_KEY, Setting
from app.models.user import STAFF_ROLES, Trainer, User, UserRoleEnum
from app.models.workout import Exercise
from app.services.staff_service import (
    create_staff_account,
    toggle_staff_status,
    update_staff_account,
)
from app.services.trainer_service import manual_assign_trainer
from app.utils import ROLE_LABELS, to_decimal
from app.utils.cache import (
    ACTIVE_PACKAGES_CACHE_KEY,
    SETTING_MAX_WORKOUT_DAYS_CACHE_KEY,
    delete_cached_key,
)
from app.utils.db import db_transaction
from app.utils.decorators import role_required

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

_MAX_PACKAGE_NAME_LENGTH = 100
_MAX_PACKAGE_DURATION_MONTHS = 120
_MAX_PACKAGE_PRICE = 999_999_999_999
_MAX_STAFF_NAME_LENGTH = 100
_MAX_EMAIL_LENGTH = 120
_MAX_SPECIALTY_LENGTH = 100
_MAX_TRAINER_MEMBERS = 500
_EMAIL_PATTERN = re.compile(r'[^@\s]+@[^@\s]+\.[^@\s]+')
_PHONE_PATTERN = re.compile(r'[0-9+\-\s().]{8,20}')
_ALLOWED_GENDERS = ('Nam', 'Nữ', 'Khác')


def _parse_int_in_range(
    raw: str, minimum: int, maximum: int | None = None
) -> int | None:
    text = raw.strip()
    if not text or not (text.isascii() and text.isdigit()):
        return None
    try:
        value = int(text)
    except ValueError:
        return None
    if value < minimum:
        return None
    if maximum is not None and value > maximum:
        return None
    return value


def _empty_package_form() -> dict[str, str]:
    return {
        'name': '',
        'duration_months': '',
        'price': '',
        'description': '',
    }


def _package_form_from_model(package: Package) -> dict[str, str]:
    return {
        'name': package.name,
        'duration_months': str(package.duration_months),
        'price': str(int(package.price)),
        'description': package.description or '',
    }


def _render_packages_page(
    form_data: dict[str, str],
    editing_package: Package | None = None,
    status_code: int = 200,
):
    return (
        render_template(
            'admin/packages.html',
            packages=Package.get_all_packages(),
            form_data=form_data,
            editing_package=editing_package,
        ),
        status_code,
    )


def _empty_staff_form() -> dict[str, str]:
    return {
        'full_name': '',
        'email': '',
        'phone': '',
        'gender': 'Nam',
        'birth_year': '',
        'role': UserRoleEnum.RECEPTIONIST.name,
        'status': 'ACTIVE',
        'specialty': '',
        'max_members': '15',
    }


def _staff_form_from_model(
    staff_user: User, trainer_profile: Trainer | None
) -> dict[str, str]:
    return {
        'full_name': staff_user.full_name,
        'email': staff_user.email,
        'phone': staff_user.phone,
        'gender': staff_user.gender,
        'birth_year': str(staff_user.birth_year),
        'role': staff_user.role.name,
        'status': staff_user.status,
        'specialty': (
            trainer_profile.specialty or ''
            if trainer_profile is not None
            else ''
        ),
        'max_members': (
            str(trainer_profile.max_members)
            if trainer_profile is not None
            else '15'
        ),
    }


def _render_staff_page(
    form_data: dict[str, str],
    editing_staff: User | None = None,
    status_code: int = 200,
):
    staff_list = User.get_staff_list()
    trainer_map = Trainer.get_all_profiles_map()
    active_counts = {
        trainer.user_id: count
        for trainer, count in Trainer.get_all_with_active_counts()
    }
    return (
        render_template(
            'admin/staff.html',
            staff_list=staff_list,
            staff_roles=STAFF_ROLES,
            role_labels=ROLE_LABELS,
            trainer_map=trainer_map,
            active_counts=active_counts,
            form_data=form_data,
            editing_staff=editing_staff,
            allowed_genders=_ALLOWED_GENDERS,
        ),
        status_code,
    )


def _validate_staff_form(
    form_data: dict[str, str], *, is_create: bool, password: str
) -> tuple[str | None, dict]:
    full_name = form_data['full_name'].strip()
    email = form_data['email'].strip()
    phone = form_data['phone'].strip()
    gender = form_data['gender'].strip()
    birth_year_raw = form_data['birth_year'].strip()
    role_name = form_data['role'].strip().upper()
    status = form_data.get('status', 'ACTIVE').strip().upper()
    specialty = form_data.get('specialty', '').strip() or None
    max_members_raw = form_data.get('max_members', '15').strip()

    if not full_name:
        return 'Vui lòng nhập họ và tên nhân viên.', {}
    if len(full_name) > _MAX_STAFF_NAME_LENGTH:
        return 'Họ và tên nhân viên không vượt quá 100 ký tự.', {}

    if (
        not email
        or len(email) > _MAX_EMAIL_LENGTH
        or not _EMAIL_PATTERN.fullmatch(email)
    ):
        return 'Email không hợp lệ.', {}

    if not phone or not _PHONE_PATTERN.fullmatch(phone):
        return 'Số điện thoại không hợp lệ (8-20 ký tự số).', {}

    if gender not in _ALLOWED_GENDERS:
        return 'Giới tính không hợp lệ.', {}

    max_birth_year = date.today().year - 16
    birth_year = _parse_int_in_range(birth_year_raw, 1930, max_birth_year)
    if birth_year is None:
        return (
            f'Năm sinh nhân viên phải từ 1930 đến {max_birth_year}.',
            {},
        )

    try:
        role = UserRoleEnum[role_name]
        if role not in STAFF_ROLES:
            raise KeyError
    except KeyError:
        return 'Vai trò nhân viên không hợp lệ.', {}

    if not is_create and status not in ('ACTIVE', 'LOCKED'):
        return 'Trạng thái tài khoản không hợp lệ.', {}

    if is_create:
        if len(password) < 6:
            return 'Mật khẩu phải có ít nhất 6 ký tự.', {}
    elif password and len(password) < 6:
        return 'Mật khẩu mới phải có ít nhất 6 ký tự.', {}

    max_members = 15
    if role == UserRoleEnum.TRAINER:
        if specialty is not None and len(specialty) > _MAX_SPECIALTY_LENGTH:
            return 'Chuyên môn HLV không vượt quá 100 ký tự.', {}
        parsed_max = _parse_int_in_range(
            max_members_raw or '15', 1, _MAX_TRAINER_MEMBERS
        )
        if parsed_max is None:
            return (
                f'Số hội viên tối đa của HLV phải từ 1 đến {_MAX_TRAINER_MEMBERS}.',
                {},
            )
        max_members = parsed_max

    return None, {
        'full_name': full_name,
        'email': email,
        'phone': phone,
        'gender': gender,
        'birth_year': birth_year,
        'role': role,
        'status': status,
        'specialty': specialty,
        'max_members': max_members,
        'password': password or None,
    }


def _render_assignments_page(status_code: int = 200):
    pending_subs = Subscription.get_valid_pending_assignment_list()
    active_subs = Subscription.get_active_assigned_list()
    active_trainers = Trainer.get_all_with_active_counts()
    return (
        render_template(
            'admin/assignments.html',
            pending_subs=pending_subs,
            active_subs=active_subs,
            active_trainers=active_trainers,
        ),
        status_code,
    )


@admin_bp.route('/')
@role_required(UserRoleEnum.ADMIN)
def index():
    packages = Package.get_all_packages()
    exercises = Exercise.get_all()
    staff_list = User.get_staff_list()
    pending_assignments = Subscription.get_valid_pending_assignment_list()
    active_package_count = sum(1 for p in packages if p.is_active)
    active_exercise_count = sum(1 for ex in exercises if ex.is_active)
    active_staff_count = sum(1 for s in staff_list if s.status == 'ACTIVE')
    max_workout_days = Setting.get_max_workout_days()
    return render_template(
        'admin/index.html',
        max_workout_days=max_workout_days,
        packages=packages,
        exercises=exercises,
        staff_count=len(staff_list),
        active_staff_count=active_staff_count,
        pending_assignment_count=len(pending_assignments),
        active_package_count=active_package_count,
        active_exercise_count=active_exercise_count,
    )


# ── UC-17: Quản lý tài khoản nhân viên (Spec 6) ─────────────────
@admin_bp.route('/staff')
@role_required(UserRoleEnum.ADMIN)
def staff():
    editing_staff = None
    form_data = _empty_staff_form()
    if 'edit' in request.args:
        staff_id = _parse_int_in_range(request.args.get('edit', ''), 1)
        if staff_id is None:
            abort(404)
        editing_staff = User.get_by_id(staff_id)
        if editing_staff is None or editing_staff.role not in STAFF_ROLES:
            abort(404)
        trainer_profile = Trainer.get_by_id(editing_staff.id)
        form_data = _staff_form_from_model(editing_staff, trainer_profile)

    return _render_staff_page(form_data=form_data, editing_staff=editing_staff)


@admin_bp.route('/staff/create', methods=['POST'])
@role_required(UserRoleEnum.ADMIN)
def create_staff():
    form_data = {
        'full_name': request.form.get('full_name', ''),
        'email': request.form.get('email', ''),
        'phone': request.form.get('phone', ''),
        'gender': request.form.get('gender', 'Nam'),
        'birth_year': request.form.get('birth_year', ''),
        'role': request.form.get('role', UserRoleEnum.RECEPTIONIST.name),
        'status': 'ACTIVE',
        'specialty': request.form.get('specialty', ''),
        'max_members': request.form.get('max_members', '15'),
    }
    password = request.form.get('password', '')

    error, parsed = _validate_staff_form(
        form_data, is_create=True, password=password
    )
    if error is not None:
        flash(error, 'danger')
        return _render_staff_page(form_data, editing_staff=None, status_code=422)

    result = create_staff_account(
        full_name=parsed['full_name'],
        email=parsed['email'],
        password=parsed['password'],
        phone=parsed['phone'],
        gender=parsed['gender'],
        birth_year=parsed['birth_year'],
        role=parsed['role'],
        specialty=parsed['specialty'],
        max_members=parsed['max_members'],
    )
    if not result.ok:
        flash(result.message, result.category)
        return _render_staff_page(form_data, editing_staff=None, status_code=422)

    flash(result.message, result.category)
    return redirect(url_for('admin.staff'))


@admin_bp.route('/staff/<staff_id>/update', methods=['POST'])
@role_required(UserRoleEnum.ADMIN)
def update_staff(staff_id: str):
    parsed_id = _parse_int_in_range(staff_id, 1)
    if parsed_id is None:
        abort(404)
    target = User.get_by_id(parsed_id)
    if target is None or target.role not in STAFF_ROLES:
        abort(404)

    form_data = {
        'full_name': request.form.get('full_name', target.full_name),
        'email': request.form.get('email', target.email),
        'phone': request.form.get('phone', target.phone),
        'gender': request.form.get('gender', target.gender),
        'birth_year': request.form.get('birth_year', str(target.birth_year)),
        'role': request.form.get('role', target.role.name),
        'status': request.form.get('status', target.status),
        'specialty': request.form.get('specialty', ''),
        'max_members': request.form.get('max_members', '15'),
    }
    password = request.form.get('password', '')

    error, parsed = _validate_staff_form(
        form_data, is_create=False, password=password
    )
    if error is not None:
        flash(error, 'danger')
        return _render_staff_page(
            form_data, editing_staff=target, status_code=422
        )

    actor = cast(User, current_user)
    result = update_staff_account(
        actor_id=actor.id,
        target_user_id=target.id,
        full_name=parsed['full_name'],
        email=parsed['email'],
        phone=parsed['phone'],
        gender=parsed['gender'],
        birth_year=parsed['birth_year'],
        role=parsed['role'],
        status=parsed['status'],
        password=parsed['password'],
        specialty=parsed['specialty'],
        max_members=parsed['max_members'],
    )
    if not result.ok:
        flash(result.message, result.category)
        return _render_staff_page(
            form_data, editing_staff=target, status_code=422
        )

    flash(result.message, result.category)
    return redirect(url_for('admin.staff'))


@admin_bp.route('/staff/<staff_id>/toggle-status', methods=['POST'])
@role_required(UserRoleEnum.ADMIN)
def toggle_staff_status_route(staff_id: str):
    parsed_id = _parse_int_in_range(staff_id, 1)
    if parsed_id is None:
        abort(404)
    target = User.get_by_id(parsed_id)
    if target is None or target.role not in STAFF_ROLES:
        abort(404)

    actor = cast(User, current_user)
    result = toggle_staff_status(actor_id=actor.id, target_user_id=target.id)
    if not result.ok:
        flash(result.message, result.category)
        return _render_staff_page(
            _empty_staff_form(), editing_staff=None, status_code=422
        )

    flash(result.message, result.category)
    return redirect(url_for('admin.staff'))


# ── UC-09: Phân công HLV thủ công (Spec 7) ──────────────────────
@admin_bp.route('/assignments')
@role_required(UserRoleEnum.ADMIN)
def assignments():
    return _render_assignments_page()


@admin_bp.route('/assignments/<sub_id>', methods=['POST'])
@role_required(UserRoleEnum.ADMIN)
def assign_trainer(sub_id: str):
    parsed_sub_id = _parse_int_in_range(sub_id, 1)
    if parsed_sub_id is None:
        abort(404)
    if Subscription.get_by_id(parsed_sub_id) is None:
        abort(404)

    trainer_id = _parse_int_in_range(request.form.get('trainer_id', ''), 1)
    if trainer_id is None:
        flash('Vui lòng chọn huấn luyện viên hợp lệ.', 'danger')
        return _render_assignments_page(status_code=422)

    result = manual_assign_trainer(parsed_sub_id, trainer_id)
    flash(result.message, result.category)
    if not result.ok:
        return _render_assignments_page(status_code=422)
    return redirect(url_for('admin.assignments'))


# ── UC-14: Giới hạn ngày tập ────────────────────────────────────
@admin_bp.route('/settings', methods=['GET', 'POST'])
@role_required(UserRoleEnum.ADMIN)
def settings():
    if request.method == 'POST':
        raw = request.form.get('max_workout_days', '')
        value = _parse_int_in_range(raw, 1, 7)
        if value is None:
            flash(
                'Giới hạn ngày tập phải là số nguyên từ 1 đến 7.',
                'danger',
            )
            return (
                render_template(
                    'admin/settings.html',
                    form_data={'max_workout_days': raw},
                ),
                422,
            )

        with db_transaction():
            Setting.set_value(
                MAX_WORKOUT_DAYS_KEY,
                value,
                'Số ngày tập tối đa mỗi tuần',
            )
        delete_cached_key(SETTING_MAX_WORKOUT_DAYS_CACHE_KEY)
        flash(
            f'Đã cập nhật giới hạn ngày tập: {value} ngày/tuần.',
            'success',
        )
        return redirect(url_for('admin.settings'))

    return render_template(
        'admin/settings.html',
        form_data={'max_workout_days': str(Setting.get_max_workout_days())},
    )


# ── UC-12: Quản lí gói tập ──────────────────────────────────────
@admin_bp.route('/packages')
@role_required(UserRoleEnum.ADMIN)
def packages():
    editing_package = None
    form_data = _empty_package_form()
    if 'edit' in request.args:
        package_id = _parse_int_in_range(request.args.get('edit', ''), 1)
        if package_id is None:
            abort(404)
        editing_package = Package.get_by_id(package_id)
        if editing_package is None:
            abort(404)
        form_data = _package_form_from_model(editing_package)

    return _render_packages_page(
        form_data=form_data, editing_package=editing_package
    )


@admin_bp.route('/packages/save', methods=['POST'])
@role_required(UserRoleEnum.ADMIN)
def save_package():
    form_data = {
        'name': request.form.get('name', ''),
        'duration_months': request.form.get('duration_months', ''),
        'price': request.form.get('price', ''),
        'description': request.form.get('description', ''),
    }

    editing_package = None
    if 'package_id' in request.form:
        package_id = _parse_int_in_range(request.form.get('package_id', ''), 1)
        if package_id is None:
            abort(404)
        editing_package = Package.get_by_id(package_id)
        if editing_package is None:
            abort(404)

    name = form_data['name'].strip()
    if not name:
        flash('Vui lòng nhập tên gói tập.', 'danger')
        return _render_packages_page(form_data, editing_package, 422)
    if len(name) > _MAX_PACKAGE_NAME_LENGTH:
        flash('Tên gói tập không vượt quá 100 ký tự.', 'danger')
        return _render_packages_page(form_data, editing_package, 422)

    duration_months = _parse_int_in_range(
        form_data['duration_months'], 1, _MAX_PACKAGE_DURATION_MONTHS
    )
    if duration_months is None:
        flash('Kỳ hạn phải là số nguyên từ 1 đến 120 tháng.', 'danger')
        return _render_packages_page(form_data, editing_package, 422)

    price = _parse_int_in_range(form_data['price'], 1, _MAX_PACKAGE_PRICE)
    if price is None:
        flash('Giá gói tập phải là số nguyên dương.', 'danger')
        return _render_packages_page(form_data, editing_package, 422)

    description = form_data['description'].strip() or None

    try:
        with db_transaction():
            if editing_package is None:
                Package.create_package(
                    name, duration_months, to_decimal(price), description
                )
            else:
                Package.update_package(
                    editing_package.id,
                    name,
                    duration_months,
                    to_decimal(price),
                    description,
                    editing_package.is_active,
                )
    except IntegrityError:
        flash(
            'Dữ liệu gói tập không hợp lệ, vui lòng kiểm tra lại.',
            'danger',
        )
        return _render_packages_page(form_data, editing_package, 422)

    delete_cached_key(ACTIVE_PACKAGES_CACHE_KEY)
    if editing_package is None:
        flash('Đã thêm gói tập.', 'success')
    else:
        flash('Đã cập nhật gói tập.', 'success')
    return redirect(url_for('admin.packages'))


@admin_bp.route('/packages/<package_id>/toggle', methods=['POST'])
@role_required(UserRoleEnum.ADMIN)
def toggle_package(package_id: str):
    parsed_id = _parse_int_in_range(package_id, 1)
    if parsed_id is None:
        abort(404)
    package = Package.get_by_id(parsed_id)
    if package is None:
        abort(404)

    was_active = package.is_active
    with db_transaction():
        Package.update_package(
            package.id,
            package.name,
            package.duration_months,
            package.price,
            package.description,
            not was_active,
        )
    delete_cached_key(ACTIVE_PACKAGES_CACHE_KEY)

    if was_active:
        flash('Đã ngừng áp dụng gói tập.', 'success')
    else:
        flash('Đã bật áp dụng gói tập.', 'success')
    return redirect(url_for('admin.packages'))
