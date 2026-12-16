from typing import cast

from flask import Blueprint, flash, redirect, render_template, url_for
from flask_login import current_user, login_required, logout_user

from app.models.user import User

main_bp = Blueprint('main', __name__)


@main_bp.route('/')
@login_required
def index():
    user = cast(User, current_user)
    if user.status == 'LOCKED':
        logout_user()
        flash('Tài khoản của bạn đã bị khóa. Vui lòng liên hệ Quản trị viên.', 'danger')
        return redirect(url_for('auth.login'))
    return render_template('dashboard.html')
