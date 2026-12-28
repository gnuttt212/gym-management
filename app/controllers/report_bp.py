from __future__ import annotations

from datetime import date

from flask import Blueprint, jsonify, render_template, request
from sqlalchemy.exc import SQLAlchemyError

from app.models.user import UserRoleEnum
from app.services.report_service import (
    get_active_members_report,
    get_new_members_report,
    get_overview_report,
    get_revenue_report,
)
from app.utils import set_no_store_headers
from app.utils.db import db_read_session
from app.utils.decorators import role_required

report_bp = Blueprint('report', __name__)


def _parse_year_param(raw_year: str | None) -> tuple[int | None, str | None]:
    current_year = date.today().year
    if raw_year is None or raw_year.strip() == '':
        return current_year, None
    text = raw_year.strip()
    if not (text.isascii() and text.isdigit()):
        return None, 'Năm thống kê không hợp lệ.'
    year = int(text)
    if not (2000 <= year <= current_year + 5):
        return None, 'Năm thống kê không hợp lệ.'
    return year, None


def _available_years() -> list[int]:
    current_year = date.today().year
    return list(range(current_year, current_year - 5, -1))


def _execute_report_query(loader):
    try:
        with db_read_session():
            payload = loader()
    except SQLAlchemyError:
        return set_no_store_headers(jsonify({'error': 'Lỗi truy vấn dữ liệu.'})), 500
    return set_no_store_headers(jsonify(payload))


@report_bp.route('/admin/reports')
@role_required(UserRoleEnum.ADMIN)
def index():
    current_year = date.today().year
    return render_template(
        'admin/reports.html',
        current_year=current_year,
        years=_available_years(),
    )


@report_bp.route('/admin/reports/revenue')
@role_required(UserRoleEnum.ADMIN)
def revenue():
    current_year = date.today().year
    return render_template(
        'admin/revenue_report.html',
        current_year=current_year,
        years=_available_years(),
    )


@report_bp.route('/api/reports/revenue')
@role_required(UserRoleEnum.ADMIN)
def api_revenue():
    year, err = _parse_year_param(request.args.get('year'))
    if err is not None or year is None:
        return set_no_store_headers(jsonify({'error': err})), 400
    return _execute_report_query(lambda: get_revenue_report(year))


@report_bp.route('/api/reports/new-members')
@role_required(UserRoleEnum.ADMIN)
def api_new_members():
    year, err = _parse_year_param(request.args.get('year'))
    if err is not None or year is None:
        return set_no_store_headers(jsonify({'error': err})), 400
    return _execute_report_query(lambda: get_new_members_report(year))


@report_bp.route('/api/reports/active-members')
@role_required(UserRoleEnum.ADMIN)
def api_active_members():
    return _execute_report_query(get_active_members_report)


@report_bp.route('/api/reports/overview')
@role_required(UserRoleEnum.ADMIN)
def api_overview():
    year, err = _parse_year_param(request.args.get('year'))
    if err is not None or year is None:
        return set_no_store_headers(jsonify({'error': err})), 400
    return _execute_report_query(lambda: get_overview_report(year))
