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

    # ── Redis client (graceful fallback if unavailable) ─────────
    import app.extensions as ext
    try:
        ext.redis_client = redis_lib.Redis(
            host=app.config['REDIS_HOST'],
            port=app.config['REDIS_PORT'],
            decode_responses=True,
        )
        ext.redis_client.ping()  # Test connection
        app.config['SESSION_REDIS'] = redis_lib.Redis(
            host=app.config['REDIS_HOST'],
            port=app.config['REDIS_PORT'],
        )
    except (redis_lib.ConnectionError, redis_lib.TimeoutError):
        # Fallback to filesystem session if Redis is not available
        app.logger.warning('Redis not available – falling back to filesystem session.')
        app.config['SESSION_TYPE'] = 'filesystem'
        ext.redis_client = None

    # ── Extensions ───────────────────────────────────────────────
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    mail.init_app(app)
    sess.init_app(app)
    csrf.init_app(app)

    # ── Models (import so Flask-Migrate detects them) ──────────
    from . import models  # noqa: F401

    # ── Blueprints ───────────────────────────────────────────────
    from .controllers.admin_bp import admin_bp
    from .controllers.auth_bp import auth_bp
    from .controllers.counter_bp import counter_bp
    from .controllers.member_bp import member_bp
    from .controllers.trainer_bp import trainer_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(member_bp)
    app.register_blueprint(counter_bp)
    app.register_blueprint(trainer_bp)
    app.register_blueprint(admin_bp)

    return app
