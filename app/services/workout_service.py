from __future__ import annotations

from dataclasses import dataclass, field

from app.models import (
    Exercise,
    Setting,
    Subscription,
    User,
    WorkoutDetail,
    WorkoutPlan,
)
from app.utils.db import db_transaction

DAYS_OF_WEEK = (
    ('MON', 'Thứ 2'),
    ('TUE', 'Thứ 3'),
    ('WED', 'Thứ 4'),
    ('THU', 'Thứ 5'),
    ('FRI', 'Thứ 6'),
    ('SAT', 'Thứ 7'),
    ('SUN', 'Chủ nhật'),
)
DAY_LABELS = dict(DAYS_OF_WEEK)


@dataclass
class WorkoutPlanSaveResult:
    status: str
    plan_id: int | None = None
    row_errors: dict[int, list[str]] = field(default_factory=dict)
    plan_errors: list[str] = field(default_factory=list)


def _parse_positive_int(raw: object) -> int | None:
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if not text or not (text.isascii() and text.isdigit()):
        return None
    try:
        value = int(text)
    except ValueError:
        return None
    return value if value >= 1 else None


def validate_plan_items(
    raw_items: list[dict],
    active_exercises: list[Exercise],
    max_days: int,
) -> tuple[list[dict], dict[int, list[str]], list[str]]:
    """Kiểm tra dữ liệu hạng mục giáo án theo BR-07 và BR-08."""
    active_by_id = {exercise.id: exercise for exercise in active_exercises}
    cleaned: list[dict] = []
    row_errors: dict[int, list[str]] = {}
    plan_errors: list[str] = []
    seen_pairs: set[tuple[int, str]] = set()
    unique_days: set[str] = set()

    if not raw_items:
        plan_errors.append('Vui lòng thêm ít nhất 1 bài tập vào kế hoạch.')
        return cleaned, row_errors, plan_errors

    for index, row in enumerate(raw_items):
        errors: list[str] = []

        exercise_id = _parse_positive_int(row.get('exercise_id', ''))
        exercise = (
            active_by_id.get(exercise_id) if exercise_id is not None else None
        )
        if exercise is None:
            errors.append('Bài tập không tồn tại hoặc đã ngừng áp dụng.')

        sets = _parse_positive_int(row.get('sets', ''))
        if sets is None:
            errors.append('Số hiệp phải là số nguyên dương.')

        reps = _parse_positive_int(row.get('reps', ''))
        if reps is None:
            errors.append('Số lần/hiệp phải là số nguyên dương.')

        days: list[str] = []
        invalid_day = False
        for raw_day in row.get('days') or []:
            day = str(raw_day).strip().upper()
            if not day:
                continue
            if day not in DAY_LABELS:
                errors.append('Ngày tập không hợp lệ.')
                invalid_day = True
                continue
            if day not in days:
                days.append(day)
        if not days and not invalid_day:
            errors.append('Vui lòng chọn ít nhất một ngày tập trong tuần.')

        if errors:
            row_errors[index] = errors
            continue

        duplicate_days = [
            day for day in days if (exercise.id, day) in seen_pairs
        ]
        if duplicate_days:
            for day in duplicate_days:
                errors.append(
                    f'Bài tập {exercise.name} đã có trong ngày '
                    f'{DAY_LABELS[day]}.'
                )
            row_errors[index] = errors
            continue

        for day in days:
            seen_pairs.add((exercise.id, day))
            unique_days.add(day)
            cleaned.append(
                {
                    'exercise_id': exercise.id,
                    'sets': sets,
                    'reps': reps,
                    'day_of_week': day,
                }
            )

    if len(unique_days) > max_days:
        plan_errors.append(
            f'Kế hoạch tập luyện có {len(unique_days)} ngày tập trong tuần, '
            f'vượt quá giới hạn tối đa {max_days} ngày/tuần.'
        )

    return cleaned, row_errors, plan_errors


def save_workout_plan(
    member_id: int, trainer_id: int, raw_items: list[dict]
) -> WorkoutPlanSaveResult:
    """Lưu giáo án mới thay thế giáo án đang áp dụng trong một giao dịch."""
    with db_transaction():
        member = User.get_by_id(member_id, for_update=True)
        if member is None:
            return WorkoutPlanSaveResult(status='forbidden')
        if not Subscription.is_member_assigned_to_trainer(
            member_id, trainer_id
        ):
            return WorkoutPlanSaveResult(status='forbidden')

        max_days = Setting.get_max_workout_days()
        active_exercises = Exercise.get_active()
        cleaned, row_errors, plan_errors = validate_plan_items(
            raw_items, active_exercises, max_days
        )
        if row_errors or plan_errors:
            return WorkoutPlanSaveResult(
                status='invalid',
                row_errors=row_errors,
                plan_errors=plan_errors,
            )

        WorkoutPlan.archive_current_plan(member_id)
        plan = WorkoutPlan.create_plan(member_id, trainer_id)
        WorkoutDetail.bulk_create(plan.id, cleaned)
        return WorkoutPlanSaveResult(status='saved', plan_id=plan.id)
