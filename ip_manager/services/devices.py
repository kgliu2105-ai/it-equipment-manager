from ..db import get_db, now_text
from .audit import write_audit, write_audits
from .device_types import active_device_type_names
from .rules import allowed_ip, normalize


PER_PAGE_OPTIONS = (10, 30, 50)


def device_from_form(form):
    return {
        "ip": normalize(form.get("ip")),
        "computer_name": normalize(form.get("computer_name")) or None,
        "user_name": normalize(form.get("user_name")),
        "os": normalize(form.get("os")),
        "department": normalize(form.get("department")),
        "floor": normalize(form.get("floor")),
        "device_type": normalize(form.get("device_type")),
        "model": normalize(form.get("model")),
        "note": normalize(form.get("note")),
    }


def validate_device(data, exclude_id=None):
    db = get_db()
    errors = []
    if not data["ip"]:
        errors.append("IP 為必填欄位。")
    elif not allowed_ip(data["ip"]):
        errors.append("IP 必須是八個指定網段中的 .1 至 .254 位址。")
    if data["device_type"] not in active_device_type_names():
        errors.append("設備類型不是目前啟用中的選項。")
    if data["ip"]:
        row = db.execute("SELECT id FROM devices WHERE ip = ?", (data["ip"],)).fetchone()
        if row and row["id"] != exclude_id:
            errors.append(f"IP {data['ip']} 已被其他設備使用。")
    if data["computer_name"]:
        row = db.execute("SELECT id FROM devices WHERE computer_name = ? COLLATE NOCASE", (data["computer_name"],)).fetchone()
        if row and row["id"] != exclude_id:
            errors.append(f"電腦名稱 {data['computer_name']} 已存在。")
    return errors


def create_device(data, actor_label="手動新增"):
    errors = validate_device(data)
    if errors:
        return None, errors
    db = get_db()
    timestamp = now_text()
    cursor = db.execute(
        """INSERT INTO devices
        (ip, computer_name, user_name, os, department, floor, device_type, model, note, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (data["ip"], data["computer_name"], data["user_name"], data["os"], data["department"], data["floor"], data["device_type"], data["model"], data["note"], timestamp, timestamp),
    )
    db.commit()
    write_audit("新增", data["ip"], {"source": actor_label, "after": data})
    return cursor.lastrowid, []


def update_device(device_id, data):
    errors = validate_device(data, exclude_id=device_id)
    if errors:
        return None, errors
    db = get_db()
    before = db.execute("SELECT * FROM devices WHERE id = ?", (device_id,)).fetchone()
    if before is None:
        return None, ["找不到設備資料。"]
    before_dict = dict(before)
    timestamp = now_text()
    db.execute(
        """UPDATE devices SET ip=?, computer_name=?, user_name=?, os=?, department=?, floor=?, device_type=?, model=?, note=?, updated_at=?
        WHERE id=?""",
        (data["ip"], data["computer_name"], data["user_name"], data["os"], data["department"], data["floor"], data["device_type"], data["model"], data["note"], timestamp, device_id),
    )
    db.commit()
    write_audit("編輯", data["ip"], {"before": before_dict, "after": data})
    return device_id, []


def delete_device(device_id):
    db = get_db()
    row = db.execute("SELECT * FROM devices WHERE id = ?", (device_id,)).fetchone()
    if row is None:
        return False, "找不到設備資料。"
    snapshot = dict(row)
    db.execute("DELETE FROM devices WHERE id = ?", (device_id,))
    write_audit("刪除", row["ip"], {"before": snapshot, "permanent": True})
    return True, "設備已永久刪除。"


def delete_devices(device_ids):
    normalized_ids = []
    seen = set()
    for raw_id in device_ids:
        try:
            device_id = int(raw_id)
        except (TypeError, ValueError):
            continue
        if device_id > 0 and device_id not in seen:
            seen.add(device_id)
            normalized_ids.append(device_id)
    normalized_ids = normalized_ids[:500]
    if not normalized_ids:
        return 0, "請至少選擇一筆設備資料。"

    db = get_db()
    placeholders = ",".join("?" for _ in normalized_ids)
    rows = db.execute(
        f"SELECT * FROM devices WHERE id IN ({placeholders}) ORDER BY IPV4_TO_INT(ip), id",
        normalized_ids,
    ).fetchall()
    if not rows:
        return 0, "選取的設備不存在或已被刪除。"

    db.execute(f"DELETE FROM devices WHERE id IN ({placeholders})", normalized_ids)
    batch_size = len(rows)
    write_audits(
        [
            (
                "批次刪除",
                row["ip"],
                {"before": dict(row), "permanent": True, "batch_size": batch_size},
            )
            for row in rows
        ]
    )
    missing_count = len(normalized_ids) - batch_size
    message = f"已永久刪除 {batch_size} 筆設備。"
    if missing_count:
        message += f"另有 {missing_count} 筆已不存在。"
    return batch_size, message


def _device_query_parts(filters):
    filters = filters or {}
    clauses = []
    values = []
    for field in ("ip", "computer_name", "user_name", "os", "department", "floor", "model"):
        if filters.get(field):
            clauses.append(f"{field} LIKE ?")
            values.append(f"%{filters[field]}%")
    if filters.get("device_type"):
        clauses.append("device_type = ?")
        values.append(filters["device_type"])

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sort_map = {
        "ip": "IPV4_TO_INT(ip)",
        "computer_name": "computer_name COLLATE NOCASE",
        "user_name": "user_name COLLATE NOCASE",
        "os": "os COLLATE NOCASE",
        "department": "department COLLATE NOCASE",
        "floor": "floor COLLATE NOCASE",
        "device_type": "device_type COLLATE NOCASE",
        "model": "model COLLATE NOCASE",
        "updated_at": "updated_at",
    }
    sort = sort_map.get(filters.get("sort"), sort_map["ip"])
    direction = "DESC" if filters.get("direction") == "desc" else "ASC"
    return where, values, f"{sort} {direction}, id ASC"


def query_devices(filters=None):
    where, values, order_by = _device_query_parts(filters)
    return get_db().execute(
        f"SELECT * FROM devices {where} ORDER BY {order_by}",
        values,
    ).fetchall()


def paginate_devices(filters=None, page=1, per_page=10):
    per_page = per_page if per_page in PER_PAGE_OPTIONS else PER_PAGE_OPTIONS[0]
    page = max(int(page or 1), 1)
    where, values, order_by = _device_query_parts(filters)
    db = get_db()
    total = db.execute(f"SELECT COUNT(*) AS count FROM devices {where}", values).fetchone()["count"]
    total_pages = max((total + per_page - 1) // per_page, 1)
    page = min(page, total_pages)
    offset = (page - 1) * per_page
    items = db.execute(
        f"SELECT * FROM devices {where} ORDER BY {order_by} LIMIT ? OFFSET ?",
        [*values, per_page, offset],
    ).fetchall()
    return items, {
        "page": page,
        "per_page": per_page,
        "total": total,
        "total_pages": total_pages,
        "start": offset + 1 if total else 0,
        "end": min(offset + per_page, total),
        "has_previous": page > 1,
        "has_next": page < total_pages,
        "previous_page": page - 1,
        "next_page": page + 1,
    }