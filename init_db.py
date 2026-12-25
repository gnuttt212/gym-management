from flask_migrate import upgrade

from app import create_app

app = create_app()

if __name__ == '__main__':
    with app.app_context():
        upgrade()
        print('Đã chạy migration thành công')
