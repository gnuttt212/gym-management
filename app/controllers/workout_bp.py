import re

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
from sqlalchemy.exc import SQLAlchemyError

from app.models import (
    Exercise,
    Setting,
    Subscription,
    User,
    UserRoleEnum,
    WorkoutDetail,
    WorkoutPlan,
)
from app.services import workout_service
from app.services.workout_service import DAYS_OF_WEEK
from app.utils.decorators import role_required

workout_bp = Blueprint('workout', __name__, url_prefix='/workout-plans')

_ITEM_FIELD_PATTERN = re.compile(
    r'^items-(\d+)-(exercise_id|sets|reps)$'
)


@workout_bp.route('/')
@role_required(UserRoleEnum.MEMBER, UserRoleEnum.TRAINER)
def index():
    if current_user.role == UserRoleEnum.TRAINER:
        return _render_trainer_members()
    plan = WorkoutPlan.get_active_by_member(current_user.id)
    details_by_day = {}
    if plan is not None:
        for detail in WorkoutDetail.get_by_plan_id(plan.id):
            details_by_day.setdefault(detail.day_of_week, []).append(detail)
    days = [
        {
            'code': code,
            'label': label,
            'details': details_by_day.get(code, []),
        }
        for code, label in DAYS_OF_WEEK
    ]
    return render_template('member/workout_plan.html', plan=plan, days=days)


def _parse_positive_int(raw: str) -> int | None:
    text = raw.strip()
    if not text or not (text.isascii() and text.isdigit()):
        return None
    try:
        value = int(text)
    except ValueError:
        return None
    return value if value >= 1 else None


def _parse_plan_items(form) -> list[dict]:
    indices = sorted(
        {
            int(match.group(1))
            for key in form.keys()
            if (match := _ITEM_FIELD_PATTERN.match(key)) is not None
        }
    )
    items = []
    for index in indices:
        items.append(
            {
                'exercise_id': form.get(f'items-{index}-exercise_id', ''),
                'sets': form.get(f'items-{index}-sets', ''),
                'reps': form.get(f'items-{index}-reps', ''),
                'days': form.getlist(f'items-{index}-days'),
            }
        )
    return items


def _prefilled_items(active_plan) -> list[dict]:
    if active_plan is None:
        return []
    grouped = {}
    order = []
    for detail in WorkoutDetail.get_by_plan_id(active_plan.id):
        key = (detail.exercise_id, detail.sets, detail.reps)
        if key not in grouped:
            grouped[key] = {
                'exercise_id': str(detail.exercise_id),
                'sets': str(detail.sets),
                'reps': str(detail.reps),
                'days': [],
            }
            order.append(key)
        if detail.day_of_week not in grouped[key]['days']:
            grouped[key]['days'].append(detail.day_of_week)
    day_order = {
        code: position for position, (code, _label) in enumerate(DAYS_OF_WEEK)
    }
    items = []
    for key in order:
        item = grouped[key]
        item['days'].sort(
            key=lambda day: day_order.get(day, len(DAYS_OF_WEEK))
        )
        items.append(item)
    return items


def _build_plan_form_context(
    member,
    items: list[dict] | None = None,
    row_errors: dict[int, list[str]] | None = None,
    plan_errors: list[str] | None = None,
) -> dict:
    active_plan = WorkoutPlan.get_active_by_member(member.id)
    active_exercises = Exercise.get_active()
    max_days = Setting.get_max_workout_days()

    if items is None:
        items = _prefilled_items(active_plan)
    else:
        items = list(items)
    if not items:
        items = [{'exercise_id': '', 'sets': '', 'reps': '', 'days': []}]

    active_ids = {exercise.id for exercise in active_exercises}
    referenced_ids = set()
    for item in items:
        exercise_id = _parse_positive_int(str(item.get('exercise_id', '')))
        if exercise_id is not None:
            referenced_ids.add(exercise_id)
    extra_exercises = []
    for exercise_id in sorted(referenced_ids - active_ids):
        exercise = Exercise.get_by_id(exercise_id)
        if exercise is not None and not exercise.is_active:
            extra_exercises.append(exercise)

    return {
        'member': member,
        'active_plan': active_plan,
        'max_days': max_days,
        'days_of_week': DAYS_OF_WEEK,
        'exercises': active_exercises + extra_exercises,
        'active_exercises': active_exercises,
        'items': items,
        'row_errors': row_errors or {},
        'plan_errors': plan_errors or [],
    }


def _render_trainer_members():
    subscriptions = Subscription.get_active_by_trainer(current_user.id)
    seen_user_ids = set()
    members = []
    for subscription in subscriptions:
        if subscription.user_id in seen_user_ids:
            continue
        seen_user_ids.add(subscription.user_id)
        members.append(
            {
                'member': subscription.user,
                'subscription': subscription,
                'end_date': subscription.end_date,
                'active_plan': WorkoutPlan.get_active_by_member(
                    subscription.user_id
                ),
            }
        )
    members.sort(
        key=lambda row: (row['member'].full_name.casefold(), row['member'].id)
    )
    return render_template(
        'trainer/members.html',
        members=members,
        max_days=Setting.get_max_workout_days(),
    )


@workout_bp.route('/create')
@role_required(UserRoleEnum.TRAINER)
def create_plan():
    member_id = _parse_positive_int(request.args.get('member_id', ''))
    if member_id is None:
        flash('Vui lòng chọn hội viên hợp lệ.', 'warning')
        return redirect(url_for('workout.index'))
    member = User.get_by_id(member_id)
    if member is None:
        abort(404)
    if not Subscription.is_member_assigned_to_trainer(
        member_id, current_user.id
    ):
        flash(
            'Bạn không có quyền lập kế hoạch tập luyện cho hội viên này '
            'hoặc gói tập đã hết hạn.',
            'danger',
        )
        return redirect(url_for('workout.index'))
    return render_template(
        'trainer/plan_form.html', **_build_plan_form_context(member)
    )


@workout_bp.route('/save', methods=['POST'])
@role_required(UserRoleEnum.TRAINER)
def save_plan():
    member_id = _parse_positive_int(request.form.get('member_id', ''))
    if member_id is None:
        flash('Hội viên không hợp lệ.', 'warning')
        return redirect(url_for('workout.index'))
    member = User.get_by_id(member_id)
    if member is None:
        abort(404)
    raw_items = _parse_plan_items(request.form)
    try:
        result = workout_service.save_workout_plan(
            member_id, current_user.id, raw_items
        )
    except SQLAlchemyError:
        context = _build_plan_form_context(
            member,
            items=raw_items,
            plan_errors=['Không thể lưu kế hoạch tập luyện. Vui lòng thử lại.'],
        )
        return render_template('trainer/plan_form.html', **context), 500

    if result.status == 'saved':
        flash(
            'Lưu kế hoạch tập luyện thành công. Giáo án cũ (nếu có) đã '
            'được chuyển vào lịch sử.',
            'success',
        )
        return redirect(url_for('workout.index'))
    if result.status == 'forbidden':
        flash(
            'Bạn không có quyền lập kế hoạch tập luyện cho hội viên này '
            'hoặc gói tập đã hết hạn.',
            'danger',
        )
        return redirect(url_for('workout.index'))
    context = _build_plan_form_context(
        member,
        items=raw_items,
        row_errors=result.row_errors,
        plan_errors=result.plan_errors,
    )
    return render_template('trainer/plan_form.html', **context), 422
