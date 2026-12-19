from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select

from app import create_app
from app.extensions import db
from app.models.package import Invoice, Package, Subscription
from app.models.setting import MAX_WORKOUT_DAYS_KEY, Setting
from app.models.user import Trainer, User, UserRoleEnum
from app.models.workout import Exercise, WorkoutDetail, WorkoutPlan


def _get_or_create_user(
    *,
    full_name: str,
    email: str,
    password: str,
    phone: str,
    gender: str,
    birth_year: int,
    role: UserRoleEnum,
) -> User:
    existing = User.get_by_email(email)
    if existing is not None:
        return existing
    if role == UserRoleEnum.CUSTOMER:
        return User.register_customer(
            full_name=full_name,
            email=email,
            password=password,
            phone=phone,
            gender=gender,
            birth_year=birth_year,
        )
    return User.create_staff(
        full_name=full_name,
        email=email,
        password=password,
        phone=phone,
        gender=gender,
        birth_year=birth_year,
        role=role,
    )


def seed_all() -> None:
    """Seed dữ liệu mẫu idempotent cho môi trường phát triển."""
    db.create_all()

    # 1. Settings
    if Setting.get_value(MAX_WORKOUT_DAYS_KEY) is None:
        Setting.set_value(
            MAX_WORKOUT_DAYS_KEY,
            5,
            description='Số ngày tập tối đa trong một tuần trên kế hoạch tập luyện (BR-07).',
        )

    # 2. Packages (1, 3, 6, 12 tháng)
    package_specs = [
        ('Gói 1 tháng', 1, Decimal('500000.00'), 'Tập tự do + hỗ trợ HLV cơ bản trong 1 tháng.'),
        ('Gói 3 tháng', 3, Decimal('1350000.00'), 'Tiết kiệm 10% so với gói tháng, kèm lịch tập cá nhân.'),
        ('Gói 6 tháng', 6, Decimal('2400000.00'), 'Tiết kiệm 20%, phù hợp mục tiêu thay đổi vóc dáng.'),
        ('Gói 12 tháng', 12, Decimal('4200000.00'), 'Ưu đãi nhất năm, đồng hành xuyên suốt cùng HLV.'),
    ]
    pkg_map: dict[str, Package] = {}
    existing_pkgs = {p.name: p for p in Package.get_all_packages()}
    for name, months, price, desc in package_specs:
        if name in existing_pkgs:
            pkg_map[name] = existing_pkgs[name]
        else:
            pkg_map[name] = Package.create_package(name, months, price, desc)

    # 3. Exercises
    exercise_specs = [
        ('Squat', 'Chân', 'Đứng gánh tạ, giữ lưng thẳng và hạ hông sâu.'),
        ('Bench Press', 'Ngực', 'Nằm đẩy tạ đòn ngang ngực.'),
        ('Deadlift', 'Lưng / Đùi sau', 'Kéo tạ đòn từ sàn giữ lưng trung tính.'),
        ('Pull-up', 'Lưng / Tay trước', 'Hít xà đơn kiểm soát nhịp thở.'),
        ('Overhead Press', 'Vai', 'Đẩy tạ qua đầu tăng sức mạnh vai.'),
        ('Plank', 'Core / Bụng', 'Giữ thân người thẳng trên cẳng tay.'),
        ('Barbell Row', 'Lưng', 'Cúi người chèo tạ đòn về phía bụng.'),
        ('Treadmill Run', 'Cardio', 'Chạy bộ trên máy với tốc độ vừa phải.'),
    ]
    ex_map: dict[str, Exercise] = {}
    existing_exs = {e.name: e for e in Exercise.get_all()}
    for name, muscle, desc in exercise_specs:
        if name in existing_exs:
            ex_map[name] = existing_exs[name]
        else:
            ex_map[name] = Exercise.create(name, muscle, desc)

    # 4. Users & Trainers
    _get_or_create_user(
        full_name='Quản Trị Viên',
        email='admin@gym.local',
        password='Password@123',
        phone='0901000001',
        gender='Nam',
        birth_year=1990,
        role=UserRoleEnum.ADMIN,
    )
    _get_or_create_user(
        full_name='Lê Lễ Tân',
        email='reception@gym.local',
        password='Password@123',
        phone='0901000002',
        gender='Nữ',
        birth_year=1998,
        role=UserRoleEnum.RECEPTIONIST,
    )
    _get_or_create_user(
        full_name='Trần Thu Ngân',
        email='cashier@gym.local',
        password='Password@123',
        phone='0901000003',
        gender='Nữ',
        birth_year=1996,
        role=UserRoleEnum.CASHIER,
    )
    trainer1 = _get_or_create_user(
        full_name='Nguyễn HLV Một',
        email='trainer1@gym.local',
        password='Password@123',
        phone='0901000004',
        gender='Nam',
        birth_year=1993,
        role=UserRoleEnum.TRAINER,
    )
    trainer2 = _get_or_create_user(
        full_name='Phạm HLV Hai',
        email='trainer2@gym.local',
        password='Password@123',
        phone='0901000005',
        gender='Nam',
        birth_year=1994,
        role=UserRoleEnum.TRAINER,
    )
    Trainer.ensure_profile(trainer1.id, specialty='Tăng cơ & Sức mạnh', max_members=15)
    Trainer.ensure_profile(trainer2.id, specialty='Giảm mỡ & Cardio', max_members=15)

    _get_or_create_user(
        full_name='Hoàng Khách Hàng',
        email='customer@gym.local',
        password='Password@123',
        phone='0902000001',
        gender='Nam',
        birth_year=2000,
        role=UserRoleEnum.CUSTOMER,
    )
    member = _get_or_create_user(
        full_name='Đỗ Hội Viên',
        email='member@gym.local',
        password='Password@123',
        phone='0902000002',
        gender='Nữ',
        birth_year=1999,
        role=UserRoleEnum.MEMBER,
    )

    # 5. Sample active subscription + paid invoice + workout plan for demo member
    existing_sub = db.session.scalars(
        select(Subscription).where(Subscription.user_id == member.id)
    ).first()
    if existing_sub is None:
        pkg_3m = pkg_map['Gói 3 tháng']
        sub = Subscription.create_subscription(
            user_id=member.id,
            package_id=pkg_3m.id,
            start_date=date.today(),
            end_date=date.today() + timedelta(days=90),
            status='ACTIVE',
            trainer_id=trainer1.id,
        )
        Invoice.create_invoice(
            user_id=member.id,
            subscription_id=sub.id,
            amount=pkg_3m.price,
            payment_method='CASH',
            payment_status='PAID',
            transaction_ref='SEED-INV-0001',
            gateway_response={'seed': True},
        )

    existing_plan = WorkoutPlan.get_active_by_member(member.id)
    if existing_plan is None:
        plan = WorkoutPlan.create_plan(member.id, trainer1.id)
        WorkoutDetail.bulk_create(
            plan.id,
            [
                {'day_of_week': 'MON', 'exercise_id': ex_map['Bench Press'].id, 'sets': 4, 'reps': 10},
                {'day_of_week': 'MON', 'exercise_id': ex_map['Overhead Press'].id, 'sets': 3, 'reps': 12},
                {'day_of_week': 'WED', 'exercise_id': ex_map['Squat'].id, 'sets': 4, 'reps': 8},
                {'day_of_week': 'WED', 'exercise_id': ex_map['Plank'].id, 'sets': 3, 'reps': 60},
                {'day_of_week': 'FRI', 'exercise_id': ex_map['Deadlift'].id, 'sets': 3, 'reps': 6},
                {'day_of_week': 'FRI', 'exercise_id': ex_map['Pull-up'].id, 'sets': 3, 'reps': 10},
            ],
        )

    db.session.commit()


if __name__ == '__main__':
    app = create_app()
    with app.app_context():
        seed_all()
        print('Seed dữ liệu mẫu thành công.')
