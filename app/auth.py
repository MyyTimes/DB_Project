"""Authentication session loader and role-based access decorators (FR-02, NFR-01).

Usage in any blueprint:

    from app.auth import login_required, role_required

    @bp.route("/my-items")
    @login_required
    def my_items():
        # g.user_id, g.role, g.full_name are guaranteed to be set here.
        ...

    @bp.route("/manage")
    @role_required("ADMIN")
    def manage():
        ...

    @bp.route("/teach")
    @role_required("INSTRUCTOR", "ADMIN")
    def teach():
        ...
"""
import functools
from urllib.parse import urlparse

from flask import abort, flash, g, redirect, request, session, url_for

from .database import query

_LOAD_ACTIVE_USER = """
SELECT user_id, full_name, email, phone_number, role, created_at
FROM users
WHERE user_id = %s
  AND is_deleted = FALSE
  AND is_banned = FALSE;
"""


def init_app(app):
    """Register the per-request session user loader."""
    app.before_request(load_logged_in_user)


def load_logged_in_user():
    """Populate g.user_id, g.role, g.full_name (and g.user) from the Flask session cookie."""
    g.user_id = None
    g.role = None
    g.full_name = None
    g.user = None

    if request.endpoint == "static":
        return

    user_id = session.get("user_id")
    if user_id is None:
        return

    user = query(_LOAD_ACTIVE_USER, (user_id,), one=True)
    if user is None:
        # User was deleted, banned, or DB was reset since the cookie was issued.
        session.clear()
        return

    g.user = user
    g.user_id = user["user_id"]
    g.role = user["role"]
    g.full_name = user["full_name"]


def is_safe_next_url(target):
    """Allow only relative in-app paths for post-login redirects."""
    if not target or not target.startswith("/") or target.startswith("//"):
        return False
    parsed = urlparse(target)
    return parsed.scheme == "" and parsed.netloc == ""


def _redirect_to_login():
    flash("Please log in to continue.", "warning")
    if request.method == "GET":
        next_url = request.full_path.rstrip("?")
        if is_safe_next_url(next_url):
            return redirect(url_for("auth.login", next=next_url))
    return redirect(url_for("auth.login"))


def login_required(view):
    """Require an authenticated, non-banned, non-deleted user."""

    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if g.get("user_id") is None:
            return _redirect_to_login()
        return view(*args, **kwargs)

    return wrapped


def role_required(*roles):
    """Require an authenticated user whose role is one of `roles`; otherwise 403."""
    allowed = set(roles)

    def decorator(view):
        @functools.wraps(view)
        def wrapped(*args, **kwargs):
            if g.get("user_id") is None:
                return _redirect_to_login()
            if g.get("role") not in allowed:
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator
