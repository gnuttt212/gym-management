from flask import Blueprint, jsonify, render_template

from app.models.user import UserRoleEnum
from app.utils.decorators import role_required

exercise_bp = Blueprint('exercise', __name__)


@exercise_bp.route('/admin/exercises')
@role_required(UserRoleEnum.ADMIN)
def manage_exercises():
    return (
        render_template(
            'errors/placeholder.html', title='Quản lý bài tập'
        ),
        501,
    )


@exercise_bp.route('/api/admin/exercises')
@role_required(UserRoleEnum.ADMIN)
def api_exercises():
    return jsonify({'error': 'Chưa triển khai'}), 501
