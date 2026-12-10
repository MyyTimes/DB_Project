from flask import Blueprint

bp = Blueprint("waitlist", __name__)

from . import routes