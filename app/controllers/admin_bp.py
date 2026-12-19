from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import cast

from flask import (
    Blueprint,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.decorators import role_required
from app.extensions import db
from app.models.job_queue import JobQueue
from app.models.notification import Notification
from app.models.package import (
    ACTIVE_SUBSCRIPTION_STATUSES,
    PENDING_ASSIGNMENT_STATUS,
    Invoice,
    Package,
    Subscription,
)
from app.models.setting import MAX_WORKOUT_DAYS_KEY, Setting
from app.models.user import STAFF_ROLES, Trainer, User, UserRoleEnum
from app.models.workout import Exercise, WorkoutDetail
from app.services.async_tasks import (
    process_pending_jobs,
    retry_failed_email_notification,
)
from app.services.trainer_service import manual_assign_trainer

# Keep explicit /admin/... and /api/... routes to match sequence diagrams
admin_bp = Blueprint('admin', __name__)

EMAIL_PATTERN = re.compile(r'[^@\s]+@[^@\s]+\.[^@\s]+')
PHONE_PATTERN = re.compile(r'[0-9+\-\s().]{8,20}')
ALLOWED_GENDERS = ('Nam', 'Nữ', 'Khác')


def _no_store(response):
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    return response


# ── UC-09: Phân công HLV thủ công ──────────────────────────────
@admin_bp.route('/admin/assignments')
@role_required(UserRoleEnum.ADMIN)
def assignments():
    pending_subs = Subscription.get_pending_assignment_list()
    active_stmt = (
        select(Subscription)
        .where(
            Subscription.status.in_(ACTIVE_SUBSCRIPTION_STATUSES),
            Subscription.end_date.is_not(None),
            Subscription.end_date >= date.today(),
        )
        .order_by(Subscription.status.desc(), Subscription.id.desc())
    )
    active_subs = list(db.session.scalars(active_stmt).all())

    trainer_counts = Trainer.get_all_with_active_counts()
    active_trainers = [
        (t, cnt)
        for t, cnt in trainer_counts
        if t.user
        and t.user.status == 'ACTIVE'
        and t.user.role == UserRoleEnum.TRAINER
    ]
    return render_template(
        'admin/assignments.html',
        pending_subs=pending_subs,
        active_subs=active_subs,
        active_trainers=active_trainers,
    )


@admin_bp.route('/admin/assignments/<int:sub_id>', methods=['POST'])
@role_required(UserRoleEnum.ADMIN)
def assign_trainer(sub_id: int):
    trainer_id_raw = request.form.get('trainer_id', '').strip()
    try:
        trainer_id = int(trainer_id_raw)
    except (TypeError, ValueError):
        flash('Vui lòng chọn huấn luyện viên hợp lệ.', 'danger')
        return redirect(url_for('admin.assignments'))

    ok, msg = manual_assign_trainer(sub_id, trainer_id)
    if ok:
        db.session.commit()
        flash(msg, 'success')
    else:
        db.session.rollback()
        flash(msg, 'danger')
    return redirect(url_for('admin.assignments'))


# ── UC-12: Quản lí giá gói tập ─────────────────────────────────
@admin_bp.route('/admin/packages')
@role_required(UserRoleEnum.ADMIN)
def packages():
    all_packages = Package.get_all_packages()
    return render_template('admin/packages.html', packages=all_packages)


@admin_bp.route('/admin/packages/save', methods=['POST'])
@role_required(UserRoleEnum.ADMIN)
def save_package():
    pkg_id_raw = request.form.get('id', '').strip()
    name = request.form.get('name', '').strip()
    duration_raw = request.form.get('duration_months', '').strip()
    price_raw = request.form.get('price', '').strip()
    description = request.form.get('description', '').strip() or None
    is_active = request.form.get('is_active') in ('on', 'true', '1')

    if not name or len(name) > 100:
        flash('Tên gói tập không được để trống và tối đa 100 ký tự.', 'danger')
        return redirect(url_for('admin.packages'))

    try:
        duration_months = int(duration_raw)
        if duration_months <= 0:
            raise ValueError
    except (TypeError, ValueError):
        flash('Thời hạn gói tập phải là số tháng nguyên dương.', 'danger')
        return redirect(url_for('admin.packages'))

    try:
        price = Decimal(price_raw)
        if price <= 0:
            raise InvalidOperation
    except (InvalidOperation, ValueError):
        flash('Giá gói tập phải là số dương.', 'danger')
        return redirect(url_for('admin.packages'))

    if pkg_id_raw:
        try:
            pkg_id = int(pkg_id_raw)
        except ValueError:
            flash('Mã gói tập không hợp lệ.', 'danger')
            return redirect(url_for('admin.packages'))
        updated = Package.update_package(
            pkg_id, name, duration_months, price, description, is_active
        )
        if updated is None:
            flash('Không tìm thấy gói tập cần cập nhật.', 'danger')
            return redirect(url_for('admin.packages'))
        db.session.commit()
        flash(
            f'Đã cập nhật gói tập "{name}". Giá mới chỉ áp dụng cho giao dịch từ thời điểm này (BR-09).',
            'success',
        )
    else:
        Package.create_package(name, duration_months, price, description)
        db.session.commit()
        flash(f'Đã thêm gói tập "{name}".', 'success')

    return redirect(url_for('admin.packages'))


# ── UC-13: Quản lí danh mục bài tập (SSR + JSON API) ───────────
@admin_bp.route('/admin/exercises')
@role_required(UserRoleEnum.ADMIN)
def exercises():
    return render_template(
        'admin/exercises.html', form_data={}, form_error=None
    )


@admin_bp.route('/api/admin/exercises')
@role_required(UserRoleEnum.ADMIN)
def api_exercises():
    items = Exercise.get_all()
    payload = [
        {
            'id': ex.id,
            'name': ex.name,
            'muscleGroup': ex.muscle_group or '',
            'description': ex.description or '',
            'isActive': bool(ex.is_active),
            'isUsed': WorkoutDetail.is_used_in_plans(ex.id),
        }
        for ex in items
    ]
    return _no_store(jsonify({'exercises': payload}))


@admin_bp.route('/admin/exercises/save', methods=['POST'])
@role_required(UserRoleEnum.ADMIN)
def save_exercise():
    ex_id_raw = request.form.get('id', '').strip()
    name = request.form.get('name', '').strip()
    muscle_group = request.form.get('muscle_group', '').strip() or None
    description = request.form.get('description', '').strip() or None
    is_active = request.form.get('is_active') in ('on', 'true', '1')

    form_data = {
        'id': ex_id_raw,
        'name': name,
        'muscle_group': muscle_group or '',
        'description': description or '',
        'is_active': is_active,
    }

    ex_id: int | None = None
    if ex_id_raw:
        try:
            ex_id = int(ex_id_raw)
        except ValueError:
            return (
                render_template(
                    'admin/exercises.html',
                    form_data=form_data,
                    form_error='Mã bài tập không hợp lệ.',
                ),
                400,
            )

    if not name or len(name) > 100:
        return (
            render_template(
                'admin/exercises.html',
                form_data=form_data,
                form_error='Tên bài tập không được để trống và tối đa 100 ký tự.',
            ),
            400,
        )

    if Exercise.exists_by_name(name, exclude_id=ex_id):
        return (
            render_template(
                'admin/exercises.html',
                form_data=form_data,
                form_error='Tên bài tập đã tồn tại trong danh mục.',
            ),
            400,
        )

    try:
        if ex_id is None:
            Exercise.create(name, muscle_group, description)
            db.session.commit()
            flash(f'Đã thêm bài tập "{name}".', 'success')
        else:
            updated = Exercise.update(
                ex_id, name, muscle_group, description, is_active
            )
            if updated is None:
                return (
                    render_template(
                        'admin/exercises.html',
                        form_data=form_data,
                        form_error='Không tìm thấy bài tập cần sửa.',
                    ),
                    404,
                )
            db.session.commit()
            flash(f'Đã cập nhật bài tập "{name}".', 'success')
    except IntegrityError:
        db.session.rollback()
        return (
            render_template(
                'admin/exercises.html',
                form_data=form_data,
                form_error='Tên bài tập bị trùng lặp.',
            ),
            400,
        )

    return redirect(url_for('admin.exercises'))


@admin_bp.route('/admin/exercises/<int:exercise_id>/delete', methods=['POST'])
@role_required(UserRoleEnum.ADMIN)
def delete_exercise(exercise_id: int):
    ex = Exercise.get_by_id(exercise_id)
    if ex is None:
        flash('Không tìm thấy bài tập.', 'danger')
        return redirect(url_for('admin.exercises'))

    try:
        if WorkoutDetail.is_used_in_plans(exercise_id):
            Exercise.deactivate(exercise_id)
            db.session.commit()
            flash(
                f'Bài tập "{ex.name}" đã được dùng trong lịch tập nên đã chuyển sang Ngừng áp dụng (BR-09).',
                'info',
            )
        else:
            Exercise.delete(exercise_id)
            db.session.commit()
            flash(f'Đã xóa hẳn bài tập "{ex.name}".', 'success')
    except IntegrityError:
        db.session.rollback()
        Exercise.deactivate(exercise_id)
        db.session.commit()
        flash(
            f'Bài tập "{ex.name}" đang được tham chiếu nên đã chuyển sang Ngừng áp dụng (BR-09).',
            'info',
        )

    return redirect(url_for('admin.exercises'))


# ── UC-14: Giới hạn ngày tập ───────────────────────────────────
@admin_bp.route('/admin/settings')
@role_required(UserRoleEnum.ADMIN)
def settings():
    max_days = Setting.get_max_workout_days()
    all_settings = Setting.get_all()
    return render_template(
        'admin/settings.html', max_days=max_days, all_settings=all_settings
    )


@admin_bp.route('/admin/settings/save', methods=['POST'])
@role_required(UserRoleEnum.ADMIN)
def save_settings():
    raw_days = request.form.get('max_workout_days', '').strip()
    try:
        max_days = int(raw_days)
        if not (1 <= max_days <= 7):
            raise ValueError
    except (TypeError, ValueError):
        flash('Số ngày tập tối đa phải là số nguyên từ 1 đến 7.', 'danger')
        return redirect(url_for('admin.settings'))

    Setting.set_value(
        MAX_WORKOUT_DAYS_KEY,
        max_days,
        description='Số ngày tập tối đa trong một tuần trên kế hoạch tập luyện (BR-07).',
    )
    db.session.commit()
    flash(
        f'Đã cập nhật giới hạn tối đa {max_days} ngày tập/tuần. Không hồi tố các kế hoạch đã lưu (BR-07).',
        'success',
    )
    return redirect(url_for('admin.settings'))


# ── UC-15 / 15.1 / 15.2 / 15.3: Báo cáo thống kê (BR-10) ───────
def _parse_year(raw_year: str | None) -> int:
    current_year = date.today().year
    if not raw_year:
        return current_year
    try:
        y = int(raw_year)
        if 2000 <= y <= current_year + 5:
            return y
    except (TypeError, ValueError):
        pass
    return current_year


@admin_bp.route('/admin/reports')
@role_required(UserRoleEnum.ADMIN)
def reports_dashboard():
    current_year = date.today().year
    years = list(range(current_year, current_year - 5, -1))
    return render_template(
        'admin/reports_dashboard.html', current_year=current_year, years=years
    )


@admin_bp.route('/admin/reports/revenue')
@role_required(UserRoleEnum.ADMIN)
def revenue_report():
    current_year = date.today().year
    years = list(range(current_year, current_year - 5, -1))
    return render_template(
        'admin/revenue_report.html', current_year=current_year, years=years
    )


@admin_bp.route('/api/reports/revenue')
@role_required(UserRoleEnum.ADMIN)
def api_revenue():
    year = _parse_year(request.args.get('year'))
    try:
        monthly_map = Invoice.get_monthly_revenue(year)
    except SQLAlchemyError:
        db.session.rollback()
        return _no_store(jsonify({'error': 'Lỗi truy vấn dữ liệu'})), 500

    monthly_data = [float(monthly_map.get(m, Decimal(0))) for m in range(1, 13)]
    total_year = sum(monthly_data)
    return _no_store(
        jsonify(
            {
                'year': year,
                'monthlyData': monthly_data,
                'totalYear': total_year,
                'isEmpty': total_year == 0,
            }
        )
    )


@admin_bp.route('/api/reports/overview')
@role_required(UserRoleEnum.ADMIN)
def api_reports_overview():
    year = _parse_year(request.args.get('year'))
    try:
        rev_map = Invoice.get_monthly_revenue(year)
        new_map = Subscription.get_new_members_by_month(year)
        active_members = Subscription.count_active_members()
        pending_assignments = len(Subscription.get_pending_assignment_list())
    except SQLAlchemyError:
        db.session.rollback()
        return _no_store(jsonify({'error': 'Lỗi truy vấn dữ liệu'})), 500

    monthly_revenue = [float(rev_map.get(m, Decimal(0))) for m in range(1, 13)]
    new_members_by_month = [int(new_map.get(m, 0)) for m in range(1, 13)]
    return _no_store(
        jsonify(
            {
                'year': year,
                'monthlyRevenue': monthly_revenue,
                'totalRevenue': sum(monthly_revenue),
                'newMembersByMonth': new_members_by_month,
                'totalNewMembers': sum(new_members_by_month),
                'activeMembers': active_members,
                'pendingAssignments': pending_assignments,
            }
        )
    )


# ── UC-16: Theo dõi & gửi lại email lỗi + chạy hàng đợi ────────
@admin_bp.route('/admin/emails/failed')
@role_required(UserRoleEnum.ADMIN)
def failed_emails():
    emails = Notification.get_failed_emails()
    pending_jobs = list(
        db.session.scalars(
            select(JobQueue)
            .where(JobQueue.status.in_(['PENDING', 'FAILED']))
            .order_by(JobQueue.id.desc())
        ).all()
    )
    return render_template(
        'admin/failed_emails.html', emails=emails, pending_jobs=pending_jobs
    )


@admin_bp.route('/admin/emails/<int:notification_id>/retry', methods=['POST'])
@role_required(UserRoleEnum.ADMIN)
def retry_email(notification_id: int):
    ok, msg = retry_failed_email_notification(notification_id)
    flash(msg, 'success' if ok else 'danger')
    return redirect(url_for('admin.failed_emails'))


@admin_bp.route('/admin/jobs/process', methods=['POST'])
@role_required(UserRoleEnum.ADMIN)
def run_jobs_now():
    stats = process_pending_jobs(limit=50)
    flash(
        f"Đã xử lý {stats['processed']} job (thành công: {stats['succeeded']}, thất bại: {stats['failed']}).",
        'info',
    )
    return redirect(url_for('admin.failed_emails'))


# ── UC-17: Quản lý tài khoản nội bộ nhân viên (BR-11) ──────────
@admin_bp.route('/admin/staff')
@role_required(UserRoleEnum.ADMIN)
def staff():
    staff_list = User.get_staff_list()
    trainer_map = {
        t.user_id: t
        for t in db.session.scalars(select(Trainer)).all()
    }
    return render_template(
        'admin/staff.html',
        staff_list=staff_list,
        staff_roles=STAFF_ROLES,
        trainer_map=trainer_map,
    )


@admin_bp.route('/admin/staff/create', methods=['POST'])
@role_required(UserRoleEnum.ADMIN)
def create_staff():
    full_name = request.form.get('full_name', '').strip()
    email = request.form.get('email', '').strip()
    password = request.form.get('password', '')
    phone = request.form.get('phone', '').strip()
    gender = request.form.get('gender', '').strip()
    birth_year_raw = request.form.get('birth_year', '').strip()
    role_name = request.form.get('role', '').strip().upper()
    specialty = request.form.get('specialty', '').strip() or None
    max_members_raw = request.form.get('max_members', '15').strip()

    if not all([full_name, email, password, phone, gender, birth_year_raw, role_name]):
        flash('Vui lòng nhập đầy đủ thông tin nhân viên.', 'danger')
        return redirect(url_for('admin.staff'))

    if not EMAIL_PATTERN.fullmatch(email) or not PHONE_PATTERN.fullmatch(phone):
        flash('Email hoặc số điện thoại không hợp lệ.', 'danger')
        return redirect(url_for('admin.staff'))

    if gender not in ALLOWED_GENDERS or len(password) < 6:
        flash('Giới tính không hợp lệ hoặc mật khẩu dưới 6 ký tự.', 'danger')
        return redirect(url_for('admin.staff'))

    try:
        role = UserRoleEnum[role_name]
        if role not in STAFF_ROLES:
            raise KeyError
    except KeyError:
        flash('Vai trò nhân viên không hợp lệ.', 'danger')
        return redirect(url_for('admin.staff'))

    try:
        birth_year = int(birth_year_raw)
        if not (1930 <= birth_year <= date.today().year - 16):
            raise ValueError
    except ValueError:
        flash('Năm sinh nhân viên không hợp lệ.', 'danger')
        return redirect(url_for('admin.staff'))

    if User.get_by_email(email):
        flash('Email này đã tồn tại trên hệ thống.', 'danger')
        return redirect(url_for('admin.staff'))

    try:
        max_members = max(1, int(max_members_raw or 15))
    except ValueError:
        max_members = 15

    try:
        new_user = User.create_staff(
            full_name=full_name,
            email=email,
            password=password,
            phone=phone,
            gender=gender,
            birth_year=birth_year,
            role=role,
        )
        if role == UserRoleEnum.TRAINER:
            Trainer.ensure_profile(
                new_user.id, specialty=specialty, max_members=max_members
            )
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash('Email này đã tồn tại trên hệ thống.', 'danger')
        return redirect(url_for('admin.staff'))

    flash(f'Đã tạo tài khoản nhân viên {new_user.full_name} ({role.name}).', 'success')
    return redirect(url_for('admin.staff'))


@admin_bp.route('/admin/staff/<int:user_id>/update', methods=['POST'])
@role_required(UserRoleEnum.ADMIN)
def update_staff(user_id: int):
    actor = cast(User, current_user)
    role_name = request.form.get('role', '').strip().upper()
    status = request.form.get('status', '').strip().upper()
    specialty = request.form.get('specialty', '').strip() or None
    max_members_raw = request.form.get('max_members', '').strip()

    try:
        role = UserRoleEnum[role_name]
        if role not in STAFF_ROLES:
            raise KeyError
    except KeyError:
        flash('Vai trò nhân viên không hợp lệ.', 'danger')
        return redirect(url_for('admin.staff'))

    if status not in ('ACTIVE', 'LOCKED'):
        flash('Trạng thái tài khoản không hợp lệ.', 'danger')
        return redirect(url_for('admin.staff'))

    if user_id == actor.id and (status == 'LOCKED' or role != UserRoleEnum.ADMIN):
        flash(
            'Không thể tự khóa hoặc hạ quyền tài khoản Quản trị viên đang đăng nhập.',
            'warning',
        )
        return redirect(url_for('admin.staff'))

    updated = User.update_staff(user_id, role=role, status=status)
    if updated is None:
        flash('Không tìm thấy tài khoản nhân viên.', 'danger')
        return redirect(url_for('admin.staff'))

    if role == UserRoleEnum.TRAINER:
        try:
            max_members = int(max_members_raw) if max_members_raw else None
            if max_members is not None and max_members <= 0:
                max_members = 15
        except ValueError:
            max_members = None
        Trainer.ensure_profile(
            updated.id, specialty=specialty, max_members=max_members
        )

    db.session.commit()
    flash(
        f'Đã cập nhật tài khoản {updated.full_name} ({role.name}, {status}).',
        'success',
    )
    return redirect(url_for('admin.staff'))
