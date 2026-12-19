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
