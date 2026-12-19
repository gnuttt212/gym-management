from __future__ import annotations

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
from sqlalchemy import select

from app.decorators import role_required
from app.extensions import db
from app.models.package import ACTIVE_SUBSCRIPTION_STATUSES, Subscription
from app.models.setting import Setting
from app.models.user import User, UserRoleEnum
from app.models.workout import Exercise, WorkoutDetail, WorkoutPlan
from app.utils import DAY_CODE_SET, DAY_LABEL_MAP, DAYS_OF_WEEK

trainer_bp = Blueprint('trainer', __name__)


def _validate_plan_items(
    raw_items: list[dict], max_days: int
) -> tuple[list[dict], list[str]]:
    """Validate items theo BR-07 & BR-08 trên server."""
    errors: list[str] = []
    cleaned: list[dict] = []

    active_exercise_ids = {ex.id for ex in Exercise.get_active()}
    seen_pairs: set[tuple[str, int]] = set()
    unique_days: set[str] = set()

    if not raw_items:
        errors.append('Vui lòng thêm ít nhất 1 bài tập vào kế hoạch.')
        return [], errors

    for idx, row in enumerate(raw_items, start=1):
        day = str(row.get('day_of_week', '')).strip().upper()
        ex_raw = str(row.get('exercise_id', '')).strip()
        sets_raw = str(row.get('sets', '')).strip()
        reps_raw = str(row.get('reps', '')).strip()

        if day not in DAY_CODE_SET:
            errors.append(f'Dòng {idx}: Ngày tập không hợp lệ.')
            continue

        try:
            ex_id = int(ex_raw)
        except (TypeError, ValueError):
            errors.append(f'Dòng {idx}: Vui lòng chọn bài tập hợp lệ.')
            continue

        if ex_id not in active_exercise_ids:
            errors.append(
                f'Dòng {idx}: Bài tập không tồn tại hoặc đã ngừng áp dụng.'
            )
            continue

        try:
            sets_val = int(sets_raw)
            reps_val = int(reps_raw)
            if sets_val <= 0 or reps_val <= 0:
                raise ValueError
        except (TypeError, ValueError):
            errors.append(
                f'Dòng {idx}: Số hiệp và số lần/hiệp phải là số nguyên dương (> 0).'
            )
            continue

        pair = (day, ex_id)
        if pair in seen_pairs:
            errors.append(
                f'Dòng {idx}: Trùng bài tập trong cùng ngày {DAY_LABEL_MAP.get(day, day)}.'
            )
            continue
        seen_pairs.add(pair)
        unique_days.add(day)

        cleaned.append(
            {
                'day_of_week': day,
                'exercise_id': ex_id,
                'sets': sets_val,
                'reps': reps_val,
            }
        )

    if len(unique_days) > max_days:
        errors.append(
            f'Kế hoạch tập có {len(unique_days)} ngày/tuần, vượt quá giới hạn tối đa '
            f'{max_days} ngày/tuần do Quản trị viên quy định (BR-07).'
        )

    return cleaned, errors


@trainer_bp.route('/trainer/members')
@role_required(UserRoleEnum.TRAINER)
def members():
    user = cast(User, current_user)
    stmt = (
        select(Subscription)
        .where(
            Subscription.trainer_id == user.id,
            Subscription.status.in_(ACTIVE_SUBSCRIPTION_STATUSES),
            Subscription.end_date.is_not(None),
            Subscription.end_date >= date.today(),
        )
        .order_by(Subscription.end_date.asc(), Subscription.id.desc())
    )
    subs = list(db.session.scalars(stmt).all())
    # Deduplicate by member keeping latest end_date
    member_sub_map: dict[int, Subscription] = {}
    for sub in subs:
        existing = member_sub_map.get(sub.user_id)
        if existing is None or (
            sub.end_date and existing.end_date and sub.end_date > existing.end_date
        ):
            member_sub_map[sub.user_id] = sub

    assigned_members = []
    for member_id, sub in member_sub_map.items():
        active_plan = WorkoutPlan.get_active_by_member(member_id)
        assigned_members.append(
            {'member': sub.user, 'subscription': sub, 'active_plan': active_plan}
        )

    assigned_members.sort(key=lambda item: item['member'].full_name)
    return render_template(
        'trainer/members.html', assigned_members=assigned_members
    )


@trainer_bp.route('/workout-plans/create')
@trainer_bp.route('/trainer/members/<int:member_id>/plan')
@role_required(UserRoleEnum.TRAINER)
def edit_plan(member_id: int | None = None):
    """UC-10 (Nhịp 1): Tải biểu mẫu lập / cập nhật kế hoạch tập luyện."""
    trainer = cast(User, current_user)
    if member_id is None:
        raw_id = request.args.get('member_id', '').strip()
        try:
            member_id = int(raw_id)
        except (TypeError, ValueError):
            flash('Vui lòng chọn hội viên hợp lệ.', 'danger')
            return redirect(url_for('trainer.members'))

    if not Subscription.is_member_assigned_to_trainer(member_id, trainer.id):
        flash(
            'Bạn không có quyền lập lịch cho hội viên này hoặc gói tập đã hết hạn (BR-06).',
            'danger',
        )
        return redirect(url_for('trainer.members')), 403

    member = User.get_by_id(member_id)
    if member is None:
        abort(404)

    active_exercises = Exercise.get_active()
    max_days = Setting.get_max_workout_days()
    active_plan = WorkoutPlan.get_active_by_member(member_id)
    history_plans = WorkoutPlan.get_history_by_member(member_id)

    initial_items = []
    if active_plan is not None:
        for d in WorkoutDetail.get_by_plan_id(active_plan.id):
            initial_items.append(
                {
                    'day_of_week': d.day_of_week,
                    'exercise_id': str(d.exercise_id),
                    'sets': str(d.sets),
                    'reps': str(d.reps),
                }
            )

    return render_template(
        'trainer/plan_form.html',
        member=member,
        exercises=active_exercises,
        days_of_week=DAYS_OF_WEEK,
        max_days=max_days,
        active_plan=active_plan,
        history_plans=history_plans,
        items=initial_items,
        errors=[],
    )


@trainer_bp.route('/workout-plans/save', methods=['POST'])
@role_required(UserRoleEnum.TRAINER)
def save_plan():
    """UC-10 (Nhịp 2): Validate và lưu kế hoạch tập luyện trong 1 transaction."""
    trainer = cast(User, current_user)
    member_id_raw = request.form.get('member_id', '').strip()
    try:
        member_id = int(member_id_raw)
    except (TypeError, ValueError):
        flash('Hội viên không hợp lệ.', 'danger')
        return redirect(url_for('trainer.members'))

    if not Subscription.is_member_assigned_to_trainer(member_id, trainer.id):
        flash(
            'Bạn không có quyền lập lịch cho hội viên này hoặc gói tập đã hết hạn (BR-06).',
            'danger',
        )
        return redirect(url_for('trainer.members')), 403

    member = User.get_by_id(member_id)
    if member is None:
        abort(404)

    days = request.form.getlist('day_of_week[]')
    ex_ids = request.form.getlist('exercise_id[]')
    sets_list = request.form.getlist('sets[]')
    reps_list = request.form.getlist('reps[]')

    row_count = max(len(days), len(ex_ids), len(sets_list), len(reps_list), 0)
    raw_items: list[dict] = []
    for i in range(row_count):
        day = days[i] if i < len(days) else ''
        ex_id = ex_ids[i] if i < len(ex_ids) else ''
        sets_val = sets_list[i] if i < len(sets_list) else ''
        reps_val = reps_list[i] if i < len(reps_list) else ''
        if not (day or ex_id or sets_val or reps_val):
            continue
        raw_items.append(
            {
                'day_of_week': day,
                'exercise_id': ex_id,
                'sets': sets_val,
                'reps': reps_val,
            }
        )

    max_days = Setting.get_max_workout_days()
    cleaned_items, errors = _validate_plan_items(raw_items, max_days)

    if errors:
        active_exercises = Exercise.get_active()
        active_plan = WorkoutPlan.get_active_by_member(member_id)
        history_plans = WorkoutPlan.get_history_by_member(member_id)
        return (
            render_template(
                'trainer/plan_form.html',
                member=member,
                exercises=active_exercises,
                days_of_week=DAYS_OF_WEEK,
                max_days=max_days,
                active_plan=active_plan,
                history_plans=history_plans,
                items=raw_items,
                errors=errors,
            ),
            400,
        )

    try:
        WorkoutPlan.archive_current_plan(member_id)
        plan = WorkoutPlan.create_plan(member_id, trainer.id)
        WorkoutDetail.bulk_create(plan.id, cleaned_items)
        db.session.commit()
    except Exception:
        db.session.rollback()
        flash('Không thể lưu kế hoạch tập luyện. Vui lòng thử lại.', 'danger')
        return redirect(url_for('trainer.edit_plan', member_id=member_id))

    flash(
        f'Đã lưu kế hoạch tập luyện mới cho hội viên {member.full_name}. '
        'Bản cũ (nếu có) đã được chuyển vào lịch sử.',
        'success',
    )
    return redirect(url_for('trainer.edit_plan', member_id=member_id))
