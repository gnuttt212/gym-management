import os
from urllib.parse import urlsplit

import redis as redis_lib
from flask import Flask, request
from werkzeug.middleware.proxy_fix import ProxyFix

from .config import config_by_name
from .extensions import csrf, db, login_manager, mail, migrate, sess
from .utils import ROLE_LABELS, set_no_store_headers


def _create_redis_client(app: Flask, **kwargs):
    redis_url = (app.config.get('REDIS_URL') or '').strip()
    if redis_url:
        return redis_lib.Redis.from_url(
            redis_url,
            socket_connect_timeout=5,
            **kwargs,
        )
    return redis_lib.Redis(
        host=app.config['REDIS_HOST'],
        port=app.config['REDIS_PORT'],
        socket_connect_timeout=5,
        **kwargs,
    )


def _redis_target(app: Flask) -> str:
    redis_url = (app.config.get('REDIS_URL') or '').strip()
    if not redis_url:
        return f"{app.config['REDIS_HOST']}:{app.config['REDIS_PORT']}"
    parsed = urlsplit(redis_url)
    if not parsed.hostname:
        return 'REDIS_URL'
    return f"{parsed.hostname}:{parsed.port or 6379}"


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

    if app.config.get('TRUST_PROXY_HEADERS'):
        app.wsgi_app = ProxyFix(
            app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1
        )

    from .workers.celery_app import init_celery

    init_celery(app)

    import app.extensions as ext

    if app.config.get('SESSION_TYPE') == 'redis':
        session_redis = _create_redis_client(app)
        try:
            session_redis.ping()
        except (redis_lib.ConnectionError, redis_lib.TimeoutError) as exc:
            raise RuntimeError(
                'Không kết nối được Redis cho session đăng nhập tại '
                f'{_redis_target(app)}.'
            ) from exc
        app.config['SESSION_REDIS'] = session_redis
        ext.redis_client = _create_redis_client(
            app, decode_responses=True
        )
    else:
        ext.redis_client = None

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    mail.init_app(app)
    sess.init_app(app)
    csrf.init_app(app)

    from . import models  # noqa: F401
    from .controllers.admin_bp import admin_bp
    from .controllers.auth_bp import auth_bp
    from .controllers.counter_bp import counter_bp
    from .controllers.exercise_bp import exercise_bp
    from .controllers.main_bp import main_bp
    from .controllers.package_bp import package_bp
    from .controllers.report_bp import report_bp
    from .controllers.workout_bp import workout_bp
    from .errors import register_error_handlers

    register_error_handlers(app)

    app.jinja_env.filters['role_label'] = lambda role: ROLE_LABELS.get(
        getattr(role, 'name', str(role)), str(role)
    )

    @app.after_request
    def _ensure_report_api_no_store(response):
        if request.path.startswith('/api/reports/'):
            set_no_store_headers(response)
        return response

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(package_bp)
    app.register_blueprint(counter_bp)
    app.register_blueprint(workout_bp)
    app.register_blueprint(exercise_bp)
    app.register_blueprint(report_bp)
    app.register_blueprint(admin_bp)

    return app
