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

from app.models.user import User, UserRoleEnum
from app.services.avatar_service import AvatarUploadError, upload_avatar
from app.utils import is_safe_next_url
from app.utils.db import db_transaction
from app.utils.validation import validate_registration

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')

GENERIC_LOGIN_ERROR = 'Email hoặc mật khẩu không chính xác.'
LOCKED_ACCOUNT_ERROR = (
    'Tài khoản của bạn đã bị khóa. Vui lòng liên hệ Quản trị viên.'
)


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

        error, birth_year = validate_registration(
            form_data, password, confirm_password
        )
        if error is None and User.get_by_email(form_data['email']):
            error = (
                'Email này đã được đăng ký. Vui lòng sử dụng email khác.'
            )
        if error is not None:
            flash(error, 'danger')
            return (
                render_template('auth/register.html', form_data=form_data),
                422,
            )

        avatar_url = None
        avatar_file = request.files.get('avatar')
        if (
            avatar_file is not None
            and avatar_file.filename
            and avatar_file.filename.strip()
        ):
            try:
                avatar_url = upload_avatar(avatar_file)
            except AvatarUploadError as exc:
                flash(str(exc), 'danger')
                return (
                    render_template(
                        'auth/register.html', form_data=form_data
                    ),
                    422,
                )

        try:
            with db_transaction():
                User.register_customer(
                    full_name=form_data['full_name'],
                    email=form_data['email'],
                    password=password,
                    phone=form_data['phone'],
                    gender=form_data['gender'],
                    birth_year=birth_year,
                    avatar=avatar_url,
                )
        except IntegrityError:
            flash(
                'Email này đã được đăng ký. Vui lòng sử dụng email khác.',
                'danger',
            )
            return (
                render_template('auth/register.html', form_data=form_data),
                422,
            )

        flash('Đăng ký tài khoản thành công! Vui lòng đăng nhập.', 'success')
        return redirect(url_for('auth.login'))

    return render_template('auth/register.html', form_data={})


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return _redirect_by_role(cast(User, current_user))

    next_url = request.form.get('next') or request.args.get('next', '')

    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        remember = request.form.get('remember', '').lower() in (
            'on',
            'true',
            '1',
        )

        if not email or not password:
            flash('Vui lòng nhập đầy đủ Email và Mật khẩu.', 'danger')
            return render_template(
                'auth/login.html', email=email, next_url=next_url
            )

        user = User.authenticate(email, password)
        if not user:
            flash(GENERIC_LOGIN_ERROR, 'danger')
            return render_template(
                'auth/login.html', email=email, next_url=next_url
            )

        if user.status == 'LOCKED':
            flash(LOCKED_ACCOUNT_ERROR, 'danger')
            return render_template(
                'auth/login.html', email=email, next_url=next_url
            )

        login_user(user, remember=remember)
        flash(f'Chào mừng {user.full_name} quay trở lại!', 'success')

        if is_safe_next_url(next_url):
            return redirect(next_url)
        return _redirect_by_role(user)

    return render_template('auth/login.html', email='', next_url=next_url)


@auth_bp.route('/logout', methods=['POST'])
@login_required
def logout():
    logout_user()
    flash('Bạn đã đăng xuất khỏi hệ thống.', 'info')
    return redirect(url_for('auth.login'))
