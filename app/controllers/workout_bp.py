from flask import Blueprint, render_template

workout_bp = Blueprint('workout', __name__, url_prefix='/workout-plans')


@workout_bp.route('/')
def index():
    return (
        render_template(
            'errors/placeholder.html', title='Kế hoạch tập luyện'
        ),
        501,
    )
