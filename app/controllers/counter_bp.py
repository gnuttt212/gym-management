from flask import Blueprint, render_template

counter_bp = Blueprint('counter', __name__, url_prefix='/counter')


@counter_bp.route('/')
def index():
    return (
        render_template('errors/placeholder.html', title='Quầy giao dịch'),
        501,
    )
