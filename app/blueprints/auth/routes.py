import bcrypt
from flask import current_app, flash, g, redirect, render_template, request, session, url_for
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from psycopg2 import errors as pgerr

from app.auth import is_safe_next_url, login_required
from app.database import execute, query

from . import bp
from . import queries as q


def _hash_password(plain_password: str) -> str:
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def _validate_basic_email(email: str) -> bool:
    """Quick client-side check matching chk_users_email (email LIKE '%_@_%._%')."""
    if "@" not in email:
        return False
    local, _, domain = email.partition("@")
    if not local or "." not in domain:
        return False
    host, _, tld = domain.rpartition(".")
    return bool(host and tld)


@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.user_id is not None:
        return redirect(url_for("main.index"))

    form, errors = {}, {}

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip()
        phone_number = request.form.get("phone_number", "").strip()
        password = request.form.get("password", "")
        password_confirm = request.form.get("password_confirm", "")

        form = {
            "full_name": full_name,
            "email": email,
            "phone_number": phone_number,
        }

        if not full_name:
            errors["full_name"] = "Full name is required."
        elif len(full_name) > 100:
            errors["full_name"] = "At most 100 characters."

        if not email:
            errors["email"] = "Email address is required."
        elif len(email) > 255:
            errors["email"] = "At most 255 characters."
        elif not _validate_basic_email(email):
            errors["email"] = "Enter a valid email address."

        if phone_number and len(phone_number) > 20:
            errors["phone_number"] = "At most 20 characters."

        if not password:
            errors["password"] = "Password is required."
        elif len(password) < 8:
            errors["password"] = "Password must be at least 8 characters."

        if password != password_confirm:
            errors["password_confirm"] = "Passwords do not match."

        if not errors:
            try:
                user = execute(
                    q.INSERT_USER,
                    {
                        "full_name": full_name,
                        "email": email,
                        "password_hash": _hash_password(password),
                        "phone_number": phone_number or None,
                    },
                )
            except pgerr.UniqueViolation:
                errors["email"] = "An account with this email already exists."
            except pgerr.CheckViolation:
                errors["email"] = "Enter a valid email address."
            else:
                session.clear()
                session["user_id"] = user["user_id"]
                flash(f"Welcome to FaberSQL, {user['full_name']}!", "success")
                return redirect(url_for("main.index"))

    return render_template("auth/register.html", form=form, errors=errors), 400 if errors else 200


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user_id is not None:
        return redirect(url_for("main.index"))

    form, errors = {}, {}
    next_url = request.args.get("next") or request.form.get("next") or ""

    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        form = {"email": email}

        if not email:
            errors["email"] = "Email address is required."
        if not password:
            errors["password"] = "Password is required."

        if not errors:
            user = query(q.GET_USER_FOR_LOGIN, (email,), one=True)
            if user is None or not _verify_password(password, user["password_hash"]):
                errors["email"] = "Invalid email or password."
            elif user["is_banned"]:
                errors["email"] = "This account has been banned. Please contact an administrator."
            else:
                session.clear()
                session["user_id"] = user["user_id"]
                flash(f"Welcome back, {user['full_name']}!", "success")
                if is_safe_next_url(next_url):
                    return redirect(next_url)
                return redirect(url_for("main.index"))

    return (
        render_template("auth/login.html", form=form, errors=errors, next_url=next_url),
        401 if errors and request.method == "POST" else 200,
    )


def _reset_serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="password-reset")


def _make_reset_token(user_row):
    return _reset_serializer().dumps(
        {"uid": user_row["user_id"], "pwh": user_row["password_hash"][-12:]}
    )


def _verify_reset_token(token, max_age=900):
    """Verify signed reset token (15 min TTL, single-use via password_hash suffix)."""
    try:
        payload = _reset_serializer().loads(token, max_age=max_age)
    except (SignatureExpired, BadSignature):
        return None
    uid = payload.get("uid")
    pwh = payload.get("pwh")
    if not uid or not pwh:
        return None
    user = query(q.GET_USER_FOR_RESET, (uid,), one=True)
    if user is None or user["is_banned"]:
        return None
    if user["password_hash"][-12:] != pwh:
        return None
    return user


@bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if g.user_id is not None:
        return redirect(url_for(".profile"))

    form, errors = {}, {}
    reset_url = None
    submitted = False

    if request.method == "POST":
        email = request.form.get("email", "").strip()
        form = {"email": email}
        if not email:
            errors["email"] = "Email address is required."
        elif not _validate_basic_email(email):
            errors["email"] = "Enter a valid email address."
        else:
            submitted = True
            user = query(q.GET_USER_FOR_LOGIN, (email,), one=True)
            if user is not None and not user["is_banned"]:
                token = _make_reset_token(user)
                reset_url = url_for(".reset_password", token=token, _external=True)

    return (
        render_template(
            "auth/forgot_password.html",
            form=form,
            errors=errors,
            submitted=submitted,
            reset_url=reset_url,
        ),
        400 if errors else 200,
    )


@bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    if g.user_id is not None:
        return redirect(url_for(".profile"))

    user = _verify_reset_token(token)
    if user is None:
        flash("This password reset link is invalid or has expired. Please request a new one.", "warning")
        return redirect(url_for(".forgot_password"))

    errors = {}
    if request.method == "POST":
        new_password = request.form.get("new_password", "")
        new_password_confirm = request.form.get("new_password_confirm", "")

        if not new_password:
            errors["new_password"] = "New password is required."
        elif len(new_password) < 8:
            errors["new_password"] = "Password must be at least 8 characters."

        if new_password != new_password_confirm:
            errors["new_password_confirm"] = "Passwords do not match."

        if not errors:
            execute(q.UPDATE_PASSWORD, (_hash_password(new_password), user["user_id"]))
            flash("Your password has been reset. You can now log in.", "success")
            return redirect(url_for(".login"))

    return (
        render_template("auth/reset_password.html", user=user, errors=errors),
        400 if errors else 200,
    )


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("main.index"))


@bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    user = query(q.GET_PROFILE, (g.user_id,), one=True)
    applications = query(q.LIST_USER_APPLICATIONS, (g.user_id,))
    form = {
        "full_name": user["full_name"],
        "email": user["email"],
        "phone_number": user["phone_number"] or "",
    }
    errors = {}

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip()
        phone_number = request.form.get("phone_number", "").strip()
        form = {
            "full_name": full_name,
            "email": email,
            "phone_number": phone_number,
        }

        if not full_name:
            errors["full_name"] = "Full name is required."
        elif len(full_name) > 100:
            errors["full_name"] = "At most 100 characters."

        if not email:
            errors["email"] = "Email address is required."
        elif len(email) > 255:
            errors["email"] = "At most 255 characters."
        elif not _validate_basic_email(email):
            errors["email"] = "Enter a valid email address."

        if phone_number and len(phone_number) > 20:
            errors["phone_number"] = "At most 20 characters."

        if not errors:
            try:
                execute(
                    q.UPDATE_PROFILE,
                    {
                        "user_id": g.user_id,
                        "full_name": full_name,
                        "email": email,
                        "phone_number": phone_number or None,
                    },
                )
            except pgerr.UniqueViolation:
                errors["email"] = "Another active account already uses this email."
            except pgerr.CheckViolation:
                errors["email"] = "Enter a valid email address."
            else:
                flash("Profile updated.", "success")
                return redirect(url_for(".profile"))

    return (
        render_template(
            "auth/profile.html",
            user=user,
            form=form,
            errors=errors,
            pw_errors={},
            applications=applications,
        ),
        400 if errors else 200,
    )


@bp.route("/profile/password", methods=["POST"])
@login_required
def change_password():
    user = query(q.GET_PROFILE, (g.user_id,), one=True)
    applications = query(q.LIST_USER_APPLICATIONS, (g.user_id,))
    current_password = request.form.get("current_password", "")
    new_password = request.form.get("new_password", "")
    new_password_confirm = request.form.get("new_password_confirm", "")

    pw_errors = {}
    pw_row = query(q.GET_PASSWORD_HASH, (g.user_id,), one=True)

    if not current_password or not pw_row or not _verify_password(current_password, pw_row["password_hash"]):
        pw_errors["current_password"] = "Current password is incorrect."

    if not new_password:
        pw_errors["new_password"] = "New password is required."
    elif len(new_password) < 8:
        pw_errors["new_password"] = "Password must be at least 8 characters."

    if new_password != new_password_confirm:
        pw_errors["new_password_confirm"] = "Passwords do not match."

    if not pw_errors:
        execute(q.UPDATE_PASSWORD, (_hash_password(new_password), g.user_id))
        flash("Password updated.", "success")
        return redirect(url_for(".profile"))

    form = {
        "full_name": user["full_name"],
        "email": user["email"],
        "phone_number": user["phone_number"] or "",
    }
    return (
        render_template(
            "auth/profile.html",
            user=user,
            form=form,
            errors={},
            pw_errors=pw_errors,
            applications=applications,
        ),
        400,
    )


@bp.route("/apply-instructor", methods=["GET", "POST"])
@login_required
def apply_instructor():
    if g.role == "INSTRUCTOR":
        flash("You already have an instructor account.", "info")
        return redirect(url_for(".profile"))
    if g.role == "ADMIN":
        flash("Administrator accounts cannot apply as instructors.", "info")
        return redirect(url_for(".profile"))

    applications = query(q.LIST_USER_APPLICATIONS, (g.user_id,))
    has_pending = any(app_row["status"] == "PENDING" for app_row in applications)
    form, errors = {}, {}

    if request.method == "POST":
        background_info = request.form.get("background_info", "").strip()
        form = {"background_info": background_info}

        if not background_info:
            errors["background_info"] = "Please describe your background and teaching experience."
        elif len(background_info) < 10:
            errors["background_info"] = "Please enter at least 10 characters."

        if not errors:
            try:
                execute(q.INSERT_INSTRUCTOR_APPLICATION, (g.user_id, background_info))
            except pgerr.UniqueViolation:
                flash("You already have a pending instructor application.", "warning")
                return redirect(url_for(".apply_instructor"))
            else:
                flash("Your instructor application has been submitted for review.", "success")
                return redirect(url_for(".apply_instructor"))

    return (
        render_template(
            "auth/apply_instructor.html",
            applications=applications,
            has_pending=has_pending,
            form=form,
            errors=errors,
        ),
        400 if errors else 200,
    )


@bp.route("/applications/<int:application_id>/withdraw", methods=["POST"])
@login_required
def withdraw_application(application_id):
    """Withdraw (hard-DELETE) the logged-in user's own PENDING instructor application."""
    deleted = execute(q.WITHDRAW_INSTRUCTOR_APPLICATION, (application_id, g.user_id))
    if deleted is None:
        flash("Pending application not found or already reviewed.", "warning")
    else:
        flash(f"Application #{application_id} withdrawn.", "info")

    next_url = request.form.get("next", "")
    if is_safe_next_url(next_url):
        return redirect(next_url)
    return redirect(url_for(".apply_instructor"))
