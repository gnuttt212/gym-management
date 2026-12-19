import re
from datetime import date
from typing import cast

from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models.user import User, UserRoleEnum
from app.utils import is_safe_next_url

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')

EMAIL_PATTERN = re.compile(r'[^@\s]+@[^@\s]+\.[^@\s]+')
PHONE_PATTERN = re.compile(r'[0-9+\-\s().]{8,20}')
ALLOWED_GENDERS = ('Nam', 'Nữ', 'Khác')


def _redirect_by_role(user: User):
    role_routes = {
        UserRoleEnum.ADMIN: 'main.index',
        UserRoleEnum.CUSTOMER: 'main.index',
        UserRoleEnum.MEMBER: 'main.index',
        UserRoleEnum.RECEPTIONIST: 'main.index',
        UserRoleEnum.CASHIER: 'main.index',
        UserRoleEnum.TRAINER: 'main.index',
    }
    return redirect(url_for(role_routes.get(user.role, 'main.index')))


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return _redirect_by_role(cast(User, current_user))

    if request.method == 'POST':
        form_data = {
            'full_name': request.form.get('full_name', '').strip(),
            'email': request.form.get('email', '').strip(),
            'phone': request.form.get('phone', '').strip(),
            'gender': request.form.get('gender', '').strip(),
            'birth_year': request.form.get('birth_year', '').strip(),
        }
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        # Kiểm tra thông tin bắt buộc (BR-01)
        if not all(form_data.values()) or not password:
            flash('Vui lòng điền đầy đủ tất cả thông tin bắt buộc.', 'danger')
            return render_template('auth/register.html', form_data=form_data)

        if len(form_data['full_name']) > 100:
            flash('Họ và tên không được vượt quá 100 ký tự.', 'danger')
            return render_template('auth/register.html', form_data=form_data)

        if len(form_data['email']) > 120 or not EMAIL_PATTERN.fullmatch(form_data['email']):
            flash('Email không hợp lệ.', 'danger')
            return render_template('auth/register.html', form_data=form_data)

        if not PHONE_PATTERN.fullmatch(form_data['phone']):
            flash('Số điện thoại không hợp lệ.', 'danger')
            return render_template('auth/register.html', form_data=form_data)

        if form_data['gender'] not in ALLOWED_GENDERS:
            flash('Giới tính không hợp lệ.', 'danger')
            return render_template('auth/register.html', form_data=form_data)

        if password != confirm_password:
            flash('Mật khẩu xác nhận không khớp.', 'danger')
            return render_template('auth/register.html', form_data=form_data)

        if len(password) < 6:
            flash('Mật khẩu phải có ít nhất 6 ký tự.', 'danger')
            return render_template('auth/register.html', form_data=form_data)

        try:
            birth_year_int = int(form_data['birth_year'])
            current_year = date.today().year
            if not (1930 <= birth_year_int <= current_year - 10):
                raise ValueError
        except ValueError:
            flash('Năm sinh không hợp lệ.', 'danger')
            return render_template('auth/register.html', form_data=form_data)

        if User.get_by_email(form_data['email']):
            flash('Email này đã được đăng ký. Vui lòng sử dụng email khác.', 'danger')
            return render_template('auth/register.html', form_data=form_data)

        try:
            User.register_customer(
                full_name=form_data['full_name'],
                email=form_data['email'],
                password=password,
                phone=form_data['phone'],
                gender=form_data['gender'],
                birth_year=birth_year_int
            )
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash('Email này đã được đăng ký. Vui lòng sử dụng email khác.', 'danger')
            return render_template('auth/register.html', form_data=form_data)

        flash('Đăng ký tài khoản thành công! Vui lòng đăng nhập.', 'success')
        return redirect(url_for('auth.login'))

    return render_template('auth/register.html', form_data={})


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return _redirect_by_role(cast(User, current_user))

    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        remember = request.form.get('remember', '').lower() in ('on', 'true', '1')

        if not email or not password:
            flash('Vui lòng nhập đầy đủ Email và Mật khẩu.', 'danger')
            return render_template('auth/login.html', email=email)

        user = User.authenticate(email, password)
        if not user:
            flash('Email hoặc mật khẩu không chính xác.', 'danger')
            return render_template('auth/login.html', email=email)

        login_user(user, remember=remember)
        flash(f'Chào mừng {user.full_name} quay trở lại!', 'success')

        next_page = request.form.get('next') or request.args.get('next')
        if next_page and is_safe_next_url(next_page):
            return redirect(next_page)
        return _redirect_by_role(user)

    return render_template('auth/login.html', email='')


@auth_bp.route('/logout', methods=['POST'])
@login_required
def logout():
    logout_user()
    flash('Bạn đã đăng xuất khỏi hệ thống.', 'info')
    return redirect(url_for('auth.login'))
