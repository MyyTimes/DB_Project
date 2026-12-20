"""FaberSQL Flask application factory."""
from datetime import datetime, timedelta, timezone

import psycopg2
from flask import Flask, current_app, render_template

from . import auth, database
from .config import Config


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    database.init_app(app)
    auth.init_app(app)
    _register_blueprints(app)
    _register_error_handlers(app)
    _register_template_helpers(app)

    return app


def _register_blueprints(app):
    from .blueprints.main import bp as main_bp

    app.register_blueprint(main_bp)

    # Each member registers their own blueprint here, e.g.:
    from .blueprints.auth import bp as auth_bp                 # Ömer
    app.register_blueprint(auth_bp, url_prefix="/auth")
    from .blueprints.admin import bp as admin_bp               # Ömer
    app.register_blueprint(admin_bp, url_prefix="/admin")
    from .blueprints.instructors import bp as instructors_bp     # Muhammed Yusuf
    app.register_blueprint(instructors_bp, url_prefix="/instructors")
    from .blueprints.locations import bp as locations_bp         # Muhammed Yusuf
    app.register_blueprint(locations_bp, url_prefix="/locations")
    from .blueprints.sessions import bp as sessions_bp           # Muhammed Yusuf
    app.register_blueprint(sessions_bp, url_prefix="/sessions")
    from .blueprints.workshops import bp as workshops_bp       # Eren O.
    app.register_blueprint(workshops_bp, url_prefix="/workshops")
    from .blueprints.coupons import bp as coupons_bp           # Eren O.
    app.register_blueprint(coupons_bp, url_prefix="/coupons")
    from .blueprints.reports import bp as reports_bp           # Eren O.
    app.register_blueprint(reports_bp, url_prefix="/reports")
    from .blueprints.categories import bp as categories_bp     # Eray
    app.register_blueprint(categories_bp, url_prefix="/categories")
    from .blueprints.search import bp as search_bp             # Eray
    app.register_blueprint(search_bp, url_prefix="/search")
    from .blueprints.waitlist import bp as waitlist_bp         # Eray
    app.register_blueprint(waitlist_bp, url_prefix="/waitlist")
    from .blueprints.reviews import bp as reviews_bp           # Eray
    app.register_blueprint(reviews_bp, url_prefix="/reviews")
    from .blueprints.bookings import bp as bookings_bp         # Eren K.
    app.register_blueprint(bookings_bp, url_prefix="/bookings")

def _register_error_handlers(app):
    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(psycopg2.OperationalError)
    def database_unavailable(error):
        current_app.logger.exception("Database connection failed")
        return render_template("errors/500.html", db_down=True), 503

    @app.errorhandler(500)
    def server_error(error):
        return render_template("errors/500.html"), 500


TURKEY = timezone(timedelta(hours=3))  # Turkey has stayed on UTC+3 all year since 2016


def _register_template_helpers(app):
    @app.template_filter("local_dt")
    def local_dt(value, fmt="%d.%m.%Y %H:%M"):
        """Show a timestamp in Turkey time: {{ m.start_time|local_dt }} -> 24.12.2026 13:00.

        A timestamptz value from psycopg2 is converted from UTC; a naive value is
        already local (e.g. "... AT TIME ZONE 'Europe/Istanbul'") and is left as it is.
        """
        if value is None:
            return ""
        if getattr(value, "tzinfo", None) is not None:
            value = value.astimezone(TURKEY)
        return value.strftime(fmt)

    @app.context_processor
    def inject_helpers():
        return {
            # Lets templates show a link only once its blueprint exists:
            # {% if has_endpoint('workshops.list_workshops') %} ... {% endif %}
            "has_endpoint": lambda name: name in app.view_functions,
            "current_year": datetime.now(timezone.utc).year,
        }
