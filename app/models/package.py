from __future__ import annotations

from datetime import date, datetime

from ..extensions import db


class Package(db.Model):
    __tablename__ = 'packages'

    package_id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    duration_value = db.Column(db.Integer, nullable=False)
    duration_unit = db.Column(db.String(20), nullable=False, default='MONTH')
    price = db.Column(db.Float, nullable=False)
    description = db.Column(db.Text)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    subscriptions = db.relationship(
        'Subscription', back_populates='package', lazy='dynamic'
    )

    @classmethod
    def get_active_packages(cls) -> list['Package']:
        raise NotImplementedError('Package.get_active_packages is not implemented yet')

    @classmethod
    def get_package_by_id(cls, package_id: int) -> 'Package':
        raise NotImplementedError('Package.get_package_by_id is not implemented yet')

    @classmethod
    def update_package_price(cls, package_id: int, new_price: float) -> bool:
        raise NotImplementedError('Package.update_package_price is not implemented yet')


class Subscription(db.Model):
    __tablename__ = 'subscriptions'

    subscription_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey('users.user_id'), nullable=False
    )
    package_id = db.Column(
        db.Integer, db.ForeignKey('packages.package_id'), nullable=False
    )
    trainer_id = db.Column(
        db.Integer, db.ForeignKey('trainers.user_id'), nullable=True
    )
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    status = db.Column(
        db.String(30), nullable=False, default='PENDING_PAYMENT'
    )

    user = db.relationship(
        'User', back_populates='subscriptions', foreign_keys=[user_id]
    )
    package = db.relationship('Package', back_populates='subscriptions')
    trainer = db.relationship(
        'Trainer', back_populates='subscriptions', foreign_keys=[trainer_id]
    )
    invoice = db.relationship(
        'Invoice', back_populates='subscription', uselist=False
    )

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


class Invoice(db.Model):
    __tablename__ = 'invoices'

    invoice_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey('users.user_id'), nullable=False
    )
    subscription_id = db.Column(
        db.Integer,
        db.ForeignKey('subscriptions.subscription_id'),
        nullable=False,
        unique=True,
    )
    amount = db.Column(db.Float, nullable=False)
    payment_method = db.Column(db.String(30))
    payment_status = db.Column(db.String(30), nullable=False, default='PENDING')
    gateway_response = db.Column(db.JSON)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    user = db.relationship(
        'User', back_populates='invoices', foreign_keys=[user_id]
    )
    subscription = db.relationship('Subscription', back_populates='invoice')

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
