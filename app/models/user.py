from __future__ import annotations

from typing import TYPE_CHECKING

from flask_login import UserMixin

from ..extensions import db

if TYPE_CHECKING:
    from .package import Subscription


class User(UserMixin, db.Model):
    __tablename__ = 'users'

    user_id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    phone = db.Column(db.String(20))
    gender = db.Column(db.String(10))
    birth_year = db.Column(db.Integer)
    role = db.Column(db.String(20), nullable=False, default='CUSTOMER')
    status = db.Column(db.String(20), nullable=False, default='ACTIVE')
    user_type = db.Column(db.String(20), nullable=False, default='USER')

    notifications = db.relationship(
        'Notification', back_populates='user', lazy='dynamic'
    )
    subscriptions = db.relationship(
        'Subscription',
        back_populates='user',
        lazy='dynamic',
        foreign_keys='Subscription.user_id',
    )
    invoices = db.relationship(
        'Invoice',
        back_populates='user',
        lazy='dynamic',
        foreign_keys='Invoice.user_id',
    )
    workout_plans = db.relationship(
        'WorkoutPlan',
        back_populates='member',
        lazy='dynamic',
        foreign_keys='WorkoutPlan.member_id',
    )

    __mapper_args__ = {
        'polymorphic_on': user_type,
        'polymorphic_identity': 'USER',
    }

    @property
    def id(self):
        return self.user_id

    @classmethod
    def register_customer(
        cls,
        full_name: str,
        email: str,
        password: str,
        phone: str,
        gender: str,
        birth_year: int,
    ) -> 'User':
        raise NotImplementedError('User.register_customer is not implemented yet')

    @classmethod
    def authenticate(cls, email: str, password: str) -> 'User':
        raise NotImplementedError('User.authenticate is not implemented yet')

    @classmethod
    def activate_member_role(cls, user_id: int) -> bool:
        raise NotImplementedError('User.activate_member_role is not implemented yet')

    @classmethod
    def manage_staff_account(
        cls, user_id: int, role: str, status: str
    ) -> bool:
        raise NotImplementedError('User.manage_staff_account is not implemented yet')


class Trainer(User):
    __tablename__ = 'trainers'

    user_id = db.Column(
        db.Integer, db.ForeignKey('users.user_id'), primary_key=True
    )
    specialty = db.Column(db.String(100))
    max_members = db.Column(db.Integer, nullable=False, default=0)

    subscriptions = db.relationship(
        'Subscription',
        back_populates='trainer',
        lazy='dynamic',
        foreign_keys='Subscription.trainer_id',
    )
    workout_plans = db.relationship(
        'WorkoutPlan',
        back_populates='trainer',
        lazy='dynamic',
        foreign_keys='WorkoutPlan.trainer_id',
    )

    __mapper_args__ = {
        'polymorphic_identity': 'TRAINER',
    }

    @classmethod
    def find_optimal_trainer(
        cls, subscription_details: 'Subscription'
    ) -> 'Trainer':
        raise NotImplementedError('Trainer.find_optimal_trainer is not implemented yet')

    @classmethod
    def get_assigned_members(cls, trainer_id: int) -> list[User]:
        raise NotImplementedError('Trainer.get_assigned_members is not implemented yet')
