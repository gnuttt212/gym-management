"""Receptionist and cashier counter blueprint."""

from flask import Blueprint

counter_bp = Blueprint('counter', __name__, url_prefix='/counter')
