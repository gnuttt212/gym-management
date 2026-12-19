from flask import Blueprint, jsonify, render_template

from app.models.user import UserRoleEnum
from app.utils import set_no_store_headers
from app.utils.decorators import role_required

report_bp = Blueprint('report', __name__)


@report_bp.route('/admin/reports/revenue')
@role_required(UserRoleEnum.ADMIN)
def revenue():
    return (
        render_template(
            'errors/placeholder.html', title='Báo cáo doanh thu'
        ),
        501,
    )


@report_bp.route('/api/reports/revenue')
@role_required(UserRoleEnum.ADMIN)
def api_revenue():
    response = jsonify({'error': 'Chưa triển khai'})
    response.status_code = 501
    return set_no_store_headers(response)
