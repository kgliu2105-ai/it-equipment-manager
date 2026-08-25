from functools import wraps

from flask import abort, redirect, session, url_for

from .db import get_db


def current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    return get_db().execute("SELECT * FROM users WHERE id = ? AND is_active = 1", (user_id,)).fetchone()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            return redirect(url_for("auth.login", next=request_path()))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = current_user()
        if user is None:
            return redirect(url_for("auth.login", next=request_path()))
        if user["role"] != "admin":
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def request_path():
    from flask import request
    return request.full_path

