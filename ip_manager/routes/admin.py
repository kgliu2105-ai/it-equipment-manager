import secrets
import string
from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request, send_file, url_for
from werkzeug.security import generate_password_hash

from ..authz import admin_required, current_user
from ..db import get_db, now_text
from ..services.audit import write_audit
from ..services.device_types import create_device_type, delete_device_type, list_device_types, rename_device_type, toggle_device_type
from ..services.xlsx import write_xlsx


bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/accounts", methods=("GET", "POST"))
@admin_required
def accounts():
    db = get_db()
    generated_password = None
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        display_name = request.form.get("display_name", "").strip() or username
        password = request.form.get("password", "")
        role = request.form.get("role", "user")
        errors = []
        if not username or not password:
            errors.append("帳號與密碼不可空白。")
        if len(password) < 8:
            errors.append("密碼至少需要 8 個字元。")
        if role not in ("admin", "user"):
            errors.append("角色不合法。")
        if db.execute("SELECT id FROM users WHERE username = ? COLLATE NOCASE", (username,)).fetchone():
            errors.append("帳號已存在。")
        if errors:
            for error in errors:
                flash(error, "error")
        else:
            db.execute("INSERT INTO users (username, password_hash, display_name, role, created_at) VALUES (?, ?, ?, ?, ?)", (username, generate_password_hash(password), display_name, role, now_text()))
            db.commit()
            write_audit("新增帳號", username, {"role": role})
            flash("帳號已建立。", "success")
    users = db.execute("SELECT * FROM users ORDER BY username COLLATE NOCASE").fetchall()
    return render_template("admin/accounts.html", users=users, generated_password=generated_password)


@bp.route("/accounts/<int:user_id>/toggle", methods=("POST",))
@admin_required
def toggle_account(user_id):
    user = get_db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    actor = current_user()
    if user is None:
        flash("找不到帳號。", "error")
    elif user["id"] == actor["id"]:
        flash("不可停用目前登入中的帳號。", "error")
    elif user["role"] == "admin" and user["is_active"] and get_db().execute("SELECT COUNT(*) AS count FROM users WHERE role='admin' AND is_active=1").fetchone()["count"] <= 1:
        flash("系統至少需要保留一位啟用中的管理員。", "error")
    else:
        new_value = 0 if user["is_active"] else 1
        get_db().execute("UPDATE users SET is_active = ? WHERE id = ?", (new_value, user_id))
        get_db().commit()
        write_audit("帳號狀態", user["username"], {"is_active": bool(new_value)})
        flash("帳號狀態已更新。", "success")
    return redirect(url_for("admin.accounts"))


@bp.route("/accounts/<int:user_id>/reset", methods=("POST",))
@admin_required
def reset_account_password(user_id):
    user = get_db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if user is None:
        flash("找不到帳號。", "error")
    else:
        alphabet = string.ascii_letters + string.digits + "!@#$%"
        temporary = "".join(secrets.choice(alphabet) for _ in range(12))
        get_db().execute("UPDATE users SET password_hash = ?, must_change_password = 1 WHERE id = ?", (generate_password_hash(temporary), user_id))
        get_db().commit()
        write_audit("重設密碼", user["username"], {})
        flash(f"帳號 {user['username']} 的臨時密碼：{temporary}（請交付使用者並要求登入後修改）", "warning")
    return redirect(url_for("admin.accounts"))


@bp.route("/accounts/<int:user_id>/delete", methods=("POST",))
@admin_required
def delete_account(user_id):
    actor = current_user()
    user = get_db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if user is None:
        flash("找不到帳號。", "error")
    elif user["id"] == actor["id"]:
        flash("不可刪除目前登入中的帳號。", "error")
    elif user["role"] == "admin" and get_db().execute("SELECT COUNT(*) AS count FROM users WHERE role='admin' AND is_active=1").fetchone()["count"] <= 1:
        flash("系統至少需要保留一位管理員。", "error")
    else:
        get_db().execute("DELETE FROM users WHERE id = ?", (user_id,))
        get_db().commit()
        write_audit("刪除帳號", user["username"], {})
        flash("帳號已刪除。", "success")
    return redirect(url_for("admin.accounts"))


@bp.route("/device-types", methods=("GET", "POST"))
@admin_required
def device_types():
    if request.method == "POST":
        ok, message, type_id = create_device_type(request.form.get("name", ""))
        if ok:
            write_audit("新增設備類型", str(type_id), {"name": request.form.get("name", "").strip()})
            flash(message, "success")
        else:
            flash(message, "error")
        return redirect(url_for("admin.device_types"))
    return render_template("admin/device_types.html", device_types=list_device_types())


@bp.route("/device-types/<int:type_id>/rename", methods=("POST",))
@admin_required
def rename_device_type_route(type_id):
    new_name = request.form.get("name", "").strip()
    ok, message, affected, current = rename_device_type(type_id, new_name)
    if ok:
        write_audit("修改設備類型", str(type_id), {"before": current["name"], "after": new_name, "updated_devices": affected})
        flash(f"{message}{f' 已同步更新 {affected} 筆設備。' if affected else ''}", "success")
    else:
        flash(message, "error")
    return redirect(url_for("admin.device_types"))


@bp.route("/device-types/<int:type_id>/toggle", methods=("POST",))
@admin_required
def toggle_device_type_route(type_id):
    ok, message, current = toggle_device_type(type_id)
    if ok:
        write_audit("設備類型狀態", str(type_id), {"name": current["name"], "is_active": not bool(current["is_active"])})
        flash(message, "success")
    else:
        flash(message, "error")
    return redirect(url_for("admin.device_types"))


@bp.route("/device-types/<int:type_id>/delete", methods=("POST",))
@admin_required
def delete_device_type_route(type_id):
    ok, message, current = delete_device_type(type_id)
    if ok:
        write_audit("刪除設備類型", str(type_id), {"name": current["name"], "permanent": True})
        flash(message, "success")
    else:
        flash(message, "error")
    return redirect(url_for("admin.device_types"))


@bp.route("/audit")
@admin_required
def audit():
    action = request.args.get("action", "").strip()
    target = request.args.get("target", "").strip()
    clauses = []
    values = []
    if action:
        clauses.append("action = ?")
        values.append(action)
    if target:
        clauses.append("target LIKE ?")
        values.append(f"%{target}%")
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    logs = get_db().execute(f"SELECT * FROM audit_logs {where} ORDER BY created_at DESC, id DESC LIMIT 500", values).fetchall()
    return render_template("admin/audit.html", logs=logs, action=action, target=target)


@bp.route("/audit.xlsx")
@admin_required
def export_audit():
    logs = get_db().execute("SELECT * FROM audit_logs ORDER BY created_at DESC, id DESC").fetchall()
    headers = ["操作時間", "操作帳號", "操作類型", "目標", "變更內容"]
    rows = [[log["created_at"], log["actor_username"], log["action"], log["target"] or "", log["details_json"] or ""] for log in logs]
    write_audit("匯出稽核", "audit.xlsx", {"count": len(rows)})
    return send_file(write_xlsx(headers, rows), as_attachment=True, download_name="IT設備操作日誌.xlsx", mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
