from flask import flash, jsonify, redirect, request, url_for
from flask_login import LoginManager
from flask_mail import Mail
from flask_migrate import Migrate
from flask_session import Session
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect

from app.utils import relative_request_url

db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()
login_manager.login_view = 'auth.login'  # pyright: ignore[reportAttributeAccessIssue]
login_manager.login_message = 'Vui lòng đăng nhập để tiếp tục.'
login_manager.login_message_category = 'warning'
mail = Mail()
sess = Session()
csrf = CSRFProtect()

# Redis client – set in create_app()
redis_client = None


@login_manager.unauthorized_handler
def handle_unauthorized():
    if request.path.startswith('/api/'):
        return jsonify({'error': 'Chưa đăng nhập hoặc phiên đã hết hạn.'}), 401
    flash('Vui lòng đăng nhập để tiếp tục.', 'warning')
    return redirect(url_for('auth.login', next=relative_request_url(request)))
