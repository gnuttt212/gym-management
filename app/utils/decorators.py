from functools import wraps

from flask import abort, flash, jsonify, redirect, request, url_for
from flask_login import current_user

from app.models.user import UserRoleEnum
from app.utils import relative_request_url


def role_required(*allowed_roles: UserRoleEnum):
    """Kiểm tra đăng nhập, trạng thái ACTIVE và vai trò; trả JSON cho /api/."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            is_api = request.path.startswith('/api/')
            if (
                not current_user.is_authenticated
                or current_user.status != 'ACTIVE'
            ):
                if is_api:
                    return (
                        jsonify(
                            {
                                'error': 'Chưa đăng nhập hoặc phiên đã hết hạn.'
                            }
                        ),
                        401,
                    )
                flash('Vui lòng đăng nhập để tiếp tục.', 'warning')
                return redirect(
                    url_for('auth.login', next=relative_request_url(request))
                )

            if current_user.role not in allowed_roles:
                if is_api:
                    return (
                        jsonify({'error': 'Bạn không có quyền truy cập.'}),
                        403,
                    )
                abort(403)

            return func(*args, **kwargs)

        return wrapper

    return decorator
