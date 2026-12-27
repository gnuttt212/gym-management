from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.exc import IntegrityError

from app.models.user import STAFF_ROLES, Trainer, User, UserRoleEnum
from app.utils.db import db_transaction


@dataclass(frozen=True)
class StaffActionResult:
    ok: bool
    message: str
    category: str
    user: User | None = None


def create_staff_account(
    *,
    full_name: str,
    email: str,
    password: str,
    phone: str,
    gender: str,
    birth_year: int,
    role: UserRoleEnum,
    specialty: str | None = None,
    max_members: int = 15,
) -> StaffActionResult:
    """Tạo tài khoản nhân viên nội bộ và hồ sơ HLV (nếu vai trò là TRAINER)."""
    if role not in STAFF_ROLES:
        return StaffActionResult(
            False, 'Vai trò nhân viên không hợp lệ.', 'danger'
        )
    if User.get_by_email(email) is not None:
        return StaffActionResult(
            False, 'Email này đã tồn tại trên hệ thống.', 'danger'
        )

    try:
        with db_transaction():
            user = User.create_staff(
                full_name=full_name,
                email=email,
                password=password,
                phone=phone,
                gender=gender,
                birth_year=birth_year,
                role=role,
            )
            if role == UserRoleEnum.TRAINER:
                Trainer.ensure_profile(
                    user.id,
                    specialty=specialty,
                    max_members=max_members,
                    clear_specialty=specialty is None,
                )
    except IntegrityError:
        return StaffActionResult(
            False, 'Email này đã tồn tại trên hệ thống.', 'danger'
        )

    return StaffActionResult(
        True,
        f'Đã tạo tài khoản nhân viên {user.full_name}.',
        'success',
        user=user,
    )


def _check_admin_protection(
    actor_id: int,
    target: User,
    new_role: UserRoleEnum,
    new_status: str,
) -> str | None:
    """Ngăn tự khóa mình, tự hạ quyền và vô hiệu hóa Admin hoạt động cuối cùng."""
    if target.id == actor_id and new_status == 'LOCKED':
        return 'Không thể tự khóa tài khoản Quản trị viên đang đăng nhập.'
    if target.id == actor_id and new_role != UserRoleEnum.ADMIN:
        return 'Không thể tự hạ quyền tài khoản Quản trị viên đang đăng nhập.'

    is_demoting_or_locking_admin = (
        target.role == UserRoleEnum.ADMIN
        and target.status == 'ACTIVE'
        and (new_role != UserRoleEnum.ADMIN or new_status != 'ACTIVE')
    )
    if is_demoting_or_locking_admin and User.count_active_admins() <= 1:
        return 'Không thể khóa hoặc hạ quyền Quản trị viên hoạt động cuối cùng.'
    return None


def update_staff_account(
    *,
    actor_id: int,
    target_user_id: int,
    full_name: str,
    email: str,
    phone: str,
    gender: str,
    birth_year: int,
    role: UserRoleEnum,
    status: str,
    password: str | None = None,
    specialty: str | None = None,
    max_members: int = 15,
) -> StaffActionResult:
    """Cập nhật nhân viên, bảo toàn hồ sơ HLV và các khóa ngoại lịch sử khi đổi vai trò."""
    if role not in STAFF_ROLES:
        return StaffActionResult(
            False, 'Vai trò nhân viên không hợp lệ.', 'danger'
        )
    if status not in ('ACTIVE', 'LOCKED'):
        return StaffActionResult(
            False, 'Trạng thái tài khoản không hợp lệ.', 'danger'
        )

    target = User.get_by_id(target_user_id)
    if target is None or target.role not in STAFF_ROLES:
        return StaffActionResult(
            False, 'Không tìm thấy tài khoản nhân viên.', 'danger'
        )

    if User.exists_by_email(email, exclude_id=target.id):
        return StaffActionResult(
            False, 'Email này đã tồn tại trên hệ thống.', 'danger'
        )

    guard_error = _check_admin_protection(actor_id, target, role, status)
    if guard_error is not None:
        return StaffActionResult(False, guard_error, 'warning', user=target)

    had_trainer_role = target.role == UserRoleEnum.TRAINER
    leaving_active_trainer = had_trainer_role and (
        role != UserRoleEnum.TRAINER or status == 'LOCKED'
    )
    active_assigned_count = (
        Trainer.get_active_member_count(target.id)
        if leaving_active_trainer
        else 0
    )

    try:
        with db_transaction():
            updated = User.update_staff(
                target.id,
                role=role,
                status=status,
                full_name=full_name,
                email=email,
                phone=phone,
                gender=gender,
                birth_year=birth_year,
                password=password,
            )
            if updated is None:
                return StaffActionResult(
                    False, 'Không tìm thấy tài khoản nhân viên.', 'danger'
                )

            if role == UserRoleEnum.TRAINER:
                Trainer.ensure_profile(
                    updated.id,
                    specialty=specialty,
                    max_members=max_members,
                    clear_specialty=specialty is None,
                )
            # Khi chuyển từ TRAINER sang vai trò khác, giữ nguyên bản ghi trainers
            # để bảo toàn khóa ngoại của subscriptions và workout_plans (BR-11).
    except IntegrityError:
        return StaffActionResult(
            False, 'Email này đã tồn tại trên hệ thống.', 'danger'
        )

    msg = f'Đã cập nhật tài khoản nhân viên {updated.full_name}.'
    if active_assigned_count > 0:
        msg += (
            f' Hồ sơ huấn luyện viên và lịch sử được giữ nguyên; lưu ý còn '
            f'{active_assigned_count} hội viên đang có gói còn hạn gắn với HLV này.'
        )
    return StaffActionResult(True, msg, 'success', user=updated)


def toggle_staff_status(
    *, actor_id: int, target_user_id: int
) -> StaffActionResult:
    """Khóa hoặc mở khóa tài khoản nhân viên với các ràng buộc an toàn."""
    target = User.get_by_id(target_user_id)
    if target is None or target.role not in STAFF_ROLES:
        return StaffActionResult(
            False, 'Không tìm thấy tài khoản nhân viên.', 'danger'
        )

    new_status = 'LOCKED' if target.status == 'ACTIVE' else 'ACTIVE'
    guard_error = _check_admin_protection(
        actor_id, target, target.role, new_status
    )
    if guard_error is not None:
        return StaffActionResult(False, guard_error, 'warning', user=target)

    active_assigned_count = (
        Trainer.get_active_member_count(target.id)
        if target.role == UserRoleEnum.TRAINER and new_status == 'LOCKED'
        else 0
    )

    with db_transaction():
        updated = User.update_staff(
            target.id, role=target.role, status=new_status
        )
        if updated is None:
            return StaffActionResult(
                False, 'Không tìm thấy tài khoản nhân viên.', 'danger'
            )

    action_label = 'khóa' if new_status == 'LOCKED' else 'mở khóa'
    msg = f'Đã {action_label} tài khoản {updated.full_name}.'
    if active_assigned_count > 0:
        msg += (
            f' Dữ liệu lịch sử được giữ nguyên; hiện có '
            f'{active_assigned_count} hội viên đang gắn với HLV này.'
        )
    return StaffActionResult(True, msg, 'success', user=updated)
