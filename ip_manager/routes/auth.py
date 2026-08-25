from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from ..authz import current_user, login_required
from ..db import get_db, now_text
from ..services.audit import write_audit


bp = Blueprint("auth", __name__)


@bp.route("/login", methods=("GET", "POST"))
def login():
    if current_user() is not None:
        return redirect(url_for("main.dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE username = ? COLLATE NOCASE", (username,)).fetchone()
        if user is None or not user["is_active"] or not check_password_hash(user["password_hash"], password):
            flash("帳號、密碼錯誤或帳號已停用。", "error")
        else:
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            get_db().execute("UPDATE users SET last_login_at = ? WHERE id = ?", (now_text(), user["id"]))
            get_db().commit()
            next_url = request.args.get("next") or url_for("main.dashboard")
            if user["must_change_password"]:
                flash("這是初始密碼，請先修改密碼。", "warning")
                return redirect(url_for("auth.change_password"))
            return redirect(next_url)
    return render_template("auth/login.html")


@bp.route("/logout", methods=("POST",))
@login_required
def logout():
    write_audit("登出", session.get("username"), {})
    session.clear()
    flash("已安全登出。", "success")
    return redirect(url_for("auth.login"))


@bp.route("/change-password", methods=("GET", "POST"))
@login_required
def change_password():
    if request.method == "POST":
        old_password = request.form.get("old_password", "")
        new_password = request.form.get("new_password", "")
        confirm = request.form.get("confirm_password", "")
        user = current_user()
        errors = []
        if not check_password_hash(user["password_hash"], old_password):
            errors.append("目前密碼不正確。")
        if len(new_password) < 8:
            errors.append("新密碼至少需要 8 個字元。")
        if new_password != confirm:
            errors.append("兩次輸入的新密碼不一致。")
        if errors:
            for error in errors:
                flash(error, "error")
        else:
            db = get_db()
            db.execute("UPDATE users SET password_hash = ?, must_change_password = 0 WHERE id = ?", (generate_password_hash(new_password), user["id"]))
            db.commit()
            write_audit("修改密碼", user["username"], {})
            flash("密碼已更新。", "success")
            return redirect(url_for("main.dashboard"))
    return render_template("auth/change_password.html")

