from ..db import get_db, now_text
from .rules import normalize


def list_device_types(include_inactive=True):
    where = "" if include_inactive else "WHERE is_active = 1"
    return get_db().execute(
        f"""SELECT device_types.*, COUNT(devices.id) AS used_count
        FROM device_types
        LEFT JOIN devices ON devices.device_type = device_types.name
        {where}
        GROUP BY device_types.id
        ORDER BY sort_order, name COLLATE NOCASE"""
    ).fetchall()


def active_device_type_names():
    return [row["name"] for row in list_device_types(include_inactive=False)]


def create_device_type(name):
    name = normalize(name)
    if not name:
        return False, "設備類型不可空白。", None
    db = get_db()
    if db.execute("SELECT id FROM device_types WHERE name = ? COLLATE NOCASE", (name,)).fetchone():
        return False, f"設備類型「{name}」已存在。", None
    next_order = db.execute("SELECT COALESCE(MAX(sort_order), 0) + 1 AS next_order FROM device_types").fetchone()["next_order"]
    timestamp = now_text()
    cursor = db.execute(
        "INSERT INTO device_types (name, is_active, sort_order, created_at, updated_at) VALUES (?, 1, ?, ?, ?)",
        (name, next_order, timestamp, timestamp),
    )
    db.commit()
    return True, "設備類型已新增。", cursor.lastrowid


def rename_device_type(type_id, name):
    name = normalize(name)
    if not name:
        return False, "設備類型不可空白。", 0, None
    db = get_db()
    current = db.execute("SELECT * FROM device_types WHERE id = ?", (type_id,)).fetchone()
    if current is None:
        return False, "找不到設備類型。", 0, None
    duplicate = db.execute(
        "SELECT id FROM device_types WHERE name = ? COLLATE NOCASE AND id <> ?", (name, type_id)
    ).fetchone()
    if duplicate:
        return False, f"設備類型「{name}」已存在。", 0, current
    if current["name"] == name:
        return True, "設備類型未變更。", 0, current

    timestamp = now_text()
    affected = db.execute("SELECT COUNT(*) AS count FROM devices WHERE device_type = ?", (current["name"],)).fetchone()["count"]
    db.execute("UPDATE devices SET device_type = ?, updated_at = ? WHERE device_type = ?", (name, timestamp, current["name"]))
    db.execute("UPDATE device_types SET name = ?, updated_at = ? WHERE id = ?", (name, timestamp, type_id))
    db.commit()
    return True, "設備類型已改名。", affected, current


def toggle_device_type(type_id):
    db = get_db()
    current = db.execute("SELECT * FROM device_types WHERE id = ?", (type_id,)).fetchone()
    if current is None:
        return False, "找不到設備類型。", None
    if current["is_active"]:
        active_count = db.execute("SELECT COUNT(*) AS count FROM device_types WHERE is_active = 1").fetchone()["count"]
        if active_count <= 1:
            return False, "系統至少需要保留一個啟用中的設備類型。", current
    new_value = 0 if current["is_active"] else 1
    db.execute("UPDATE device_types SET is_active = ?, updated_at = ? WHERE id = ?", (new_value, now_text(), type_id))
    db.commit()
    return True, "設備類型狀態已更新。", current


def delete_device_type(type_id):
    db = get_db()
    current = db.execute("SELECT * FROM device_types WHERE id = ?", (type_id,)).fetchone()
    if current is None:
        return False, "找不到設備類型。", None
    used_count = db.execute("SELECT COUNT(*) AS count FROM devices WHERE device_type = ?", (current["name"],)).fetchone()["count"]
    if used_count:
        return False, f"設備類型「{current['name']}」已有 {used_count} 筆設備使用，請改用停用。", current
    db.execute("DELETE FROM device_types WHERE id = ?", (type_id,))
    db.commit()
    return True, "設備類型已永久刪除。", current
