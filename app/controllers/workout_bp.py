from flask import Blueprint, render_template
from flask_login import current_user

from app.models.user import UserRoleEnum
from app.models.workout import WorkoutDetail, WorkoutPlan
from app.utils.decorators import role_required

workout_bp = Blueprint('workout', __name__, url_prefix='/workout-plans')

_DAY_LABELS = (
    ('MON', 'Thứ 2'),
    ('TUE', 'Thứ 3'),
    ('WED', 'Thứ 4'),
    ('THU', 'Thứ 5'),
    ('FRI', 'Thứ 6'),
    ('SAT', 'Thứ 7'),
    ('SUN', 'Chủ nhật'),
)


@workout_bp.route('/')
@role_required(UserRoleEnum.MEMBER)
def index():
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
        for code, label in _DAY_LABELS
    ]
    return render_template('member/workout_plan.html', plan=plan, days=days)
