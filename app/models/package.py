from __future__ import annotations

from datetime import date

from sqlalchemy import Boolean, Date, Float, ForeignKey, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel


class Package(BaseModel):
    __tablename__ = 'packages'

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    duration_value: Mapped[int] = mapped_column(nullable=False)
    duration_unit: Mapped[str] = mapped_column(String(20), nullable=False, default='MONTH')
    price: Mapped[float] = mapped_column(Float, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    subscriptions = relationship('Subscription', back_populates='package')

    @classmethod
    def get_active_packages(cls) -> list['Package']:
        raise NotImplementedError('Package.get_active_packages is not implemented yet')

    @classmethod
    def get_package_by_id(cls, package_id: int) -> 'Package':
        raise NotImplementedError('Package.get_package_by_id is not implemented yet')

    @classmethod
    def update_package_price(cls, package_id: int, new_price: float) -> bool:
        raise NotImplementedError('Package.update_package_price is not implemented yet')


class Subscription(BaseModel):
    __tablename__ = 'subscriptions'

    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), nullable=False)
    package_id: Mapped[int] = mapped_column(ForeignKey('packages.id'), nullable=False)
    trainer_id: Mapped[int | None] = mapped_column(ForeignKey('trainers.id'), nullable=True)
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default='PENDING_PAYMENT')

    user = relationship('User', foreign_keys=[user_id])
    package = relationship('Package', back_populates='subscriptions')
    trainer = relationship('Trainer', foreign_keys=[trainer_id])
    invoice = relationship('Invoice', back_populates='subscription', uselist=False)

    @classmethod
    def create_subscription(
        cls,
        user_id: int,
        package_id: int,
        start_date: date,
        end_date: date,
        status: str,
    ) -> 'Subscription':
        raise NotImplementedError('Subscription.create_subscription is not implemented yet')

    @classmethod
    def get_subscription_details(cls, subscription_id: int) -> 'Subscription':
        raise NotImplementedError('Subscription.get_subscription_details is not implemented yet')

    @classmethod
    def assign_trainer(cls, subscription_id: int, trainer_id: int) -> bool:
        raise NotImplementedError('Subscription.assign_trainer is not implemented yet')

    @classmethod
    def check_active_subscription(cls, member_id: int) -> bool:
        raise NotImplementedError('Subscription.check_active_subscription is not implemented yet')


class Invoice(BaseModel):
    __tablename__ = 'invoices'

    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), nullable=False)
    subscription_id: Mapped[int] = mapped_column(
        ForeignKey('subscriptions.id'), nullable=False, unique=True
    )
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    payment_method: Mapped[str | None] = mapped_column(String(30))
    payment_status: Mapped[str] = mapped_column(String(30), nullable=False, default='PENDING')
    gateway_response: Mapped[dict | None] = mapped_column(JSON)

    user = relationship('User', foreign_keys=[user_id])
    subscription = relationship('Subscription', back_populates='invoice')

    @classmethod
    def create_invoice(
        cls,
        user_id: int,
        subscription_id: int,
        amount: float,
        gateway_response: dict,
    ) -> 'Invoice':
        raise NotImplementedError('Invoice.create_invoice is not implemented yet')

    @classmethod
    def get_invoices_by_member(cls, member_id: int) -> list['Invoice']:
        raise NotImplementedError('Invoice.get_invoices_by_member is not implemented yet')

    @classmethod
    def get_monthly_revenue(cls, year: int) -> dict[int, float]:
        raise NotImplementedError('Invoice.get_monthly_revenue is not implemented yet')
