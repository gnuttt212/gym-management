from flask import (
    Blueprint,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from sqlalchemy.exc import IntegrityError

from app.models.user import UserRoleEnum
from app.models.workout import Exercise, WorkoutDetail
from app.utils.cache import ACTIVE_EXERCISES_CACHE_KEY, delete_cached_key
from app.utils.db import db_transaction
from app.utils.decorators import role_required

exercise_bp = Blueprint('exercise', __name__)

_MAX_EXERCISE_TEXT_LENGTH = 100


def _parse_positive_int(raw: str) -> int | None:
    text = raw.strip()
    if not text or not (text.isascii() and text.isdigit()):
        return None
    try:
        value = int(text)
    except ValueError:
        return None
    return value if value >= 1 else None


def _default_form_data() -> dict:
    return {
        'exercise_id': '',
        'name': '',
        'muscle_group': '',
        'description': '',
        'is_active': True,
    }


@exercise_bp.route('/admin/exercises')
@role_required(UserRoleEnum.ADMIN)
def manage_exercises():
    return render_template(
        'admin/exercises.html', form_data=_default_form_data()
    )


@exercise_bp.route('/api/admin/exercises')
@role_required(UserRoleEnum.ADMIN)
def api_exercises():
    items = [
        {
            'id': ex.id,
            'name': ex.name,
            'muscle_group': ex.muscle_group,
            'description': ex.description,
            'is_active': bool(ex.is_active),
            'is_used': bool(WorkoutDetail.is_used_in_plans(ex.id)),
        }
        for ex in Exercise.get_all()
    ]
    return jsonify({'exercises': items})


@exercise_bp.route('/admin/exercises/save', methods=['POST'])
@role_required(UserRoleEnum.ADMIN)
def save_exercise():
    raw_exercise_id = request.form.get('exercise_id', '')
    editing = None
    if 'exercise_id' in request.form and raw_exercise_id != '':
        exercise_id = _parse_positive_int(raw_exercise_id)
        if exercise_id is None:
            abort(404)
        editing = Exercise.get_by_id(exercise_id)
        if editing is None:
            abort(404)
        is_active = bool(request.form.get('is_active'))
    else:
        is_active = True

    form_data = {
        'exercise_id': str(editing.id) if editing is not None else '',
        'name': request.form.get('name', ''),
        'muscle_group': request.form.get('muscle_group', ''),
        'description': request.form.get('description', ''),
        'is_active': is_active,
    }

    name = form_data['name'].strip()
    muscle_group = form_data['muscle_group'].strip() or None
    description = form_data['description'].strip() or None

    if not name:
        flash('Vui lòng nhập tên bài tập.', 'danger')
        return (
            render_template('admin/exercises.html', form_data=form_data),
            422,
        )
    if len(name) > _MAX_EXERCISE_TEXT_LENGTH:
        flash('Tên bài tập không vượt quá 100 ký tự.', 'danger')
        return (
            render_template('admin/exercises.html', form_data=form_data),
            422,
        )
    if (
        muscle_group is not None
        and len(muscle_group) > _MAX_EXERCISE_TEXT_LENGTH
    ):
        flash('Nhóm cơ không vượt quá 100 ký tự.', 'danger')
        return (
            render_template('admin/exercises.html', form_data=form_data),
            422,
        )
    if Exercise.exists_by_name(
        name, exclude_id=editing.id if editing is not None else None
    ):
        flash('Tên bài tập đã tồn tại.', 'danger')
        return (
            render_template('admin/exercises.html', form_data=form_data),
            422,
        )

    try:
        with db_transaction():
            if editing is None:
                Exercise.create(name, muscle_group, description)
            else:
                Exercise.update(
                    editing.id, name, muscle_group, description, is_active
                )
    except IntegrityError:
        flash('Tên bài tập đã tồn tại.', 'danger')
        return (
            render_template('admin/exercises.html', form_data=form_data),
            422,
        )

    delete_cached_key(ACTIVE_EXERCISES_CACHE_KEY)
    if editing is None:
        flash('Đã thêm bài tập.', 'success')
    else:
        flash('Đã cập nhật bài tập.', 'success')
    return redirect(url_for('exercise.manage_exercises'))


@exercise_bp.route('/admin/exercises/<exercise_id>/delete', methods=['POST'])
@role_required(UserRoleEnum.ADMIN)
def delete_exercise(exercise_id: str):
    parsed_id = _parse_positive_int(exercise_id)
    if parsed_id is None:
        abort(404)

    try:
        with db_transaction():
            exercise = Exercise.get_by_id(parsed_id)
            if exercise is None:
                abort(404)

            if WorkoutDetail.is_used_in_plans(parsed_id):
                Exercise.deactivate(parsed_id)
                was_deleted = False
            elif Exercise.delete(parsed_id):
                was_deleted = True
            else:
                Exercise.deactivate(parsed_id)
                was_deleted = False
    except IntegrityError:
        flash(
            'Không thể xóa bài tập vì vừa có kế hoạch tập sử dụng. '
            'Vui lòng thử lại.',
            'danger',
        )
        return redirect(url_for('exercise.manage_exercises'))

    delete_cached_key(ACTIVE_EXERCISES_CACHE_KEY)
    if was_deleted:
        flash('Đã xóa bài tập khỏi danh mục.', 'success')
    else:
        flash(
            'Bài tập đã từng được sử dụng nên chuyển sang trạng thái '
            'Ngừng áp dụng.',
            'success',
        )
    return redirect(url_for('exercise.manage_exercises'))
