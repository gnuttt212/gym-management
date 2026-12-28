import os

from dotenv import load_dotenv

from .utils.redis_url import resolve_celery_broker_url

load_dotenv()


def _require_env(name: str) -> str:
    value = os.environ.get(name)
    if value is None or not value.strip():
        raise RuntimeError(
            f"Thiếu biến môi trường bắt buộc: {name}. "
            "Hãy tạo file .env từ .env.example và cấu hình đầy đủ."
        )
    return value.strip()


class Config:
    """Base configuration loaded from environment variables."""

    SECRET_KEY = _require_env("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = _require_env("DATABASE_URL")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    SESSION_TYPE = "redis"
    SESSION_PERMANENT = True
    SESSION_USE_SIGNER = True
    SESSION_KEY_PREFIX = "gym_session:"
    SESSION_REDIS = None

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("FLASK_ENV") == "production"

    # Không dùng chung secret mặc định nếu đã cấu hình riêng cho cổng thanh toán.
    PAYMENT_SECRET_KEY = (
        os.environ.get("PAYMENT_SECRET_KEY", "").strip() or SECRET_KEY
    )
    STRIPE_SECRET_KEY = os.environ.get("STRIPE_SECRET_KEY", "").strip()
    STRIPE_WEBHOOK_SECRET = os.environ.get("STRIPE_WEBHOOK_SECRET", "").strip()

    MAIL_BACKEND = (
        os.environ.get("MAIL_BACKEND", "").strip().lower() or "console"
    )
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", "587"))
    MAIL_USE_TLS = os.environ.get("MAIL_USE_TLS", "true").lower() == "true"
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME")
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD")
    MAIL_DEFAULT_SENDER = os.environ.get("MAIL_DEFAULT_SENDER")

    REDIS_URL = os.environ.get("REDIS_URL", "").strip()
    REDIS_HOST = os.environ.get("REDIS_HOST", "localhost")
    REDIS_PORT = int(os.environ.get("REDIS_PORT", "6379"))

    CLOUDINARY_CLOUD_NAME = os.environ.get("CLOUDINARY_CLOUD_NAME", "").strip()
    CLOUDINARY_API_KEY = os.environ.get("CLOUDINARY_API_KEY", "").strip()
    CLOUDINARY_API_SECRET = os.environ.get("CLOUDINARY_API_SECRET", "").strip()

    CELERY_BROKER_URL = resolve_celery_broker_url(
        os.environ.get("CELERY_BROKER_URL", ""),
        REDIS_URL,
        REDIS_HOST,
        REDIS_PORT,
    )
    CELERY_TASK_ALWAYS_EAGER = False
    CELERY_TASK_EAGER_PROPAGATES = False

    TRUST_PROXY_HEADERS = False


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False
    PREFERRED_URL_SCHEME = "https"
    TRUST_PROXY_HEADERS = True


class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = (
        os.environ.get("TEST_DATABASE_URL") or _require_env("DATABASE_URL")
    )
    SESSION_TYPE = "filesystem"
    WTF_CSRF_ENABLED = False
    CELERY_TASK_ALWAYS_EAGER = True


config_by_name = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}
