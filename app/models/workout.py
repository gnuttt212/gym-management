from __future__ import annotations

from datetime import date

from sqlalchemy import Boolean, Date, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel


class WorkoutPlan(BaseModel):
    __tablename__ = 'workout_plans'

    member_id: Mapped[int] = mapped_column(ForeignKey('users.id'), nullable=False)
    trainer_id: Mapped[int] = mapped_column(ForeignKey('trainers.id'), nullable=False)
    created_date: Mapped[date] = mapped_column(Date, nullable=False, default=date.today)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default='ACTIVE')

    member = relationship('User', foreign_keys=[member_id])
    trainer = relationship('Trainer', foreign_keys=[trainer_id])
    details = relationship(
        'WorkoutDetail', back_populates='plan', cascade='all, delete-orphan'
    )

    @classmethod
    def get_active_plan_by_member(cls, member_id: int) -> 'WorkoutPlan':
        raise NotImplementedError('WorkoutPlan.get_active_plan_by_member is not implemented yet')

    @classmethod
    def archive_current_plan(cls, member_id: int) -> bool:
        raise NotImplementedError('WorkoutPlan.archive_current_plan is not implemented yet')

    @classmethod
    def create_workout_plan(cls, member_id: int, trainer_id: int) -> int:
        raise NotImplementedError('WorkoutPlan.create_workout_plan is not implemented yet')


class WorkoutDetail(BaseModel):
    __tablename__ = 'workout_details'

    plan_id: Mapped[int] = mapped_column(ForeignKey('workout_plans.id'), nullable=False)
    exercise_id: Mapped[int] = mapped_column(ForeignKey('exercises.id'), nullable=False)
    sets: Mapped[int | None] = mapped_column()
    reps: Mapped[int | None] = mapped_column()
    day_of_week: Mapped[str | None] = mapped_column(String(20))

    plan = relationship('WorkoutPlan', back_populates='details')
    exercise = relationship('Exercise', back_populates='workout_details')

    @classmethod
    def get_details_by_plan_id(cls, plan_id: int) -> list['WorkoutDetail']:
        raise NotImplementedError('WorkoutDetail.get_details_by_plan_id is not implemented yet')

    @classmethod
    def save_workout_details(
        cls, plan_id: int, items: list['WorkoutDetail']
    ) -> bool:
        raise NotImplementedError('WorkoutDetail.save_workout_details is not implemented yet')

    @classmethod
    def count_usage_by_exercise_id(cls, exercise_id: int) -> int:
        raise NotImplementedError('WorkoutDetail.count_usage_by_exercise_id is not implemented yet')


class Exercise(BaseModel):
    __tablename__ = 'exercises'

    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    muscle_group: Mapped[str | None] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    workout_details = relationship('WorkoutDetail', back_populates='exercise')

    @classmethod
    def get_active_exercises(cls) -> list['Exercise']:
        raise NotImplementedError('Exercise.get_active_exercises is not implemented yet')

    @classmethod
    def get_all_exercises(cls) -> list['Exercise']:
        raise NotImplementedError('Exercise.get_all_exercises is not implemented yet')

    @classmethod
    def create_exercise(
        cls, name: str, muscle_group: str, description: str
    ) -> 'Exercise':
        raise NotImplementedError('Exercise.create_exercise is not implemented yet')

    @classmethod
    def update_exercise(
        cls,
        exercise_id: int,
        name: str,
        muscle_group: str,
        description: str,
    ) -> bool:
        raise NotImplementedError('Exercise.update_exercise is not implemented yet')

    @classmethod
    def deactivate_exercise(cls, exercise_id: int) -> bool:
        raise NotImplementedError('Exercise.deactivate_exercise is not implemented yet')

    @classmethod
    def delete_exercise(cls, exercise_id: int) -> bool:
        raise NotImplementedError('Exercise.delete_exercise is not implemented yet')
