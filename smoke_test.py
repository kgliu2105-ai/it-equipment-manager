import os
import tempfile
from io import BytesIO
from pathlib import Path

os.environ.setdefault("IP_MANAGER_SUBNETS", "192.168.10.0/24,192.168.20.0/24")

from ip_manager import create_app
from ip_manager.db import get_db
from ip_manager.services.xlsx import write_xlsx


def run():
    with tempfile.TemporaryDirectory() as folder:
        app = create_app({
            "TESTING": True,
            "SECRET_KEY": "test-secret",
            "DATABASE": Path(folder) / "test.sqlite3",
            "INITIAL_ADMIN_PASSWORD": "AdminPass123!",
        })
        client = app.test_client()

        assert client.get("/login").status_code == 200
        response = client.post("/login", data={"username": "admin", "password": "AdminPass123!"})
        assert response.status_code == 302 and "/change-password" in response.headers["Location"]
        response = client.post("/change-password", data={"old_password": "AdminPass123!", "new_password": "AdminPass456!", "confirm_password": "AdminPass456!"})
        assert response.status_code == 302
        assert client.get("/").status_code == 200
        types_page = client.get("/admin/device-types")
        assert types_page.status_code == 200
        created_type = client.post("/admin/device-types", data={"name": "防火牆"})
        assert created_type.status_code == 302

        invalid = client.post("/devices/new", data={"ip": "192.168.1.10", "device_type": "電腦"})
        assert invalid.status_code == 200
        with app.app_context():
            assert get_db().execute("SELECT COUNT(*) AS count FROM devices").fetchone()["count"] == 0

        created = client.post("/devices/new", data={"ip": "192.168.20.10", "computer_name": "PC-001", "user_name": "測試使用者甲", "os": "Windows 11", "department": "測試部門", "device_type": "防火牆", "model": "Test PC"})
        assert created.status_code == 302
        renamed = client.post("/admin/device-types/6/rename", data={"name": "網路防火牆"})
        assert renamed.status_code == 302
        with app.app_context():
            assert get_db().execute("SELECT device_type FROM devices WHERE ip = '192.168.20.10'").fetchone()["device_type"] == "網路防火牆"
        assert client.get("/devices?sort=ip&direction=asc").status_code == 200
        export = client.get("/export/devices.xlsx")
        assert export.status_code == 200 and export.data[:2] == b"PK"

        with app.app_context():
            db = get_db()
            db.execute("INSERT INTO users (username,password_hash,display_name,role,is_active,must_change_password,created_at) VALUES ('viewer','hash','查詢人員','user',1,0,'now')")
            db.commit()
        client.post("/logout")
        assert client.post("/login", data={"username": "viewer", "password": "anything"}).status_code == 200
        with app.app_context():
            get_db().execute("UPDATE users SET password_hash = ? WHERE username = 'viewer'", ("scrypt:32768:8:1$test$invalid",))
            get_db().commit()
        client.post("/logout")
        # Use the admin session for the remaining write/import checks.
        client.post("/login", data={"username": "admin", "password": "AdminPass456!"})

        workbook = write_xlsx(["IP", "電腦名稱", "使用人", "作業系統", "單位部門", "設備類型", "設備型號", "備註"], [
            ["192.168.10.11", "PC-002", "測試使用者乙", "Windows 11", "測試部門", "電腦", "Test PC 2", "由 Excel 匯入"],
            ["192.168.20.10", "PC-003", "", "", "", "電腦", "Duplicate IP", "重複測試"],
        ])
        preview = client.post("/import", data={"file": (workbook, "devices.xlsx")}, content_type="multipart/form-data")
        assert preview.status_code == 302
        confirm = client.get(preview.headers["Location"])
        assert confirm.status_code == 200
        imported = client.post(preview.headers["Location"])
        assert imported.status_code == 200
        with app.app_context():
            assert get_db().execute("SELECT COUNT(*) AS count FROM devices").fetchone()["count"] == 2
            imported = get_db().execute("SELECT note FROM devices WHERE ip = '192.168.10.11'").fetchone()
            assert imported["note"] == "由 Excel 匯入"
        assert client.get("/ip-resources?subnet=192.168.10.0/24").status_code == 200
        assert client.get("/ip-resources?subnet=192.168.20.0/24").status_code == 200
        print("SMOKE_TEST_OK")


if __name__ == "__main__":
    run()
