"""Dịch vụ tổng hợp số liệu báo cáo thống kê cho Quản trị viên (UC-15)."""

from __future__ import annotations

from decimal import Decimal

from app.models.package import Invoice, Subscription


def _normalize_currency(value: Decimal | int | float) -> int | float:
    dec = Decimal(str(value))
    return int(dec) if dec == dec.to_integral_value() else float(dec)


def get_revenue_report(year: int) -> dict:
    monthly_map = Invoice.get_monthly_revenue(year)
    monthly_data = [
        _normalize_currency(monthly_map.get(month, Decimal(0)))
        for month in range(1, 13)
    ]
    total_year = _normalize_currency(sum(Decimal(str(v)) for v in monthly_data))
    return {
        'year': year,
        'monthlyData': monthly_data,
        'totalYear': total_year,
        'isEmpty': total_year == 0,
    }


def get_new_members_report(year: int) -> dict:
    monthly_map = Subscription.get_new_members_by_month(year)
    monthly_data = [int(monthly_map.get(month, 0)) for month in range(1, 13)]
    total_year = sum(monthly_data)
    return {
        'year': year,
        'monthlyData': monthly_data,
        'totalYear': total_year,
        'isEmpty': total_year == 0,
    }


def get_active_members_report() -> dict:
    breakdown = Subscription.get_active_members_breakdown()
    return {
        'activeMembers': breakdown['totalActive'],
        'byStatus': breakdown['byStatus'],
        'byPackage': breakdown['byPackage'],
    }


def get_overview_report(year: int) -> dict:
    revenue = get_revenue_report(year)
    new_members = get_new_members_report(year)
    active_members = get_active_members_report()
    pending_assignments = len(Subscription.get_valid_pending_assignment_list())
    return {
        'year': year,
        'monthlyRevenue': revenue['monthlyData'],
        'totalRevenue': revenue['totalYear'],
        'isRevenueEmpty': revenue['isEmpty'],
        'newMembersByMonth': new_members['monthlyData'],
        'totalNewMembers': new_members['totalYear'],
        'isNewMembersEmpty': new_members['isEmpty'],
        'activeMembers': active_members['activeMembers'],
        'activeByStatus': active_members['byStatus'],
        'activeByPackage': active_members['byPackage'],
        'pendingAssignments': pending_assignments,
    }
