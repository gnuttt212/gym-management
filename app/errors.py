from flask import jsonify, render_template, request

from app.extensions import db

ERROR_MESSAGES = {
    400: 'Yêu cầu không hợp lệ.',
    403: 'Bạn không có quyền truy cập.',
    404: 'Không tìm thấy trang.',
    500: 'Đã xảy ra lỗi hệ thống. Vui lòng thử lại sau.',
}


def _error_response(status_code: int):
    message = ERROR_MESSAGES.get(status_code, 'Đã xảy ra lỗi.')
    if request.path.startswith('/api/'):
        return jsonify({'error': message}), status_code
    return (
        render_template(
            'errors/error.html', code=status_code, message=message
        ),
        status_code,
    )


def register_error_handlers(app):
    @app.errorhandler(400)
    def bad_request(error):
        return _error_response(400)

    @app.errorhandler(403)
    def forbidden(error):
        return _error_response(403)

    @app.errorhandler(404)
    def not_found(error):
        return _error_response(404)

    @app.errorhandler(500)
    def internal_server_error(error):
        db.session.rollback()
        app.logger.error('Lỗi hệ thống: %s', error)
        return _error_response(500)
