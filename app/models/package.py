from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Date,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    cast,
    func,
    or_,
    select,
)
from sqlalchemy.orm import relationship

from app.extensions import db
from app.models.base import BaseModel
from app.models.user import User
from app.utils import _to_decimal

ACTIVE_SUBSCRIPTION_STATUSES = ("ACTIVE", "PENDING_ASSIGNMENT")
PENDING_ASSIGNMENT_STATUS = "PENDING_ASSIGNMENT"
ACTIVE_STATUS = "ACTIVE"


class Package(BaseModel):
    __tablename__ = 'packages'

    name = Column(String(100), nullable=False)
    duration_months = Column(Integer, nullable=False)
    price = Column(Numeric(12, 2), nullable=False)
    description = Column(Text)
    is_active = Column(Boolean, nullable=False, default=True)

    subscriptions = relationship('Subscription', back_populates='package')

    @classmethod
    def get_active_packages(cls) -> list[Package]:
        stmt = (
            select(cls)
            .where(cls.is_active.is_(True))
            .order_by(cls.duration_months, cls.id)
        )
        return list(db.session.scalars(stmt).all())

    @classmethod
    def get_all_packages(cls) -> list[Package]:
        stmt = select(cls).order_by(cls.duration_months, cls.id)
        return list(db.session.scalars(stmt).all())

    @classmethod
    def get_by_id(cls, package_id: int) -> Package | None:
        return db.session.get(cls, package_id)

    @classmethod
    def create_package(
        cls,
        name: str,
        duration_months: int,
        price: Decimal | float,
        description: str | None,
    ) -> Package:
        package = cls(
            name=name.strip(),
            duration_months=duration_months,
            price=_to_decimal(price),
            description=description,
            is_active=True,
        )
        db.session.add(package)
        db.session.flush()
        return package

    @classmethod
    def update_package(
        cls,
        package_id: int,
        name: str,
        duration_months: int,
        price: Decimal | float,
        description: str | None,
        is_active: bool,
    ) -> Package | None:
        package = cls.get_by_id(package_id)
        if package is None:
            return None
        package.name = name.strip()
        package.duration_months = duration_months
        package.price = _to_decimal(price)
        package.description = description
        package.is_active = is_active
        db.session.flush()
        return package


class Subscription(BaseModel):
    __tablename__ = 'subscriptions'

    user_id = Column(ForeignKey('users.id'), nullable=False)
    package_id = Column(ForeignKey('packages.id'), nullable=False)
    trainer_id = Column(ForeignKey('trainers.user_id'), nullable=True)
    start_date = Column(Date)
    end_date = Column(Date)
    status = Column(String(30), nullable=False, default='PENDING_PAYMENT')

    user = relationship('User', foreign_keys=[user_id])
    package = relationship('Package', back_populates='subscriptions')
    trainer = relationship('Trainer', foreign_keys=[trainer_id])
    invoice = relationship('Invoice', back_populates='subscription', uselist=False)

    @classmethod
    def get_by_id(
        cls, subscription_id: int, for_update: bool = False
    ) -> Subscription | None:
        stmt = select(cls).where(cls.id == subscription_id)
        if for_update:
            stmt = stmt.with_for_update()
        return db.session.execute(stmt).scalar_one_or_none()

    @classmethod
    def get_latest_valid_by_member(cls, member_id: int) -> Subscription | None:
        stmt = (
            select(cls)
            .where(
                cls.user_id == member_id,
                cls.status.in_(ACTIVE_SUBSCRIPTION_STATUSES),
                cls.end_date.is_not(None),
                cls.end_date >= date.today(),
            )
            .order_by(cls.end_date.desc(), cls.id.desc())
            .limit(1)
        )
        return db.session.scalars(stmt).first()

    @classmethod
    def has_active_subscription(cls, member_id: int) -> bool:
        stmt = (
            select(cls.id)
            .where(
                cls.user_id == member_id,
                cls.status.in_(ACTIVE_SUBSCRIPTION_STATUSES),
                cls.end_date.is_not(None),
                cls.end_date >= date.today(),
            )
            .limit(1)
        )
        return db.session.execute(stmt).first() is not None

    @classmethod
    def is_member_assigned_to_trainer(
        cls, member_id: int, trainer_id: int
    ) -> bool:
        stmt = (
            select(cls.id)
            .where(
                cls.user_id == member_id,
                cls.trainer_id == trainer_id,
                cls.status.in_(ACTIVE_SUBSCRIPTION_STATUSES),
                cls.end_date.is_not(None),
                cls.end_date >= date.today(),
            )
            .limit(1)
        )
        return db.session.execute(stmt).first() is not None

    @classmethod
    def create_subscription(
        cls,
        user_id: int,
        package_id: int,
        start_date: date | None,
        end_date: date | None,
        status: str,
        trainer_id: int | None = None,
    ) -> Subscription:
        subscription = cls(
            user_id=user_id,
            package_id=package_id,
            trainer_id=trainer_id,
            start_date=start_date,
            end_date=end_date,
            status=status,
        )
        db.session.add(subscription)
        db.session.flush()
        return subscription

    @classmethod
    def assign_trainer_and_activate(
        cls, subscription_id: int, trainer_id: int
    ) -> bool:
        subscription = cls.get_by_id(subscription_id, for_update=True)
        if subscription is None:
            return False
        subscription.trainer_id = trainer_id
        subscription.status = ACTIVE_STATUS
        db.session.flush()
        return True

    @classmethod
    def activate(cls, subscription_id: int) -> Subscription | None:
        subscription = cls.get_by_id(subscription_id, for_update=True)
        if subscription is None:
            return None
        subscription.status = ACTIVE_STATUS
        db.session.flush()
        return subscription

    @classmethod
    def get_pending_assignment_list(cls) -> list[Subscription]:
        stmt = (
            select(cls)
            .where(cls.status == PENDING_ASSIGNMENT_STATUS)
            .order_by(cls.id)
        )
        return list(db.session.scalars(stmt).all())

    @classmethod
    def get_new_members_by_month(cls, year: int) -> dict[int, int]:
        start = datetime(year, 1, 1)
        end = datetime(year + 1, 1, 1)
        month_expr = func.extract('month', cls.created_at)
        stmt = (
            select(month_expr, func.count(func.distinct(cls.user_id)))
            .where(cls.created_at >= start, cls.created_at < end)
            .group_by(month_expr)
        )
        result = {month: 0 for month in range(1, 13)}
        for month, count in db.session.execute(stmt).all():
            if month is not None:
                result[int(month)] = int(count)
        return result

    @classmethod
    def count_active_members(cls) -> int:
        stmt = select(func.count(func.distinct(cls.user_id))).where(
            cls.status.in_(ACTIVE_SUBSCRIPTION_STATUSES),
            cls.end_date.is_not(None),
            cls.end_date >= date.today(),
        )
        return int(db.session.execute(stmt).scalar_one() or 0)


class Invoice(BaseModel):
    __tablename__ = 'invoices'

    user_id = Column(ForeignKey('users.id'), nullable=False)
    subscription_id = Column(
        ForeignKey('subscriptions.id'), nullable=False, unique=True
    )
    amount = Column(Numeric(12, 2), nullable=False)
    payment_method = Column(String(30))
    payment_status = Column(String(30), nullable=False, default='PENDING')
    transaction_ref = Column(String(100), nullable=True, unique=True)
    gateway_response = Column(JSON)

    user = relationship('User', foreign_keys=[user_id])
    subscription = relationship('Subscription', back_populates='invoice')

    @classmethod
    def create_invoice(
        cls,
        user_id: int,
        subscription_id: int,
        amount: Decimal | float,
        payment_method: str | None,
        payment_status: str,
        transaction_ref: str | None,
        gateway_response: dict | None,
    ) -> Invoice:
        invoice = cls(
            user_id=user_id,
            subscription_id=subscription_id,
            amount=_to_decimal(amount),
            payment_method=payment_method,
            payment_status=payment_status,
            transaction_ref=transaction_ref,
            gateway_response=gateway_response,
        )
        db.session.add(invoice)
        db.session.flush()
        return invoice

    @classmethod
    def exists_by_transaction_ref(cls, ref: str | None) -> bool:
        if not ref:
            return False
        stmt = (
            select(cls.id)
            .where(cls.transaction_ref == ref.strip())
            .limit(1)
        )
        return db.session.execute(stmt).first() is not None

    @classmethod
    def get_by_member(cls, member_id: int) -> list[Invoice]:
        stmt = (
            select(cls)
            .where(cls.user_id == member_id)
            .order_by(cls.created_at.desc(), cls.id.desc())
        )
        return list(db.session.scalars(stmt).all())

    @classmethod
    def search_invoices(
        cls,
        keyword: str | None,
        status: str | None,
        date_from: date | None,
        date_to: date | None,
    ) -> list[Invoice]:
        stmt = select(cls).join(User, cls.user_id == User.id)
        if keyword and keyword.strip():
            pattern = f'%{keyword.strip()}%'
            conditions = [
                User.full_name.ilike(pattern),
                User.email.ilike(pattern),
                User.phone.ilike(pattern),
                cls.transaction_ref.ilike(pattern),
                cls.payment_method.ilike(pattern),
                cast(cls.id, String).ilike(pattern),
            ]
            stmt = stmt.where(or_(*conditions))
        if status:
            stmt = stmt.where(cls.payment_status == status)
        if date_from is not None:
            start = (
                date_from
                if isinstance(date_from, datetime)
                else datetime.combine(date_from, time.min)
            )
            stmt = stmt.where(cls.created_at >= start)
        if date_to is not None:
            if isinstance(date_to, datetime):
                end = date_to
            else:
                end = datetime.combine(date_to + timedelta(days=1), time.min)
            stmt = stmt.where(cls.created_at < end)
        stmt = stmt.order_by(cls.created_at.desc(), cls.id.desc())
        return list(db.session.scalars(stmt).all())

    @classmethod
    def get_monthly_revenue(cls, year: int) -> dict[int, Decimal]:
        start = datetime(year, 1, 1)
        end = datetime(year + 1, 1, 1)
        month_expr = func.extract('month', cls.created_at)
        stmt = (
            select(month_expr, func.sum(cls.amount))
            .where(
                cls.payment_status == 'PAID',
                cls.created_at >= start,
                cls.created_at < end,
            )
            .group_by(month_expr)
        )
        result = {month: Decimal(0) for month in range(1, 13)}
        for month, total in db.session.execute(stmt).all():
            if month is not None and total is not None:
                result[int(month)] = _to_decimal(total)
        return result
