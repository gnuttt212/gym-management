from flask import Blueprint, render_template

from app.models.user import UserRoleEnum
from app.utils.decorators import role_required

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


@admin_bp.route('/')
@role_required(UserRoleEnum.ADMIN)
def index():
    return (
        render_template(
            'errors/placeholder.html', title='Quản trị hệ thống'
        ),
        501,
    )
