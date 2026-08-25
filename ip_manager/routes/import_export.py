import json
import secrets
from pathlib import Path

from flask import Blueprint, current_app, flash, redirect, render_template, request, send_file, url_for

from ..authz import admin_required, current_user, login_required
from ..db import get_db
from ..services.audit import write_audit
from ..services.device_types import active_device_type_names
from ..services.devices import create_device, query_devices
from ..services.rules import IMPORT_HEADERS, allowed_ip, normalize
from ..services.xlsx import read_xlsx, write_xlsx


bp = Blueprint("import_export", __name__)


def _preview_dir():
    path = Path(current_app.instance_path) / "import_previews"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _validate_import(rows):
    db = get_db()
    device_types = active_device_type_names()
    seen_ip = {}
    seen_name = {}
    output = []
    for serial, (excel_row, raw_values) in enumerate(rows, 1):
        values = (raw_values + [""] * len(IMPORT_HEADERS))[:len(IMPORT_HEADERS)]
        data = {
            "ip": normalize(values[0]), "computer_name": normalize(values[1]) or None, "user_name": normalize(values[2]),
            "os": normalize(values[3]), "department": normalize(values[4]), "floor": "", "device_type": normalize(values[5]), "model": normalize(values[6]), "note": normalize(values[7]),
        }
        errors = []
        if not data["ip"]:
            errors.append("IP 為必填欄位")
        elif not allowed_ip(data["ip"]):
            errors.append(f"IP {data['ip']} 不在允許網段內")
        if data["device_type"] not in device_types:
            errors.append(f"設備類型「{data['device_type']}」不是目前啟用中的選項")
        if data["ip"]:
            if data["ip"] in seen_ip:
                errors.append(f"IP 與檔案第 {seen_ip[data['ip']]} 列重複")
            elif db.execute("SELECT id FROM devices WHERE ip = ?", (data["ip"],)).fetchone():
                errors.append(f"IP {data['ip']} 已存在於系統")
            else:
                seen_ip[data["ip"]] = excel_row
        if data["computer_name"]:
            name_key = data["computer_name"].casefold()
            if name_key in seen_name:
                errors.append(f"電腦名稱與檔案第 {seen_name[name_key]} 列重複")
            elif db.execute("SELECT id FROM devices WHERE computer_name = ? COLLATE NOCASE", (data["computer_name"],)).fetchone():
                errors.append(f"電腦名稱 {data['computer_name']} 已存在於系統")
            else:
                seen_name[name_key] = excel_row
        output.append({"serial": serial, "excel_row": excel_row, "data": data, "errors": errors, "valid": not errors})
    return output


@bp.route("/import", methods=("GET", "POST"))
@login_required
def import_devices():
    if request.method == "POST":
        if current_user()["role"] != "admin":
            return render_template("error.html", code=403, title="沒有權限", message="只有管理員可以匯入 Excel。"), 403
        upload = request.files.get("file")
        if upload is None or not upload.filename:
            flash("請選擇 .xlsx 檔案。", "error")
            return redirect(url_for("import_export.import_devices"))
        if not upload.filename.lower().endswith(".xlsx"):
            flash("目前只接受 .xlsx 格式。", "error")
            return redirect(url_for("import_export.import_devices"))
        token = secrets.token_urlsafe(16)
        temp_path = _preview_dir() / f"{token}.xlsx"
        upload.save(temp_path)
        try:
            rows = read_xlsx(temp_path)
            header_row, headers = rows[0]
            if headers != IMPORT_HEADERS:
                raise ValueError(f"欄位標題必須完全符合：{'、'.join(IMPORT_HEADERS)}")
            data_rows = [row for row in rows[1:] if any(normalize(value) for value in row[1])]
            result = _validate_import(data_rows)
            preview_path = _preview_dir() / f"{token}.json"
            preview_path.write_text(json.dumps({"token": token, "filename": upload.filename, "rows": result}, ensure_ascii=False), encoding="utf-8")
            return redirect(url_for("import_export.import_preview", token=token))
        except (ValueError, KeyError, IndexError) as error:
            flash(f"Excel 解析失敗：{error}", "error")
            temp_path.unlink(missing_ok=True)
    return render_template("import_export/import.html", headers=IMPORT_HEADERS)


@bp.route("/import/<token>/preview", methods=("GET", "POST"))
@admin_required
def import_preview(token):
    preview_path = _preview_dir() / f"{token}.json"
    if not preview_path.exists():
        flash("匯入預覽已過期，請重新上傳。", "error")
        return redirect(url_for("import_export.import_devices"))
    payload = json.loads(preview_path.read_text(encoding="utf-8"))
    if request.method == "POST":
        success = 0
        failed = 0
        errors = []
        for item in payload["rows"]:
            if not item["valid"]:
                failed += 1
                errors.append(item)
                continue
            _, validation_errors = create_device(item["data"], actor_label=f"Excel：{payload['filename']}")
            if validation_errors:
                failed += 1
                item["errors"] = validation_errors
                item["valid"] = False
                errors.append(item)
            else:
                success += 1
        write_audit("匯入", payload["filename"], {"success": success, "failed": failed, "total": len(payload["rows"])})
        preview_path.unlink(missing_ok=True)
        return render_template("import_export/import_result.html", filename=payload["filename"], success=success, failed=failed, errors=errors)
    return render_template("import_export/preview.html", payload=payload)


@bp.route("/export/devices.xlsx")
@login_required
def export_devices():
    scope = request.args.get("scope", "all")
    filters = {key: request.args.get(key, "") for key in ("ip", "computer_name", "user_name", "os", "department", "floor", "device_type", "model", "sort", "direction")}
    devices = query_devices(filters if scope == "filtered" else {})
    headers = ["IP", "電腦名稱", "使用人", "作業系統", "單位部門", "樓層", "設備類型", "設備型號", "備註"]
    rows = [[row[field] or "" for field in ("ip", "computer_name", "user_name", "os", "department", "floor", "device_type", "model", "note")] for row in devices]
    write_audit("匯出", "devices.xlsx", {"scope": scope, "count": len(rows), "filters": filters if scope == "filtered" else {}})
    return send_file(write_xlsx(headers, rows), as_attachment=True, download_name="IT設備資料.xlsx", mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
