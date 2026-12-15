from functools import wraps

from flask import abort
from flask_login import current_user, login_required

from app.models.user import UserRoleEnum


def role_required(*allowed_roles: UserRoleEnum):
    """Chặn truy cập nếu tài khoản bị khóa hoặc không thuộc nhóm vai trò cho phép."""
    def decorator(func):
        @wraps(func)
        @login_required
        def wrapper(*args, **kwargs):
            if current_user.status == 'LOCKED' or current_user.role not in allowed_roles:
                abort(403)
            return func(*args, **kwargs)
        return wrapper
    return decorator
