from __future__ import annotations

from datetime import date

from ..extensions import db


class WorkoutPlan(db.Model):
    __tablename__ = 'workout_plans'

    plan_id = db.Column(db.Integer, primary_key=True)
    member_id = db.Column(
        db.Integer, db.ForeignKey('users.user_id'), nullable=False
    )
    trainer_id = db.Column(
        db.Integer, db.ForeignKey('trainers.user_id'), nullable=False
    )
    created_date = db.Column(db.Date, nullable=False, default=date.today)
    status = db.Column(db.String(20), nullable=False, default='ACTIVE')

    member = db.relationship(
        'User',
        back_populates='workout_plans',
        foreign_keys=[member_id],
    )
    trainer = db.relationship(
        'Trainer',
        back_populates='workout_plans',
        foreign_keys=[trainer_id],
    )
    details = db.relationship(
        'WorkoutDetail',
        back_populates='plan',
        cascade='all, delete-orphan',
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


class WorkoutDetail(db.Model):
    __tablename__ = 'workout_details'

    detail_id = db.Column(db.Integer, primary_key=True)
    plan_id = db.Column(
        db.Integer, db.ForeignKey('workout_plans.plan_id'), nullable=False
    )
    exercise_id = db.Column(
        db.Integer, db.ForeignKey('exercises.exercise_id'), nullable=False
    )
    sets = db.Column(db.Integer)
    reps = db.Column(db.Integer)
    day_of_week = db.Column(db.String(20))

    plan = db.relationship('WorkoutPlan', back_populates='details')
    exercise = db.relationship('Exercise', back_populates='workout_details')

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


class Exercise(db.Model):
    __tablename__ = 'exercises'

    exercise_id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    muscle_group = db.Column(db.String(100))
    description = db.Column(db.Text)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    workout_details = db.relationship(
        'WorkoutDetail', back_populates='exercise', lazy='dynamic'
    )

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
