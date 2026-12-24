import os

import redis as redis_lib
from flask import Flask

from .config import config_by_name
from .extensions import csrf, db, login_manager, mail, migrate, sess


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

    from .workers.celery_app import init_celery

    init_celery(app)

    import app.extensions as ext

    if app.config.get('SESSION_TYPE') == 'redis':
        try:
            ext.redis_client = redis_lib.Redis(
                host=app.config['REDIS_HOST'],
                port=app.config['REDIS_PORT'],
                decode_responses=True,
            )
            ext.redis_client.ping()
            app.config['SESSION_REDIS'] = redis_lib.Redis(
                host=app.config['REDIS_HOST'],
                port=app.config['REDIS_PORT'],
            )
        except (redis_lib.ConnectionError, redis_lib.TimeoutError):
            # Không có Redis cục bộ vẫn chạy được bằng session filesystem.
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

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(package_bp)
    app.register_blueprint(counter_bp)
    app.register_blueprint(workout_bp)
    app.register_blueprint(exercise_bp)
    app.register_blueprint(report_bp)
    app.register_blueprint(admin_bp)

    return app
