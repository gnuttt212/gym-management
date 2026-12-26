"""Tự động gán HLV cân bằng tải cho gói tập chờ phân công."""

import logging

from app.models import Subscription, Trainer
from app.utils.db import db_transaction

logger = logging.getLogger(__name__)


def assign_trainer(subscription_id: int) -> dict:
    """Chọn HLV ít tải nhất còn sức chứa và kích hoạt gói tập."""
    with db_transaction():
        subscription = Subscription.get_by_id(
            subscription_id, for_update=True
        )
        if subscription is None:
            return {"status": "not_found"}
        if (
            subscription.status != Subscription.PENDING_ASSIGNMENT
            or subscription.trainer_id is not None
        ):
            return {"status": "skipped"}

        candidates = Trainer.get_all_with_active_counts(for_update=True)
        eligible = [
            (trainer, active_count)
            for trainer, active_count in candidates
            if active_count < trainer.max_members
        ]
        if not eligible:
            logger.warning(
                "Không có HLV còn sức chứa cho gói tập %s", subscription_id
            )
            return {"status": "no_capacity"}

        chosen, _ = min(
            eligible, key=lambda item: (item[1], item[0].user_id)
        )
        assigned = Subscription.assign_trainer_and_activate(
            subscription.id, chosen.user_id, only_if_pending=True
        )
        if not assigned:
            return {"status": "skipped"}
        return {"status": "assigned", "trainer_id": chosen.user_id}
