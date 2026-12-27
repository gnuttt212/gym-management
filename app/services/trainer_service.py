"""Dịch vụ phân công huấn luyện viên (tự động và thủ công)."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date

from app.models.package import Subscription
from app.models.user import Trainer, UserRoleEnum
from app.utils.db import db_transaction

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AssignmentResult:
    ok: bool
    message: str
    category: str
    over_capacity: bool = False
    active_count: int = 0
    max_members: int = 0


def manual_assign_trainer(
    subscription_id: int, trainer_id: int
) -> AssignmentResult:
    """Admin chỉ định hoặc điều chuyển HLV cho gói còn hạn (UC-09, BR-05)."""
    with db_transaction():
        subscription = Subscription.get_by_id(
            subscription_id, for_update=True
        )
        if subscription is None:
            return AssignmentResult(
                False, 'Không tìm thấy gói đăng ký.', 'danger'
            )

        if subscription.status not in (
            Subscription.PENDING_ASSIGNMENT,
            Subscription.ACTIVE,
        ):
            return AssignmentResult(
                False,
                'Chỉ có thể phân công HLV cho gói đang chờ phân công hoặc đang hoạt động.',
                'danger',
            )

        if subscription.end_date is None or subscription.end_date < date.today():
            return AssignmentResult(
                False,
                'Gói tập đã hết hạn, không thể phân công huấn luyện viên.',
                'danger',
            )

        trainer = Trainer.get_by_id(trainer_id)
        if (
            trainer is None
            or trainer.user is None
            or trainer.user.role != UserRoleEnum.TRAINER
            or trainer.user.status != 'ACTIVE'
        ):
            return AssignmentResult(
                False,
                'Huấn luyện viên được chọn không hợp lệ hoặc đang bị khóa.',
                'danger',
            )

        member_name = (
            subscription.user.full_name
            if subscription.user
            else f'#{subscription.user_id}'
        )
        trainer_name = trainer.user.full_name

        if (
            subscription.trainer_id == trainer.user_id
            and subscription.status == Subscription.ACTIVE
        ):
            current_count = Trainer.get_active_member_count(trainer.user_id)
            return AssignmentResult(
                True,
                f'Gói tập của {member_name} hiện đã thuộc phụ trách của HLV {trainer_name}.',
                'info',
                over_capacity=current_count > trainer.max_members,
                active_count=current_count,
                max_members=trainer.max_members,
            )

        assigned = Subscription.assign_trainer_and_activate(
            subscription.id, trainer.user_id, only_if_pending=False
        )
        if not assigned:
            return AssignmentResult(
                False, 'Không thể cập nhật phân công cho gói tập này.', 'danger'
            )

        resulting_count = Trainer.get_active_member_count(
            trainer.user_id, for_update=True
        )
        over_capacity = resulting_count > trainer.max_members
        if over_capacity:
            logger.warning(
                'Phân công thủ công vượt sức chứa HLV %s (%s/%s) cho gói tập %s.',
                trainer.user_id,
                resulting_count,
                trainer.max_members,
                subscription.id,
            )
            return AssignmentResult(
                True,
                f'Đã phân công HLV {trainer_name} cho hội viên {member_name}. '
                f'Cảnh báo: HLV này đang vượt sức chứa ({resulting_count}/{trainer.max_members} hội viên).',
                'warning',
                over_capacity=True,
                active_count=resulting_count,
                max_members=trainer.max_members,
            )

        return AssignmentResult(
            True,
            f'Đã phân công HLV {trainer_name} cho hội viên {member_name} '
            f'({resulting_count}/{trainer.max_members} hội viên).',
            'success',
            over_capacity=False,
            active_count=resulting_count,
            max_members=trainer.max_members,
        )
