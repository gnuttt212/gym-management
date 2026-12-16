from enum import Enum as RoleEnum

from flask_login import UserMixin
from sqlalchemy import Enum, ForeignKey, Integer, String
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, mapped_column
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db, login_manager
from app.models.base import BaseModel


class UserRoleEnum(RoleEnum):
    ADMIN = 1          # Quản trị viên
    USER = 2           # Khách hàng (chưa mua gói tập)
    MEMBER = 3         # Hội viên (đã kích hoạt gói tập)
    RECEPTIONIST = 4   # Lễ tân
    CASHIER = 5        # Bộ phận thu ngân
    TRAINER = 6        # Huấn luyện viên


class User(UserMixin, BaseModel):
    __tablename__ = 'users'

    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    password: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    gender: Mapped[str] = mapped_column(String(10), nullable=False)      # Nam, Nữ, Khác
    birth_year: Mapped[int] = mapped_column(Integer, nullable=False)
    role: Mapped[UserRoleEnum] = mapped_column(
        Enum(UserRoleEnum), default=UserRoleEnum.USER, nullable=False
    )
    status: Mapped[str] = mapped_column(String(20), default='ACTIVE', nullable=False)  # ACTIVE, LOCKED

    @property
    def is_active(self) -> bool:  # pyright: ignore[reportIncompatibleMethodOverride]
        return self.status != 'LOCKED'

    @classmethod
    def register_customer(
        cls,
        full_name: str,
        email: str,
        password: str,
        phone: str,
        gender: str,
        birth_year: int
    ) -> tuple['User | None', str]:
        normalized_email = email.strip().lower()
        if cls.query.filter_by(email=normalized_email).first():
            return None, 'Email này đã được đăng ký. Vui lòng sử dụng email khác.'

        new_user = cls(
            full_name=full_name.strip(),
            email=normalized_email,
            password=generate_password_hash(password),
            phone=phone.strip(),
            gender=gender,
            birth_year=birth_year,
            role=UserRoleEnum.USER,
            status='ACTIVE'
        )
        db.session.add(new_user)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            return None, 'Email này đã được đăng ký. Vui lòng sử dụng email khác.'
        return new_user, ''

    @classmethod
    def authenticate(cls, email: str, password: str) -> tuple['User | None', str]:
        user = cls.query.filter_by(email=email.strip().lower()).first()
        if not user or not check_password_hash(user.password, password):
            return None, 'Email hoặc mật khẩu không chính xác.'

        if user.status == 'LOCKED':
            return None, 'Tài khoản của bạn đã bị khóa. Vui lòng liên hệ Quản trị viên.'

        return user, ''

    @classmethod
    def activate_member_role(cls, user_id: int) -> bool:
        user = db.session.get(cls, user_id)
        if not user:
            return False
        if user.role == UserRoleEnum.USER:
            user.role = UserRoleEnum.MEMBER
            db.session.commit()
        return True


class Trainer(User):
    __tablename__ = 'trainers'

    id: Mapped[int] = mapped_column(Integer, ForeignKey('users.id'), primary_key=True)
    specialty: Mapped[str | None] = mapped_column(String(100), nullable=True)
    max_members: Mapped[int] = mapped_column(Integer, default=15, nullable=False)


@login_manager.user_loader
def load_user(user_id: str):
    try:
        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None
