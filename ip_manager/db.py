import ipaddress
import sqlite3
from datetime import datetime

from flask import current_app, g
from werkzeug.security import generate_password_hash


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    display_name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('admin', 'user')),
    is_active INTEGER NOT NULL DEFAULT 1,
    must_change_password INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    last_login_at TEXT
);

CREATE TABLE IF NOT EXISTS devices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ip TEXT NOT NULL UNIQUE,
    computer_name TEXT UNIQUE COLLATE NOCASE,
    user_name TEXT,
    os TEXT,
    department TEXT,
    floor TEXT,
    device_type TEXT NOT NULL,
    model TEXT,
    note TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS device_types (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    is_active INTEGER NOT NULL DEFAULT 1,
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_user_id INTEGER,
    actor_username TEXT NOT NULL,
    action TEXT NOT NULL,
    target TEXT,
    details_json TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (actor_user_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_devices_department ON devices(department);
CREATE INDEX IF NOT EXISTS idx_devices_device_type ON devices(device_type);
CREATE INDEX IF NOT EXISTS idx_device_types_active_order ON device_types(is_active, sort_order, name);
CREATE INDEX IF NOT EXISTS idx_audit_created_at ON audit_logs(created_at DESC);
"""


def ipv4_to_int(value):
    try:
        return int(ipaddress.ip_address(str(value)))
    except ValueError:
        return -1

def now_text():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def get_db():
    if "db" not in g:
        db_path = current_app.config["DATABASE"]
        db_path.parent.mkdir(parents=True, exist_ok=True)
        g.db = sqlite3.connect(db_path)
        g.db.row_factory = sqlite3.Row
        g.db.create_function(
            "IPV4_TO_INT",
            1,
            ipv4_to_int,
            deterministic=True,
        )
        g.db.execute("PRAGMA foreign_keys = ON")
        g.db.execute("PRAGMA journal_mode = WAL")
    return g.db


def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript(SCHEMA)
    from .services.rules import DEFAULT_DEVICE_TYPES

    timestamp = now_text()
    for sort_order, device_type in enumerate(DEFAULT_DEVICE_TYPES, 1):
        db.execute(
            """INSERT OR IGNORE INTO device_types
            (name, is_active, sort_order, created_at, updated_at)
            VALUES (?, 1, ?, ?, ?)""",
            (device_type, sort_order, timestamp, timestamp),
        )
    db.commit()
    admin_username = current_app.config["INITIAL_ADMIN_USERNAME"]
    exists = db.execute("SELECT id FROM users WHERE username = ?", (admin_username,)).fetchone()
    if exists is None:
        db.execute(
            """INSERT INTO users
            (username, password_hash, display_name, role, is_active, must_change_password, created_at)
            VALUES (?, ?, ?, 'admin', 1, 1, ?)""",
            (admin_username, generate_password_hash(current_app.config["INITIAL_ADMIN_PASSWORD"]), admin_username, now_text()),
        )
        db.commit()
