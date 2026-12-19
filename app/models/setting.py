from __future__ import annotations

from sqlalchemy import Column, String, select

from app.extensions import db
from app.models.base import BaseModel

MAX_WORKOUT_DAYS_KEY = 'MAX_WORKOUT_DAYS'
DEFAULT_MAX_WORKOUT_DAYS = 7


class Setting(BaseModel):
    __tablename__ = 'settings'

    setting_key = Column(String(50), nullable=False, unique=True, index=True)
    setting_value = Column(String(255))
    description = Column(String(255))

    @classmethod
    def get_value(
        cls, key: str, default_value: str | None = None
    ) -> str | None:
        stmt = select(cls).where(cls.setting_key == key)
        setting = db.session.execute(stmt).scalar_one_or_none()
        if setting is None or setting.setting_value is None:
            return default_value
        return setting.setting_value

    @classmethod
    def get_max_workout_days(cls) -> int:
        raw_value = cls.get_value(
            MAX_WORKOUT_DAYS_KEY, str(DEFAULT_MAX_WORKOUT_DAYS)
        )
        try:
            return int(raw_value)
        except (TypeError, ValueError):
            return DEFAULT_MAX_WORKOUT_DAYS

    @classmethod
    def get_all(cls) -> list[Setting]:
        stmt = select(cls).order_by(cls.setting_key)
        return list(db.session.scalars(stmt).all())

    @classmethod
    def set_value(
        cls,
        key: str,
        value: str | int | None,
        description: str | None = None,
    ) -> Setting:
        stmt = select(cls).where(cls.setting_key == key)
        setting = db.session.execute(stmt).scalar_one_or_none()
        str_value = None if value is None else str(value)
        if setting is None:
            setting = cls(
                setting_key=key,
                setting_value=str_value,
                description=description,
            )
            db.session.add(setting)
        else:
            setting.setting_value = str_value
            if description is not None:
                setting.description = description
        db.session.flush()
        return setting
