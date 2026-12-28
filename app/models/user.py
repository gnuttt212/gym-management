from __future__ import annotations

from datetime import date
from enum import Enum as RoleEnum

from flask_login import UserMixin
from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    func,
    or_,
    select,
)
from sqlalchemy.orm import relationship
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db, login_manager
from app.models.base import BaseModel
from app.utils.search import escape_like


class UserRoleEnum(RoleEnum):
    ADMIN = 1
    CUSTOMER = 2
    MEMBER = 3
    RECEPTIONIST = 4
    CASHIER = 5
    TRAINER = 6


STAFF_ROLES = (
    UserRoleEnum.ADMIN,
    UserRoleEnum.RECEPTIONIST,
    UserRoleEnum.CASHIER,
    UserRoleEnum.TRAINER,
)

DEFAULT_AVATAR = "/static/images/default-avatar.svg"


class User(UserMixin, BaseModel):
    __tablename__ = "users"

    full_name = Column(String(100), nullable=False)
    email = Column(String(120), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    phone = Column(String(20), nullable=False)
    gender = Column(String(10), nullable=False)  # Nam, Nữ, Khác
    birth_year = Column(Integer, nullable=False)
    avatar = Column(
        String(500),
        nullable=False,
        default=DEFAULT_AVATAR,
        server_default=DEFAULT_AVATAR,
    )
    role = Column(
        Enum(UserRoleEnum), default=UserRoleEnum.CUSTOMER, nullable=False
    )
    status = Column(String(20), default="ACTIVE", nullable=False)  # ACTIVE, LOCKED

    trainer_profile = relationship(
        "Trainer", back_populates="user", uselist=False
    )

    @property
    def is_active(self) -> bool:  # pyright: ignore[reportIncompatibleMethodOverride]
        return self.status == "ACTIVE"

    @classmethod
    def get_by_id(cls, user_id: int, for_update: bool = False) -> User | None:
        stmt = select(cls).where(cls.id == user_id)
        if for_update:
            stmt = stmt.with_for_update().execution_options(
                populate_existing=True
            )
        return db.session.execute(stmt).scalar_one_or_none()

    @classmethod
    def search_customers(cls, keyword: str | None) -> list[User]:
        if not keyword or not keyword.strip():
            return []
        pattern = f'%{escape_like(keyword.strip())}%'
        stmt = (
            select(cls)
            .where(
                cls.role.in_((UserRoleEnum.CUSTOMER, UserRoleEnum.MEMBER)),
                or_(
                    cls.full_name.ilike(pattern, escape='\\'),
                    cls.email.ilike(pattern, escape='\\'),
                    cls.phone.ilike(pattern, escape='\\'),
                ),
            )
            .order_by(cls.full_name, cls.id)
            .limit(50)
        )
        return list(db.session.scalars(stmt).all())

    @classmethod
    def get_by_email(cls, email: str | None) -> User | None:
        if not email:
            return None
        normalized_email = email.strip().lower()
        stmt = select(cls).where(func.lower(cls.email) == normalized_email)
        return db.session.execute(stmt).scalar_one_or_none()

    @classmethod
    def register_customer(
        cls,
        full_name: str,
        email: str,
        password: str,
        phone: str,
        gender: str,
        birth_year: int,
        avatar: str | None = None,
    ) -> User:
        cleaned_avatar = avatar.strip() if avatar else ''
        user = cls(
            full_name=full_name.strip(),
            email=email.strip().lower(),
            password_hash=generate_password_hash(password),
            phone=phone.strip(),
            gender=gender,
            birth_year=birth_year,
            avatar=cleaned_avatar or DEFAULT_AVATAR,
            role=UserRoleEnum.CUSTOMER,
            status="ACTIVE",
        )
        db.session.add(user)
        db.session.flush()
        return user

    @classmethod
    def authenticate(cls, email: str, password: str) -> User | None:
        user = cls.get_by_email(email)
        if user is None or not check_password_hash(user.password_hash, password):
            return None
        return user

    @classmethod
    def activate_member_role(cls, user_id: int) -> User | None:
        user = cls.get_by_id(user_id)
        if user is None:
            return None
        if user.status == "LOCKED":
            raise ValueError("Tài khoản đang bị khóa, không thể kích hoạt hội viên.")
        if user.role == UserRoleEnum.CUSTOMER:
            user.role = UserRoleEnum.MEMBER
            db.session.flush()
        return user

    @classmethod
    def exists_by_email(
        cls, email: str | None, exclude_id: int | None = None
    ) -> bool:
        if not email:
            return False
        normalized_email = email.strip().lower()
        stmt = select(cls.id).where(func.lower(cls.email) == normalized_email)
        if exclude_id is not None:
            stmt = stmt.where(cls.id != exclude_id)
        stmt = stmt.limit(1)
        return db.session.execute(stmt).first() is not None

    @classmethod
    def count_active_admins(cls) -> int:
        stmt = select(func.count(cls.id)).where(
            cls.role == UserRoleEnum.ADMIN,
            cls.status == "ACTIVE",
        )
        return int(db.session.execute(stmt).scalar_one() or 0)

    @classmethod
    def get_staff_list(cls) -> list[User]:
        stmt = (
            select(cls)
            .where(cls.role.in_(STAFF_ROLES))
            .order_by(cls.full_name, cls.id)
        )
        return list(db.session.scalars(stmt).all())

    @classmethod
    def create_staff(
        cls,
        full_name: str,
        email: str,
        password: str,
        phone: str,
        gender: str,
        birth_year: int,
        role: UserRoleEnum,
    ) -> User:
        user = cls(
            full_name=full_name.strip(),
            email=email.strip().lower(),
            password_hash=generate_password_hash(password),
            phone=phone.strip(),
            gender=gender,
            birth_year=birth_year,
            avatar=DEFAULT_AVATAR,
            role=role,
            status="ACTIVE",
        )
        db.session.add(user)
        db.session.flush()
        return user

    @classmethod
    def update_staff(
        cls,
        user_id: int,
        role: UserRoleEnum,
        status: str,
        *,
        full_name: str | None = None,
        email: str | None = None,
        phone: str | None = None,
        gender: str | None = None,
        birth_year: int | None = None,
        password: str | None = None,
    ) -> User | None:
        user = cls.get_by_id(user_id)
        if user is None:
            return None
        if full_name is not None:
            user.full_name = full_name.strip()
        if email is not None:
            user.email = email.strip().lower()
        if phone is not None:
            user.phone = phone.strip()
        if gender is not None:
            user.gender = gender
        if birth_year is not None:
            user.birth_year = birth_year
        if password:
            user.password_hash = generate_password_hash(password)
        user.role = role
        user.status = status
        db.session.flush()
        return user


class Trainer(db.Model):
    __tablename__ = "trainers"
    __table_args__ = (
        CheckConstraint(
            "max_members > 0", name="ck_trainers_max_members_positive"
        ),
    )

    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    specialty = Column(String(100), nullable=True)
    max_members = Column(Integer, default=15, nullable=False)
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(
        DateTime, default=func.now(), onupdate=func.now(), nullable=False
    )

    user = relationship("User", back_populates="trainer_profile")

    @classmethod
    def get_by_id(cls, user_id: int) -> Trainer | None:
        return db.session.get(cls, user_id)

    @classmethod
    def get_all_with_active_counts(
        cls, for_update: bool = False
    ) -> list[tuple[Trainer, int]]:
        from app.models.package import ACTIVE_SUBSCRIPTION_STATUSES, Subscription

        stmt = (
            select(cls)
            .join(User, cls.user_id == User.id)
            .where(
                User.role == UserRoleEnum.TRAINER,
                User.status == "ACTIVE",
            )
            .order_by(cls.user_id)
        )
        if for_update:
            stmt = stmt.with_for_update(of=cls)
        trainers = list(db.session.scalars(stmt).all())
        if not trainers:
            return []

        trainer_ids = [trainer.user_id for trainer in trainers]
        counts_stmt = (
            select(
                Subscription.trainer_id,
                func.count(func.distinct(Subscription.user_id)),
            )
            .where(
                Subscription.trainer_id.in_(trainer_ids),
                Subscription.status.in_(ACTIVE_SUBSCRIPTION_STATUSES),
                Subscription.end_date.is_not(None),
                Subscription.end_date >= date.today(),
            )
            .group_by(Subscription.trainer_id)
        )
        if for_update:
            counts_stmt = counts_stmt.with_for_update(read=True)
        counts = {
            trainer_id: int(count)
            for trainer_id, count in db.session.execute(counts_stmt).all()
        }
        return [
            (trainer, counts.get(trainer.user_id, 0)) for trainer in trainers
        ]

    @classmethod
    def get_all_profiles_map(cls) -> dict[int, Trainer]:
        stmt = select(cls).order_by(cls.user_id)
        return {
            trainer.user_id: trainer
            for trainer in db.session.scalars(stmt).all()
        }

    @classmethod
    def get_active_member_count(
        cls, trainer_id: int, for_update: bool = False
    ) -> int:
        from app.models.package import ACTIVE_SUBSCRIPTION_STATUSES, Subscription

        stmt = select(func.count(func.distinct(Subscription.user_id))).where(
            Subscription.trainer_id == trainer_id,
            Subscription.status.in_(ACTIVE_SUBSCRIPTION_STATUSES),
            Subscription.end_date.is_not(None),
            Subscription.end_date >= date.today(),
        )
        if for_update:
            stmt = stmt.with_for_update(read=True)
        return int(db.session.execute(stmt).scalar_one() or 0)

    @classmethod
    def ensure_profile(
        cls,
        user_id: int,
        specialty: str | None = None,
        max_members: int | None = None,
        *,
        clear_specialty: bool = False,
    ) -> Trainer:
        trainer = cls.get_by_id(user_id)
        if trainer is None:
            trainer = cls(
                user_id=user_id,
                specialty=None if clear_specialty else specialty,
                max_members=max_members if max_members is not None else 15,
            )
            db.session.add(trainer)
        else:
            if clear_specialty:
                trainer.specialty = None
            elif specialty is not None:
                trainer.specialty = specialty
            if max_members is not None:
                trainer.max_members = max_members
        db.session.flush()
        return trainer


@login_manager.user_loader
def load_user(user_id: str):
    try:
        user = db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None
    if user is None or user.status != "ACTIVE":
        return None
    return user
