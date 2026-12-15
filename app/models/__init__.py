"""SQLAlchemy models package.

Models are imported here so Flask-Migrate can detect them.
"""
from app.models.base import BaseModel
from app.models.user import Trainer, User, UserRoleEnum

__all__ = ['BaseModel', 'Trainer', 'User', 'UserRoleEnum']
