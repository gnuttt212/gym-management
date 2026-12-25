from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from app.models.setting import MAX_WORKOUT_DAYS_KEY, Setting
from app.models.user import UserRoleEnum
from app.utils.db import db_transaction
from app.utils.decorators import role_required

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


def _parse_max_workout_days(raw: str) -> int | None:
    text = raw.strip()
    if not text or not (text.isascii() and text.isdigit()):
        return None
    try:
        value = int(text)
    except ValueError:
        return None
    if 1 <= value <= 7:
        return value
    return None


@admin_bp.route('/')
@role_required(UserRoleEnum.ADMIN)
def index():
    return (
        render_template(
            'errors/placeholder.html', title='Quản trị hệ thống'
        ),
        501,
    )


@admin_bp.route('/settings', methods=['GET', 'POST'])
@role_required(UserRoleEnum.ADMIN)
def settings():
    if request.method == 'POST':
        raw = request.form.get('max_workout_days', '')
        value = _parse_max_workout_days(raw)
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
