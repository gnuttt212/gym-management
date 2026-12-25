from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from sqlalchemy.exc import IntegrityError

from app.models.package import Package
from app.models.setting import MAX_WORKOUT_DAYS_KEY, Setting
from app.models.user import UserRoleEnum
from app.models.workout import Exercise
from app.utils import to_decimal
from app.utils.db import db_transaction
from app.utils.decorators import role_required

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

_MAX_PACKAGE_NAME_LENGTH = 100
_MAX_PACKAGE_DURATION_MONTHS = 120
_MAX_PACKAGE_PRICE = 999_999_999_999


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


@admin_bp.route('/')
@role_required(UserRoleEnum.ADMIN)
def index():
    packages = Package.get_all_packages()
    exercises = Exercise.get_all()
    active_package_count = sum(1 for p in packages if p.is_active)
    active_exercise_count = sum(1 for ex in exercises if ex.is_active)
    max_workout_days = Setting.get_max_workout_days()
    return render_template(
        'admin/index.html',
        max_workout_days=max_workout_days,
        packages=packages,
        exercises=exercises,
        active_package_count=active_package_count,
        active_exercise_count=active_exercise_count,
    )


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
        flash(
            f'Đã cập nhật giới hạn ngày tập: {value} ngày/tuần.',
            'success',
        )
        return redirect(url_for('admin.settings'))

    return render_template(
        'admin/settings.html',
        form_data={'max_workout_days': str(Setting.get_max_workout_days())},
    )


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

    if was_active:
        flash('Đã ngừng áp dụng gói tập.', 'success')
    else:
        flash('Đã bật áp dụng gói tập.', 'success')
    return redirect(url_for('admin.packages'))
