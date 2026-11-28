"""Database initialization script.

Creates all tables defined in SQLAlchemy models and optionally seeds initial data.

Usage:
    python init_db.py          # Create tables only
    python init_db.py --seed   # Create tables and seed initial data
    python init_db.py --drop   # Drop all tables first, then recreate
"""

import sys
from sqlalchemy import inspect
from app import create_app
from app.extensions import db
from seeds.seed import seed


def init_database(drop: bool = False, run_seed: bool = False):
    app = create_app()
    with app.app_context():
        if drop:
            print("Đang xóa tất cả bảng cũ...")
            db.drop_all()
            print("✓ Đã xóa xong.")

        print("Đang tạo các bảng trong cơ sở dữ liệu...")
        db.create_all()

        inspector = inspect(db.engine)
        tables = inspector.get_table_names()
        print(f"✓ Tạo thành công {len(tables)} bảng:")
        for tbl in sorted(tables):
            print(f"   - {tbl}")

        if run_seed:
            print("\nTiến hành thêm dữ liệu mẫu (seed)...")
            seed()


if __name__ == '__main__':
    drop_flag = '--drop' in sys.argv
    seed_flag = '--seed' in sys.argv
    init_database(drop=drop_flag, run_seed=seed_flag)
