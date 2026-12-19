import os

import click
import redis as redis_lib
from flask import Flask, jsonify, render_template, request

from .config import config_by_name
from .extensions import csrf, db, login_manager, mail, migrate, sess
from .utils import (
    DAY_LABEL_MAP,
    PAYMENT_METHOD_LABELS,
    PAYMENT_STATUS_LABELS,
    ROLE_LABELS,
    SUBSCRIPTION_STATUS_LABELS,
    format_vnd,
)


def create_app(config_name: str | None = None) -> Flask:
    """Application factory.

    Args:
        config_name: One of 'development', 'production', 'testing'.
                     Defaults to FLASK_ENV env var or 'development'.
    """
    if config_name is None:
        config_name = os.environ.get('FLASK_ENV', 'development')

    app = Flask(__name__)
    app.config.from_object(config_by_name[config_name])

    # ── Redis client (graceful fallback if unavailable) ─────────
    import app.extensions as ext

    if config_name == 'testing':
        ext.redis_client = None
    else:
        try:
            ext.redis_client = redis_lib.Redis(
                host=app.config['REDIS_HOST'],
                port=app.config['REDIS_PORT'],
                decode_responses=True,
                socket_connect_timeout=1,
                socket_timeout=1,
            )
            ext.redis_client.ping()
            app.config['SESSION_REDIS'] = redis_lib.Redis(
                host=app.config['REDIS_HOST'],
                port=app.config['REDIS_PORT'],
            )
        except (redis_lib.ConnectionError, redis_lib.TimeoutError):
            app.logger.warning(
                'Redis not available – falling back to filesystem session.'
            )
            app.config['SESSION_TYPE'] = 'filesystem'
            ext.redis_client = None

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    mail.init_app(app)
    sess.init_app(app)
    csrf.init_app(app)

    # ── Template filters & globals ──────────────────────────────
    app.jinja_env.filters['vnd'] = format_vnd
    app.jinja_env.filters['role_label'] = lambda role: ROLE_LABELS.get(
        getattr(role, 'name', str(role)), str(role)
    )
    app.jinja_env.filters['sub_status_label'] = (
        lambda st: SUBSCRIPTION_STATUS_LABELS.get(st, st)
    )
    app.jinja_env.filters['pay_status_label'] = (
        lambda st: PAYMENT_STATUS_LABELS.get(st, st)
    )
    app.jinja_env.filters['pay_method_label'] = (
        lambda m: PAYMENT_METHOD_LABELS.get(m, m or 'Không rõ')
    )
    app.jinja_env.filters['day_label'] = lambda d: DAY_LABEL_MAP.get(d, d)

    # ── Blueprints ──────────────────────────────────────────────
    from . import models  # noqa: F401
    from .controllers.admin_bp import admin_bp
    from .controllers.auth_bp import auth_bp
    from .controllers.counter_bp import counter_bp
    from .controllers.main_bp import main_bp
    from .controllers.member_bp import member_bp
    from .controllers.trainer_bp import trainer_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(member_bp)
    app.register_blueprint(counter_bp)
    app.register_blueprint(trainer_bp)
    app.register_blueprint(admin_bp)

    # ── Error handlers ──────────────────────────────────────────
    def _render_error(code: int, title: str, message: str):
        if request.path.startswith('/api/'):
            return jsonify({'error': message}), code
        return (
            render_template(
                'error.html', code=code, title=title, message=message
            ),
            code,
        )

    @app.errorhandler(403)
    def forbidden(_err):
        return _render_error(
            403,
            'Không có quyền truy cập',
            'Bạn không có quyền truy cập chức năng này.',
        )

    @app.errorhandler(404)
    def not_found(_err):
        return _render_error(
            404,
            'Không tìm thấy trang',
            'Đường dẫn bạn yêu cầu không tồn tại hoặc đã bị di chuyển.',
        )

    @app.errorhandler(500)
    def server_error(_err):
        db.session.rollback()
        return _render_error(
            500,
            'Lỗi hệ thống',
            'Đã xảy ra lỗi ngoài ý muốn. Vui lòng thử lại sau.',
        )

    # ── CLI commands ────────────────────────────────────────────
    @app.cli.command('process-jobs')
    @click.option('--limit', default=50, help='Số job tối đa xử lý mỗi lần.')
    def process_jobs_cmd(limit: int):
        """Chạy hàng đợi background job (phân công HLV, gửi email)."""
        from .services.async_tasks import process_pending_jobs

        stats = process_pending_jobs(limit=limit)
        click.echo(
            f"Đã xử lý {stats['processed']} job "
            f"(thành công: {stats['succeeded']}, thất bại: {stats['failed']})."
        )

    @app.cli.command('seed-db')
    def seed_db_cmd():
        """Khởi tạo dữ liệu mẫu idempotent cho môi trường phát triển."""
        from seeds.seed import seed_all

        seed_all()
        click.echo('Đã seed dữ liệu mẫu thành công.')

    return app
