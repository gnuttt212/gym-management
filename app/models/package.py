from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    ForeignKey,
    Index,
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
from app.utils import to_decimal
from app.utils.cache import (
    ACTIVE_PACKAGES_CACHE_KEY,
    delete_cached_key,
    get_cached_json,
    set_cached_json,
)
from app.utils.search import escape_like

PENDING_PAYMENT = "PENDING_PAYMENT"
PENDING_ASSIGNMENT = "PENDING_ASSIGNMENT"
ACTIVE = "ACTIVE"
EXPIRED = "EXPIRED"
CANCELLED = "CANCELLED"

ACTIVE_SUBSCRIPTION_STATUSES = (ACTIVE, PENDING_ASSIGNMENT)
PENDING_ASSIGNMENT_STATUS = PENDING_ASSIGNMENT
ACTIVE_STATUS = ACTIVE


class Package(BaseModel):
    __tablename__ = 'packages'
    __table_args__ = (
        CheckConstraint(
            "duration_months > 0",
            name="ck_packages_duration_months_positive",
        ),
        CheckConstraint(
            "price >= 0",
            name="ck_packages_price_non_negative",
        ),
    )

    name = Column(String(100), nullable=False)
    duration_months = Column(Integer, nullable=False)
    price = Column(Numeric(12, 0), nullable=False)
    description = Column(Text)
    is_active = Column(Boolean, nullable=False, default=True)

    subscriptions = relationship('Subscription', back_populates='package')

    @staticmethod
    def _to_cache_dict(package: Package) -> dict:
        return {
            'id': package.id,
            'name': package.name,
            'duration_months': package.duration_months,
            'price': str(package.price),
            'description': package.description,
            'is_active': bool(package.is_active),
        }

    @classmethod
    def _from_cache_dict(cls, data: dict) -> Package:
        return cls(
            id=int(data['id']),
            name=data['name'],
            duration_months=int(data['duration_months']),
            price=to_decimal(data['price']),
            description=data.get('description'),
            is_active=bool(data.get('is_active', True)),
        )

    @classmethod
    def get_active_packages(cls) -> list[Package]:
        cached = get_cached_json(ACTIVE_PACKAGES_CACHE_KEY)
        if isinstance(cached, list):
            try:
                return [cls._from_cache_dict(item) for item in cached]
            except (KeyError, TypeError, ValueError, InvalidOperation):
                delete_cached_key(ACTIVE_PACKAGES_CACHE_KEY)
        stmt = (
            select(cls)
            .where(cls.is_active.is_(True))
            .order_by(cls.duration_months, cls.id)
        )
        packages = list(db.session.scalars(stmt).all())
        set_cached_json(
            ACTIVE_PACKAGES_CACHE_KEY,
            [cls._to_cache_dict(package) for package in packages],
        )
        return packages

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
            price=to_decimal(price),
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
        package.price = to_decimal(price)
        package.description = description
        package.is_active = is_active
        db.session.flush()
        return package


class Subscription(BaseModel):
    __tablename__ = 'subscriptions'
    __table_args__ = (
        Index(
            "ix_subscriptions_trainer_status_end",
            "trainer_id",
            "status",
            "end_date",
        ),
    )

    PENDING_PAYMENT = PENDING_PAYMENT
    PENDING_ASSIGNMENT = PENDING_ASSIGNMENT
    ACTIVE = ACTIVE
    EXPIRED = EXPIRED
    CANCELLED = CANCELLED

    user_id = Column(ForeignKey('users.id'), nullable=False)
    package_id = Column(ForeignKey('packages.id'), nullable=False)
    trainer_id = Column(ForeignKey('trainers.user_id'), nullable=True)
    start_date = Column(Date)
    end_date = Column(Date)
    status = Column(String(30), nullable=False, default=PENDING_PAYMENT)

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
            stmt = stmt.with_for_update().execution_options(
                populate_existing=True
            )
        return db.session.execute(stmt).scalar_one_or_none()

    @classmethod
    def get_user_id(cls, subscription_id: int) -> int | None:
        stmt = select(cls.user_id).where(cls.id == subscription_id)
        return db.session.execute(stmt).scalar_one_or_none()

    @classmethod
    def get_latest_valid_by_member(
        cls, member_id: int, for_update: bool = False
    ) -> Subscription | None:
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
        if for_update:
            stmt = stmt.with_for_update().execution_options(
                populate_existing=True
            )
        return db.session.scalars(stmt).first()

    @classmethod
    def has_any_by_member(
        cls, member_id: int, exclude_id: int | None = None
    ) -> bool:
        stmt = select(cls.id).where(
            cls.user_id == member_id,
            cls.status.notin_((PENDING_PAYMENT, CANCELLED)),
            cls.end_date.is_not(None),
        )
        if exclude_id is not None:
            stmt = stmt.where(cls.id != exclude_id)
        return db.session.execute(stmt.limit(1)).first() is not None

    @classmethod
    def create_pending_payment(
        cls, user_id: int, package_id: int
    ) -> Subscription:
        return cls.create_subscription(
            user_id,
            package_id,
            None,
            None,
            PENDING_PAYMENT,
            None,
        )

    @classmethod
    def get_pending_payment_by_user(
        cls, user_id: int, for_update: bool = False
    ) -> Subscription | None:
        stmt = (
            select(cls)
            .where(
                cls.user_id == user_id,
                cls.status == PENDING_PAYMENT,
            )
            .order_by(cls.created_at.desc(), cls.id.desc())
            .limit(1)
        )
        if for_update:
            stmt = stmt.with_for_update().execution_options(
                populate_existing=True
            )
        return db.session.scalars(stmt).first()

    @classmethod
    def get_pending_payment_list(
        cls, keyword: str | None = None
    ) -> list[Subscription]:
        stmt = select(cls).join(User, cls.user_id == User.id).where(
            cls.status == PENDING_PAYMENT
        )
        if keyword and keyword.strip():
            pattern = f"%{escape_like(keyword.strip())}%"
            code_expr = func.concat(
                'COUNTER-',
                func.lpad(cast(cls.id, String), 6, '0'),
            )
            stmt = stmt.where(
                or_(
                    User.phone.ilike(pattern, escape='\\'),
                    User.full_name.ilike(pattern, escape='\\'),
                    User.email.ilike(pattern, escape='\\'),
                    cast(cls.id, String).ilike(pattern, escape='\\'),
                    code_expr.ilike(pattern, escape='\\'),
                )
            )
        stmt = stmt.order_by(cls.created_at.asc(), cls.id.asc())
        return list(db.session.scalars(stmt).all())

    @classmethod
    def complete_pending_payment(
        cls,
        subscription_id: int,
        start_date: date,
        end_date: date,
        trainer_id: int | None,
        status: str,
    ) -> Subscription | None:
        subscription = cls.get_by_id(subscription_id, for_update=True)
        if subscription is None or subscription.status != PENDING_PAYMENT:
            return None
        subscription.start_date = start_date
        subscription.end_date = end_date
        subscription.trainer_id = trainer_id
        subscription.status = status
        db.session.flush()
        return subscription

    @classmethod
    def cancel_pending_payment(
        cls, subscription_id: int
    ) -> Subscription | None:
        subscription = cls.get_by_id(subscription_id, for_update=True)
        if subscription is None or subscription.status != PENDING_PAYMENT:
            return None
        subscription.status = CANCELLED
        db.session.flush()
        return subscription

    @classmethod
    def cancel_pending_by_user(cls, member_id: int) -> int:
        stmt = (
            select(cls)
            .where(
                cls.user_id == member_id,
                cls.status == PENDING_PAYMENT,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        pending = list(db.session.scalars(stmt).all())
        for subscription in pending:
            subscription.status = CANCELLED
        if pending:
            db.session.flush()
        return len(pending)

    @staticmethod
    def get_pending_code(subscription_id: int) -> str:
        return f"COUNTER-{subscription_id:06d}"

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
        cls,
        subscription_id: int,
        trainer_id: int,
        only_if_pending: bool = True,
    ) -> bool:
        subscription = cls.get_by_id(subscription_id, for_update=True)
        if subscription is None:
            return False
        if only_if_pending and subscription.status != PENDING_ASSIGNMENT_STATUS:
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
        if subscription.status not in (PENDING_PAYMENT, PENDING_ASSIGNMENT):
            return None
        subscription.status = ACTIVE_STATUS
        db.session.flush()
        return subscription

    @classmethod
    def get_active_by_trainer(cls, trainer_id: int) -> list[Subscription]:
        """Lấy các gói tập còn hạn đang được phân công cho một HLV."""
        stmt = (
            select(cls)
            .where(
                cls.trainer_id == trainer_id,
                cls.status.in_(ACTIVE_SUBSCRIPTION_STATUSES),
                cls.end_date.is_not(None),
                cls.end_date >= date.today(),
            )
            .order_by(cls.end_date.desc(), cls.id.desc())
        )
        return list(db.session.scalars(stmt).all())

    @classmethod
    def get_pending_assignment_list(cls) -> list[Subscription]:
        stmt = (
            select(cls)
            .where(cls.status == PENDING_ASSIGNMENT_STATUS)
            .order_by(cls.id)
        )
        return list(db.session.scalars(stmt).all())

    @classmethod
    def get_valid_pending_assignment_list(cls) -> list[Subscription]:
        stmt = (
            select(cls)
            .where(
                cls.status == PENDING_ASSIGNMENT_STATUS,
                cls.end_date.is_not(None),
                cls.end_date >= date.today(),
            )
            .order_by(cls.id)
        )
        return list(db.session.scalars(stmt).all())

    @classmethod
    def get_active_assigned_list(cls) -> list[Subscription]:
        stmt = (
            select(cls)
            .where(
                cls.status == ACTIVE_STATUS,
                cls.end_date.is_not(None),
                cls.end_date >= date.today(),
            )
            .order_by(cls.end_date.desc(), cls.id.desc())
        )
        return list(db.session.scalars(stmt).all())

    @classmethod
    def get_new_members_by_month(cls, year: int) -> dict[int, int]:
        first_paid = (
            select(
                Invoice.user_id.label('user_id'),
                func.min(Invoice.created_at).label('first_paid_at'),
            )
            .where(Invoice.payment_status == 'PAID')
            .group_by(Invoice.user_id)
            .subquery()
        )
        start = datetime(year, 1, 1)
        end = datetime(year + 1, 1, 1)
        month_expr = func.extract('month', first_paid.c.first_paid_at)
        stmt = (
            select(month_expr, func.count(first_paid.c.user_id))
            .where(
                first_paid.c.first_paid_at >= start,
                first_paid.c.first_paid_at < end,
            )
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

    @classmethod
    def get_active_members_breakdown(cls) -> dict:
        stmt = (
            select(
                cls.user_id,
                cls.status,
                Package.name,
            )
            .join(Package, cls.package_id == Package.id)
            .where(
                cls.status.in_(ACTIVE_SUBSCRIPTION_STATUSES),
                cls.end_date.is_not(None),
                cls.end_date >= date.today(),
            )
            .order_by(cls.end_date.desc(), cls.id.desc())
        )
        seen_users: dict[int, tuple[str, str]] = {}
        for user_id, status, package_name in db.session.execute(stmt).all():
            if user_id not in seen_users:
                seen_users[user_id] = (status, package_name)
            elif seen_users[user_id][0] != ACTIVE_STATUS and status == ACTIVE_STATUS:
                seen_users[user_id] = (status, seen_users[user_id][1])

        active_assigned = sum(
            1 for status, _ in seen_users.values() if status == ACTIVE_STATUS
        )
        pending_assignment = len(seen_users) - active_assigned
        package_counts: dict[str, int] = {}
        for _, package_name in seen_users.values():
            package_counts[package_name] = (
                package_counts.get(package_name, 0) + 1
            )

        by_package = [
            {'packageName': pkg_name, 'memberCount': count}
            for pkg_name, count in sorted(
                package_counts.items(), key=lambda item: (-item[1], item[0])
            )
        ]
        return {
            'totalActive': len(seen_users),
            'byStatus': {
                'active': active_assigned,
                'pendingAssignment': pending_assignment,
            },
            'byPackage': by_package,
        }


class Invoice(BaseModel):
    __tablename__ = 'invoices'
    __table_args__ = (
        CheckConstraint(
            "amount >= 0", name="ck_invoices_amount_non_negative"
        ),
    )

    user_id = Column(ForeignKey('users.id'), nullable=False)
    subscription_id = Column(
        ForeignKey('subscriptions.id'), nullable=False, unique=True
    )
    amount = Column(Numeric(12, 0), nullable=False)
    payment_method = Column(String(30))
    payment_status = Column(String(30), nullable=False, default='PAID')
    transaction_ref = Column(String(100), nullable=True, unique=True)
    gateway_response = Column(JSON)

    user = relationship('User', foreign_keys=[user_id])
    subscription = relationship('Subscription', back_populates='invoice')

    @property
    def display_code(self) -> str:
        if self.transaction_ref:
            return self.transaction_ref
        return f"HD-{self.id}"

    @classmethod
    def get_by_id(cls, invoice_id: int) -> Invoice | None:
        return db.session.get(cls, invoice_id)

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
        normalized_ref = (
            transaction_ref.strip()
            if isinstance(transaction_ref, str)
            else transaction_ref
        )
        if not normalized_ref:
            normalized_ref = None
        invoice = cls(
            user_id=user_id,
            subscription_id=subscription_id,
            amount=to_decimal(amount),
            payment_method=payment_method,
            payment_status=payment_status,
            transaction_ref=normalized_ref,
            gateway_response=gateway_response,
        )
        db.session.add(invoice)
        db.session.flush()
        return invoice

    @classmethod
    def exists_by_transaction_ref(cls, ref: str | None) -> bool:
        if not isinstance(ref, str) or not ref.strip():
            return False
        stmt = (
            select(cls.id)
            .where(cls.transaction_ref == ref.strip())
            .limit(1)
        )
        return db.session.execute(stmt).first() is not None

    @classmethod
    def get_by_transaction_ref(cls, ref: str | None) -> Invoice | None:
        if not isinstance(ref, str) or not ref.strip():
            return None
        stmt = select(cls).where(cls.transaction_ref == ref.strip()).limit(1)
        return db.session.scalars(stmt).first()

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
            pattern = f'%{escape_like(keyword.strip())}%'
            conditions = [
                User.full_name.ilike(pattern, escape='\\'),
                User.email.ilike(pattern, escape='\\'),
                User.phone.ilike(pattern, escape='\\'),
                cls.transaction_ref.ilike(pattern, escape='\\'),
                cls.payment_method.ilike(pattern, escape='\\'),
                cast(cls.id, String).ilike(pattern, escape='\\'),
                func.concat('HD-', cast(cls.id, String)).ilike(
                    pattern, escape='\\'
                ),
            ]
            stmt = stmt.where(or_(*conditions))
        if status:
            stmt = stmt.where(cls.payment_status == status)
        # MySQL DATETIME chỉ lưu được từ 1000-01-01 đến 9999-12-31
        min_datetime = datetime(1000, 1, 1)
        if date_from is not None:
            start = (
                date_from
                if isinstance(date_from, datetime)
                else datetime.combine(date_from, time.min)
            )
            stmt = stmt.where(cls.created_at >= max(start, min_datetime))
        if date_to is not None:
            if isinstance(date_to, datetime):
                end = date_to
            elif date_to >= date(9999, 12, 31):
                end = None
            else:
                end = datetime.combine(date_to + timedelta(days=1), time.min)
                end = max(end, min_datetime)
            if end is not None:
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
                result[int(month)] = to_decimal(total)
        return result
