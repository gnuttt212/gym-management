from contextlib import contextmanager

from app.extensions import db


@contextmanager
def db_transaction():
    """Ranh giới giao dịch: commit khi thành công, rollback và re-raise khi lỗi."""
    try:
        yield
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise


@contextmanager
def db_read_session():
    """Bảo vệ truy vấn đọc: rollback nếu xảy ra lỗi và re-raise."""
    try:
        yield
    except Exception:
        db.session.rollback()
        raise
