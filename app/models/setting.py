from __future__ import annotations

from ..extensions import db


class Setting(db.Model):
    __tablename__ = 'settings'

    setting_key = db.Column(db.String(50), primary_key=True)
    setting_value = db.Column(db.String(255))
    description = db.Column(db.String(255))

    @classmethod
    def get_max_workout_days(cls) -> int:
        raise NotImplementedError('Setting.get_max_workout_days is not implemented yet')

    @classmethod
    def update_setting(cls, key: str, value: str) -> bool:
        raise NotImplementedError('Setting.update_setting is not implemented yet')
