from __future__ import annotations

import os
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
from sqlalchemy import func, select
from werkzeug.security import generate_password_hash

load_dotenv(ROOT / '.env')

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models import (  # noqa: E402
    Exercise,
    Invoice,
    Package,
    Setting,
    Subscription,
    Trainer,
    User,
    UserRoleEnum,
    WorkoutDetail,
    WorkoutPlan,
)
from app.utils.cache import (  # noqa: E402
    ACTIVE_EXERCISES_CACHE_KEY,
    ACTIVE_PACKAGES_CACHE_KEY,
    SETTING_MAX_WORKOUT_DAYS_CACHE_KEY,
    delete_cached_key,
)
from app.utils.db import db_transaction  # noqa: E402

# Chỉ dùng cho môi trường dev khi chưa cấu hình SEED_DEFAULT_PASSWORD.
FALLBACK_SEED_PASSWORD = 'Seed@123456'

USERS = (
    ('admin@gym.vn', UserRoleEnum.ADMIN, 'Quản Trị Viên', '0900000002', 'Nam', 1988),
    ('receptionist@gym.vn', UserRoleEnum.RECEPTIONIST, 'Lễ Tân', '0900000003', 'Nữ', 1995),
    ('cashier@gym.vn', UserRoleEnum.CASHIER, 'Thu Ngân', '0900000004', 'Nữ', 1996),
    ('trainer1@gym.vn', UserRoleEnum.TRAINER, 'Huấn Luyện Viên Một', '0900000022', 'Nam', 1990),
    ('trainer2@gym.vn', UserRoleEnum.TRAINER, 'Huấn Luyện Viên Hai', '0900000023', 'Nam', 1992),
    ('trainer3@gym.vn', UserRoleEnum.TRAINER, 'Huấn Luyện Viên Ba', '0900000024', 'Nữ', 1994),
    ('customer1@gym.vn', UserRoleEnum.CUSTOMER, 'Khách Hàng Một', '0900000032', 'Nam', 1999),
    ('customer2@gym.vn', UserRoleEnum.CUSTOMER, 'Khách Hàng Hai', '0900000033', 'Nữ', 2000),
    ('member1@gym.vn', UserRoleEnum.MEMBER, 'Hội Viên Một', '0900000042', 'Nam', 1997),
    ('member2@gym.vn', UserRoleEnum.MEMBER, 'Hội Viên Hai', '0900000043', 'Nữ', 1998),
    ('member3@gym.vn', UserRoleEnum.MEMBER, 'Hội Viên Ba', '0900000044', 'Nam', 1996),
    ('member4@gym.vn', UserRoleEnum.MEMBER, 'Hội Viên Bốn', '0900000045', 'Nữ', 1993),
)

TRAINER_PROFILES = (
    ('trainer1@gym.vn', 'Sức mạnh', 2),
    ('trainer2@gym.vn', 'Cardio', 15),
    ('trainer3@gym.vn', 'Yoga', 15),
)

PACKAGES = (
    ('Gói 1 tháng', 1, Decimal('500000'), 'Gói tập 1 tháng tiêu chuẩn', True),
    ('Gói 3 tháng', 3, Decimal('1350000'), 'Gói tập 3 tháng tiết kiệm', True),
    ('Gói 6 tháng', 6, Decimal('2400000'), 'Gói tập 6 tháng', True),
    ('Gói 12 tháng', 12, Decimal('4200000'), 'Gói tập 12 tháng ưu đãi', True),
    ('Gói 24 tháng cũ', 24, Decimal('8000000'), 'Gói ngừng áp dụng', False),
)

EXERCISES = (
    ('Bench Press', 'Chest', 'Đẩy ngực với tạ đòn'),
    ('Squat', 'Legs', 'Gánh tạ đùi'),
    ('Plank', 'Core', 'Giữ thân người thẳng'),
    ('Pull Up', 'Back', 'Kéo xà đơn'),
    ('Shoulder Press', 'Shoulders', 'Đẩy vai'),
    ('Deadlift', 'Back', 'Nâng tạ địa hình'),
    ('Bicep Curl', 'Arms', 'Cuốn tạ tay'),
    ('Treadmill Run', 'Cardio', 'Chạy bộ trên máy'),
)

WORKOUT_DETAILS = (
    ('MON', 'Bench Press', 4, 10),
    ('WED', 'Squat', 4, 8),
    ('FRI', 'Plank', 3, 15),
)


def _ensure_user(
    email: str,
    role: UserRoleEnum,
    full_name: str,
    phone: str,
    gender: str,
    birth_year: int,
    password: str,
) -> User:
    user = User.get_by_email(email)
    if user is None:
        user = User(
            full_name=full_name,
            email=email,
            password_hash=generate_password_hash(password),
            phone=phone,
            gender=gender,
            birth_year=birth_year,
            role=role,
            status='ACTIVE',
        )
        db.session.add(user)
        db.session.flush()
        return user

    user.full_name = full_name
    user.email = email
    user.phone = phone
    user.gender = gender
    user.birth_year = birth_year
    user.role = role
    user.status = 'ACTIVE'
    db.session.flush()
    return user


def _ensure_package(
    name: str,
    duration_months: int,
    price: Decimal,
    description: str,
    is_active: bool,
) -> Package:
    package = db.session.scalars(
        select(Package).where(Package.name == name)
    ).first()
    if package is None:
        package = Package.create_package(
            name, duration_months, price, description
        )
        package.is_active = is_active
        db.session.flush()
        return package
    return Package.update_package(
        package.id, name, duration_months, price, description, is_active
    )


def _ensure_exercise(
    name: str, muscle_group: str, description: str
) -> Exercise:
    exercise = db.session.scalars(
        select(Exercise).where(func.lower(Exercise.name) == name.lower())
    ).first()
    if exercise is None:
        return Exercise.create(name, muscle_group, description)
    return Exercise.update(
        exercise.id, name, muscle_group, description, True
    )


def _ensure_paid_subscription(
    member: User,
    package: Package,
    trainer_id: int | None,
    status: str,
    start_date: date,
    end_date: date,
    transaction_ref: str,
    amount: Decimal,
    created_at: datetime,
) -> Subscription:
    invoice = db.session.scalars(
        select(Invoice).where(Invoice.transaction_ref == transaction_ref)
    ).first()
    if invoice is not None:
        return db.session.get(Subscription, invoice.subscription_id)

    subscription = Subscription.create_subscription(
        user_id=member.id,
        package_id=package.id,
        start_date=start_date,
        end_date=end_date,
        status=status,
        trainer_id=trainer_id,
    )
    invoice = Invoice.create_invoice(
        user_id=member.id,
        subscription_id=subscription.id,
        amount=amount,
        payment_method='CASH',
        payment_status='PAID',
        transaction_ref=transaction_ref,
        gateway_response=None,
    )
    invoice.created_at = created_at
    db.session.flush()
    return subscription


def _ensure_pending_payment_subscription(
    customer: User, package: Package
) -> Subscription:
    subscription = db.session.scalars(
        select(Subscription).where(
            Subscription.user_id == customer.id,
            Subscription.status == Subscription.PENDING_PAYMENT,
        )
    ).first()
    if subscription is not None:
        return subscription
    return Subscription.create_subscription(
        user_id=customer.id,
        package_id=package.id,
        start_date=None,
        end_date=None,
        status=Subscription.PENDING_PAYMENT,
        trainer_id=None,
    )


def _seed_workout_plan(
    member: User,
    trainer: User,
    exercises: dict[str, Exercise],
) -> None:
    plan = WorkoutPlan.get_active_by_member(member.id)
    if plan is None:
        plan = WorkoutPlan.create_plan(member.id, trainer.id)

    existing_keys = {
        (detail.exercise_id, detail.day_of_week)
        for detail in WorkoutDetail.get_by_plan_id(plan.id)
    }
    new_items = []
    for day_of_week, exercise_name, sets, reps in WORKOUT_DETAILS:
        exercise = exercises[exercise_name]
        if (exercise.id, day_of_week) not in existing_keys:
            new_items.append(
                {
                    'exercise_id': exercise.id,
                    'sets': sets,
                    'reps': reps,
                    'day_of_week': day_of_week,
                }
            )
    if new_items:
        WorkoutDetail.bulk_create(plan.id, new_items)


def seed_database(app) -> None:
    configured_password = os.environ.get('SEED_DEFAULT_PASSWORD', '').strip()
    password = configured_password or FALLBACK_SEED_PASSWORD

    today = date.today()

    with app.app_context():
        with db_transaction():
            Setting.set_value(
                'MAX_WORKOUT_DAYS', '5', 'Số ngày tập tối đa mỗi tuần'
            )

            users = {
                email: _ensure_user(
                    email,
                    role,
                    full_name,
                    phone,
                    gender,
                    birth_year,
                    password,
                )
                for email, role, full_name, phone, gender, birth_year in USERS
            }

            for email, specialty, max_members in TRAINER_PROFILES:
                Trainer.ensure_profile(
                    users[email].id, specialty, max_members
                )

            packages = {}
            for name, months, price, description, is_active in PACKAGES:
                package = _ensure_package(
                    name, months, price, description, is_active
                )
                packages[months] = package

            exercises = {
                name: _ensure_exercise(name, muscle_group, description)
                for name, muscle_group, description in EXERCISES
            }

            member1 = users['member1@gym.vn']
            member2 = users['member2@gym.vn']
            member3 = users['member3@gym.vn']
            member4 = users['member4@gym.vn']
            trainer1 = users['trainer1@gym.vn']

            _ensure_paid_subscription(
                member=member1,
                package=packages[1],
                trainer_id=trainer1.id,
                status=Subscription.EXPIRED,
                start_date=date(2025, 1, 5),
                end_date=date(2025, 2, 4),
                transaction_ref='SEED-INV-2025-001',
                amount=Decimal('500000'),
                created_at=datetime(2025, 1, 5, 9, 0),
            )
            _ensure_paid_subscription(
                member=member1,
                package=packages[12],
                trainer_id=trainer1.id,
                status=Subscription.ACTIVE,
                start_date=date(2026, 1, 1),
                end_date=date(2026, 12, 31),
                transaction_ref='SEED-INV-2025-002',
                amount=Decimal('4200000'),
                created_at=datetime(2025, 12, 20, 9, 0),
            )
            _ensure_paid_subscription(
                member=member1,
                package=packages[12],
                trainer_id=trainer1.id,
                status=Subscription.ACTIVE,
                start_date=date(2027, 1, 1),
                end_date=date(2027, 12, 31),
                transaction_ref='SEED-INV-2026-001',
                amount=Decimal('4200000'),
                created_at=datetime(2026, 12, 1, 9, 0),
            )
            _ensure_paid_subscription(
                member=member2,
                package=packages[3],
                trainer_id=trainer1.id,
                status=Subscription.ACTIVE,
                start_date=today - timedelta(days=30),
                end_date=today + timedelta(days=60),
                transaction_ref='SEED-INV-2026-002',
                amount=Decimal('1350000'),
                created_at=datetime(2026, 3, 15, 9, 0),
            )
            _ensure_paid_subscription(
                member=member3,
                package=packages[1],
                trainer_id=None,
                status=Subscription.PENDING_ASSIGNMENT,
                start_date=today,
                end_date=today + timedelta(days=30),
                transaction_ref='SEED-INV-2026-003',
                amount=Decimal('500000'),
                created_at=datetime(2026, 7, 20, 9, 0),
            )
            _ensure_paid_subscription(
                member=member4,
                package=packages[3],
                trainer_id=trainer1.id,
                status=Subscription.ACTIVE,
                start_date=today - timedelta(days=90),
                end_date=today - timedelta(days=30),
                transaction_ref='SEED-INV-2026-004',
                amount=Decimal('1350000'),
                created_at=datetime(2026, 5, 10, 9, 0),
            )
            _ensure_pending_payment_subscription(
                users['customer2@gym.vn'], packages[1]
            )

            _seed_workout_plan(member1, trainer1, exercises)

        delete_cached_key(SETTING_MAX_WORKOUT_DAYS_CACHE_KEY)
        delete_cached_key(ACTIVE_PACKAGES_CACHE_KEY)
        delete_cached_key(ACTIVE_EXERCISES_CACHE_KEY)

    if not configured_password:
        print(
            '[seed] Chưa đặt SEED_DEFAULT_PASSWORD, dùng mật khẩu dev mặc định.'
        )
    print(
        f'[seed] Hoàn tất seed dữ liệu mẫu. '
        f'Mật khẩu tài khoản mẫu (chỉ dùng dev): {password}'
    )


def main() -> int:
    app = create_app()
    seed_database(app)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
