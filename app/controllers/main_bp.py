from typing import cast

from flask import Blueprint, flash, redirect, render_template, url_for
from flask_login import current_user, login_required, logout_user
from sqlalchemy import func, select

from app.extensions import db
from app.models.notification import Notification
from app.models.package import (
    ACTIVE_SUBSCRIPTION_STATUSES,
    PENDING_ASSIGNMENT_STATUS,
    Invoice,
    Subscription,
)
from app.models.user import User, UserRoleEnum
from app.models.workout import WorkoutPlan

main_bp = Blueprint('main', __name__)


@main_bp.route('/')
@login_required
def index():
    user = cast(User, current_user)
    if user.status == 'LOCKED':
        logout_user()
        flash(
            'Tài khoản của bạn đã bị khóa. Vui lòng liên hệ Quản trị viên.',
            'danger',
        )
        return redirect(url_for('auth.login'))

    context: dict = {'user': user}

    if user.role in (UserRoleEnum.CUSTOMER, UserRoleEnum.MEMBER):
        latest_sub = Subscription.get_latest_valid_by_member(user.id)
        active_plan = WorkoutPlan.get_active_by_member(user.id)
        invoice_count = int(
            db.session.execute(
                select(func.count(Invoice.id)).where(Invoice.user_id == user.id)
            ).scalar_one()
            or 0
        )
        context.update(
            latest_sub=latest_sub,
            active_plan=active_plan,
            invoice_count=invoice_count,
        )
    elif user.role == UserRoleEnum.RECEPTIONIST:
        pending_payment_count = int(
            db.session.execute(
                select(func.count(Subscription.id)).where(
                    Subscription.status == 'PENDING_PAYMENT'
                )
            ).scalar_one()
            or 0
        )
        customer_count = int(
            db.session.execute(
                select(func.count(User.id)).where(
                    User.role.in_([UserRoleEnum.CUSTOMER, UserRoleEnum.MEMBER])
                )
            ).scalar_one()
            or 0
        )
        context.update(
            pending_payment_count=pending_payment_count,
            customer_count=customer_count,
        )
    elif user.role == UserRoleEnum.CASHIER:
        pending_payment_count = int(
            db.session.execute(
                select(func.count(Subscription.id)).where(
                    Subscription.status == 'PENDING_PAYMENT'
                )
            ).scalar_one()
            or 0
        )
        paid_invoice_count = int(
            db.session.execute(
                select(func.count(Invoice.id)).where(
                    Invoice.payment_status == 'PAID'
                )
            ).scalar_one()
            or 0
        )
        context.update(
            pending_payment_count=pending_payment_count,
            paid_invoice_count=paid_invoice_count,
        )
    elif user.role == UserRoleEnum.TRAINER:
        from datetime import date

        assigned_count = int(
            db.session.execute(
                select(func.count(func.distinct(Subscription.user_id))).where(
                    Subscription.trainer_id == user.id,
                    Subscription.status.in_(ACTIVE_SUBSCRIPTION_STATUSES),
                    Subscription.end_date.is_not(None),
                    Subscription.end_date >= date.today(),
                )
            ).scalar_one()
            or 0
        )
        context.update(assigned_count=assigned_count)
    elif user.role == UserRoleEnum.ADMIN:
        pending_assign_count = int(
            db.session.execute(
                select(func.count(Subscription.id)).where(
                    Subscription.status == PENDING_ASSIGNMENT_STATUS
                )
            ).scalar_one()
            or 0
        )
        active_members = Subscription.count_active_members()
        failed_email_count = len(Notification.get_failed_emails())
        context.update(
            pending_assign_count=pending_assign_count,
            active_members=active_members,
            failed_email_count=failed_email_count,
        )

    return render_template('dashboard.html', **context)
