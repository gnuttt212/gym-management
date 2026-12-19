from __future__ import annotations

from app.extensions import db
from app.models.package import PENDING_ASSIGNMENT_STATUS, Subscription
from app.models.user import Trainer, UserRoleEnum


def find_optimal_trainer(
    trainer_counts: list[tuple[Trainer, int]],
) -> Trainer | None:
    """Chọn HLV đang hoạt động, còn slot và phụ trách ít hội viên nhất (BR-05)."""
    eligible: list[tuple[int, int, Trainer]] = []
    for trainer, active_count in trainer_counts:
        user = trainer.user
        if user is None:
            continue
        if user.status != 'ACTIVE' or user.role != UserRoleEnum.TRAINER:
            continue
        if active_count >= trainer.max_members:
            continue
        eligible.append((active_count, trainer.user_id, trainer))

    if not eligible:
        return None
    eligible.sort(key=lambda item: (item[0], item[1]))
    return eligible[0][2]


def auto_assign_trainer(subscription_id: int) -> Trainer | None:
    """Thực thi UC-08: tự động phân công HLV cho gói tập PENDING_ASSIGNMENT.

    Trả về Trainer nếu gán thành công, None nếu không còn HLV khả dụng hoặc
    subscription không còn ở trạng thái PENDING_ASSIGNMENT (giữ nguyên để Admin gán ở UC-09).
    """
    sub = Subscription.get_by_id(subscription_id, for_update=True)
    if sub is None or sub.status != PENDING_ASSIGNMENT_STATUS:
        return None

    # Nếu hội viên đã có HLV đang gán trên gói hợp lệ trước đó, tái sử dụng HLV đó
    trainer_counts = Trainer.get_all_with_active_counts(for_update=True)
    trainer = find_optimal_trainer(trainer_counts)
    if trainer is None:
        return None

    Subscription.assign_trainer_and_activate(sub.id, trainer.user_id)
    return trainer


def manual_assign_trainer(
    subscription_id: int, trainer_id: int
) -> tuple[bool, str]:
    """Thực thi UC-09: Quản trị viên gán hoặc điều chuyển HLV thủ công."""
    sub = Subscription.get_by_id(subscription_id, for_update=True)
    if sub is None:
        return False, 'Không tìm thấy gói đăng ký.'
    if sub.status not in ('ACTIVE', PENDING_ASSIGNMENT_STATUS):
        return False, 'Chỉ có thể phân công HLV cho gói đang hoạt động hoặc chờ phân công.'

    trainer = Trainer.get_by_id(trainer_id)
    if (
        trainer is None
        or trainer.user is None
        or trainer.user.status != 'ACTIVE'
        or trainer.user.role != UserRoleEnum.TRAINER
    ):
        return False, 'Huấn luyện viên không tồn tại hoặc đang bị khóa.'

    Subscription.assign_trainer_and_activate(sub.id, trainer.user_id)
    db.session.flush()
    return True, f'Đã phân công HLV {trainer.user.full_name} thành công.'
