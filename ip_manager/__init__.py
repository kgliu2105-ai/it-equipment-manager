from pathlib import Path

from flask import Flask, flash, redirect, render_template, session, url_for

from config import Config
from .db import close_db, init_db
from .routes.admin import bp as admin_bp
from .routes.auth import bp as auth_bp
from .routes.devices import bp as devices_bp
from .routes.import_export import bp as import_export_bp
from .routes.main import bp as main_bp


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    app.teardown_appcontext(close_db)
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(devices_bp)
    app.register_blueprint(import_export_bp)
    app.register_blueprint(admin_bp)

    with app.app_context():
        init_db()

    @app.context_processor
    def inject_current_user():
        return {"current_user": get_current_user()}

    @app.errorhandler(403)
    def forbidden(_error):
        return render_template("error.html", code=403, title="沒有權限", message="目前帳號沒有執行這項操作的權限。"), 403

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("error.html", code=404, title="找不到頁面", message="請確認網址或從左側導覽重新進入。"), 404

    @app.errorhandler(413)
    def too_large(_error):
        flash("檔案大小不可超過 10 MB。", "error")
        return redirect(url_for("import_export.import_devices")), 413

    return app


def get_current_user():
    from .db import get_db

    user_id = session.get("user_id")
    if not user_id:
        return None
    return get_db().execute("SELECT * FROM users WHERE id = ? AND is_active = 1", (user_id,)).fetchone()

