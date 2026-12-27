from flask import Blueprint, render_template
from flask_login import current_user

from app.models.package import Subscription
from app.models.setting import Setting
from app.models.user import UserRoleEnum
from app.models.workout import WorkoutDetail, WorkoutPlan
from app.services.workout_service import DAYS_OF_WEEK
from app.utils.decorators import role_required

workout_bp = Blueprint('workout', __name__, url_prefix='/workout-plans')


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
