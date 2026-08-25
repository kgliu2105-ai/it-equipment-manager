import json

from flask import session

from ..db import get_db, now_text


def write_audits(entries):
    rows = []
    actor_id = session.get("user_id")
    actor_username = session.get("username", "system")
    timestamp = now_text()
    for action, target, details in entries:
        rows.append(
            (
                actor_id,
                actor_username,
                action,
                target,
                json.dumps(details or {}, ensure_ascii=False),
                timestamp,
            )
        )
    if not rows:
        return
    db = get_db()
    db.executemany(
        """INSERT INTO audit_logs
        (actor_user_id, actor_username, action, target, details_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?)""",
        rows,
    )
    db.commit()


def write_audit(action, target=None, details=None):
    write_audits([(action, target, details)])