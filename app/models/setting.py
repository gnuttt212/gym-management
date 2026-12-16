from __future__ import annotations

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class Setting(db.Model):
    __tablename__ = 'settings'

    setting_key: Mapped[str] = mapped_column(String(50), primary_key=True)
    setting_value: Mapped[str | None] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(String(255))

    @classmethod
    def get_max_workout_days(cls) -> int:
        raise NotImplementedError('Setting.get_max_workout_days is not implemented yet')

    @classmethod
    def update_setting(cls, key: str, value: str) -> bool:
        raise NotImplementedError('Setting.update_setting is not implemented yet')
