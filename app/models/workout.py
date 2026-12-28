from __future__ import annotations

from datetime import date

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    select,
    update,
)
from sqlalchemy.orm import relationship

from app.extensions import db
from app.models.base import BaseModel
from app.utils.cache import (
    ACTIVE_EXERCISES_CACHE_KEY,
    delete_cached_key,
    get_cached_json,
    set_cached_json,
)


class WorkoutPlan(BaseModel):
    __tablename__ = 'workout_plans'

    member_id = Column(ForeignKey('users.id'), nullable=False)
    trainer_id = Column(ForeignKey('trainers.user_id'), nullable=False)
    created_date = Column(Date, nullable=False, default=date.today)
    status = Column(String(20), nullable=False, default='ACTIVE')

    member = relationship('User', foreign_keys=[member_id])
    trainer = relationship('Trainer', foreign_keys=[trainer_id])
    details = relationship(
        'WorkoutDetail', back_populates='plan', cascade='all, delete-orphan'
    )

    @classmethod
    def get_active_by_member(cls, member_id: int) -> WorkoutPlan | None:
        stmt = (
            select(cls)
            .where(cls.member_id == member_id, cls.status == 'ACTIVE')
            .order_by(cls.created_date.desc(), cls.id.desc())
            .limit(1)
        )
        return db.session.scalars(stmt).first()

    @classmethod
    def get_history_by_member(cls, member_id: int) -> list[WorkoutPlan]:
        stmt = (
            select(cls)
            .where(cls.member_id == member_id, cls.status == 'ARCHIVED')
            .order_by(cls.created_date.desc(), cls.id.desc())
        )
        return list(db.session.scalars(stmt).all())

    @classmethod
    def archive_current_plan(cls, member_id: int) -> int:
        stmt = (
            update(cls)
            .where(cls.member_id == member_id, cls.status == 'ACTIVE')
            .values(status='ARCHIVED')
            .execution_options(synchronize_session='fetch')
        )
        result = db.session.execute(stmt)
        return int(result.rowcount or 0)

    @classmethod
    def create_plan(cls, member_id: int, trainer_id: int) -> WorkoutPlan:
        plan = cls(
            member_id=member_id,
            trainer_id=trainer_id,
            created_date=date.today(),
            status='ACTIVE',
        )
        db.session.add(plan)
        db.session.flush()
        return plan


class WorkoutDetail(BaseModel):
    __tablename__ = 'workout_details'
    __table_args__ = (
        UniqueConstraint(
            'plan_id',
            'exercise_id',
            'day_of_week',
            name='uq_workout_detail_plan_ex_day',
        ),
        CheckConstraint(
            'sets > 0 AND reps > 0',
            name='ck_workout_details_sets_reps_positive',
        ),
        CheckConstraint(
            "day_of_week IN ('MON','TUE','WED','THU','FRI','SAT','SUN')",
            name='ck_workout_details_day_of_week',
        ),
    )

    plan_id = Column(ForeignKey('workout_plans.id'), nullable=False)
    exercise_id = Column(ForeignKey('exercises.id'), nullable=False)
    sets = Column(Integer, nullable=False)
    reps = Column(Integer, nullable=False)
    day_of_week = Column(String(20), nullable=False)

    plan = relationship('WorkoutPlan', back_populates='details')
    exercise = relationship('Exercise', back_populates='workout_details')

    @classmethod
    def get_by_plan_id(cls, plan_id: int) -> list[WorkoutDetail]:
        stmt = select(cls).where(cls.plan_id == plan_id).order_by(cls.id)
        return list(db.session.scalars(stmt).all())

    @classmethod
    def bulk_create(
        cls, plan_id: int, items: list[dict]
    ) -> list[WorkoutDetail]:
        details = [
            cls(
                plan_id=plan_id,
                exercise_id=item['exercise_id'],
                sets=item['sets'],
                reps=item['reps'],
                day_of_week=item['day_of_week'],
            )
            for item in items
        ]
        if details:
            db.session.add_all(details)
            db.session.flush()
        return details

    @classmethod
    def is_used_in_plans(cls, exercise_id: int) -> bool:
        stmt = (
            select(1)
            .select_from(cls)
            .where(cls.exercise_id == exercise_id)
            .limit(1)
        )
        return db.session.execute(stmt).first() is not None


class Exercise(BaseModel):
    __tablename__ = 'exercises'

    name = Column(String(100), unique=True, nullable=False)
    muscle_group = Column(String(100))
    description = Column(Text)
    is_active = Column(Boolean, nullable=False, default=True)

    workout_details = relationship('WorkoutDetail', back_populates='exercise')

    @staticmethod
    def _to_cache_dict(exercise: Exercise) -> dict:
        return {
            'id': exercise.id,
            'name': exercise.name,
            'muscle_group': exercise.muscle_group,
            'description': exercise.description,
            'is_active': bool(exercise.is_active),
        }

    @classmethod
    def _from_cache_dict(cls, data: dict) -> Exercise:
        return cls(
            id=int(data['id']),
            name=data['name'],
            muscle_group=data.get('muscle_group'),
            description=data.get('description'),
            is_active=bool(data.get('is_active', True)),
        )

    @classmethod
    def get_active(cls) -> list[Exercise]:
        cached = get_cached_json(ACTIVE_EXERCISES_CACHE_KEY)
        if isinstance(cached, list):
            try:
                return [cls._from_cache_dict(item) for item in cached]
            except (KeyError, TypeError, ValueError):
                delete_cached_key(ACTIVE_EXERCISES_CACHE_KEY)
        stmt = (
            select(cls)
            .where(cls.is_active.is_(True))
            .order_by(cls.name, cls.id)
        )
        exercises = list(db.session.scalars(stmt).all())
        set_cached_json(
            ACTIVE_EXERCISES_CACHE_KEY,
            [cls._to_cache_dict(exercise) for exercise in exercises],
        )
        return exercises

    @classmethod
    def get_all(cls) -> list[Exercise]:
        stmt = select(cls).order_by(cls.name, cls.id)
        return list(db.session.scalars(stmt).all())

    @classmethod
    def get_by_id(cls, exercise_id: int) -> Exercise | None:
        return db.session.get(cls, exercise_id)

    @classmethod
    def exists_by_name(
        cls, name: str, exclude_id: int | None = None
    ) -> bool:
        normalized_name = name.strip()
        if not normalized_name:
            return False
        stmt = select(cls.id).where(
            func.lower(cls.name) == normalized_name.lower()
        )
        if exclude_id is not None:
            stmt = stmt.where(cls.id != exclude_id)
        stmt = stmt.limit(1)
        return db.session.execute(stmt).first() is not None

    @classmethod
    def create(
        cls, name: str, muscle_group: str | None, description: str | None
    ) -> Exercise:
        exercise = cls(
            name=name.strip(),
            muscle_group=muscle_group,
            description=description,
            is_active=True,
        )
        db.session.add(exercise)
        db.session.flush()
        return exercise

    @classmethod
    def update(
        cls,
        exercise_id: int,
        name: str,
        muscle_group: str | None,
        description: str | None,
        is_active: bool,
    ) -> Exercise | None:
        exercise = cls.get_by_id(exercise_id)
        if exercise is None:
            return None
        exercise.name = name.strip()
        exercise.muscle_group = muscle_group
        exercise.description = description
        exercise.is_active = is_active
        db.session.flush()
        return exercise

    @classmethod
    def deactivate(cls, exercise_id: int) -> Exercise | None:
        exercise = cls.get_by_id(exercise_id)
        if exercise is None:
            return None
        exercise.is_active = False
        db.session.flush()
        return exercise

    @classmethod
    def delete(cls, exercise_id: int) -> bool:
        exercise = cls.get_by_id(exercise_id)
        if exercise is None:
            return False
        if WorkoutDetail.is_used_in_plans(exercise_id):
            return False
        db.session.delete(exercise)
        db.session.flush()
        return True
