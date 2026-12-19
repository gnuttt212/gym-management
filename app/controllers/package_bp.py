from flask import Blueprint, render_template

package_bp = Blueprint('package', __name__, url_prefix='/packages')


@package_bp.route('/')
def index():
    return render_template('errors/placeholder.html', title='Gói tập'), 501
