import argparse
import hashlib
import os
import sqlite3
from datetime import datetime
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATABASE = PROJECT_ROOT / "instance" / "ip_manager.sqlite3"
DEFAULT_BACKUP_DIR = Path(os.environ.get("IP_MANAGER_BACKUP_DIR") or PROJECT_ROOT.parent / f"{PROJECT_ROOT.name}_backups")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create_backup(source: Path, destination: Path, keep: int) -> Path:
    if not source.exists():
        raise FileNotFoundError(f"找不到正式資料庫：{source}")
    destination.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target = destination / f"ip_manager_{timestamp}.sqlite3"

    source_db = sqlite3.connect(source, timeout=30)
    target_db = sqlite3.connect(target)
    try:
        source_db.backup(target_db)
        integrity = target_db.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise RuntimeError(f"備份完整性檢查失敗：{integrity}")
    except Exception:
        target_db.close()
        source_db.close()
        target.unlink(missing_ok=True)
        raise
    else:
        target_db.close()
        source_db.close()

    checksum = sha256(target)
    target.with_suffix(target.suffix + ".sha256").write_text(f"{checksum}  {target.name}\n", encoding="utf-8")

    backups = sorted(destination.glob("ip_manager_*.sqlite3"), key=lambda item: item.stat().st_mtime, reverse=True)
    for old_backup in backups[max(keep, 1):]:
        old_backup.unlink(missing_ok=True)
        old_backup.with_suffix(old_backup.suffix + ".sha256").unlink(missing_ok=True)

    return target


def main():
    parser = argparse.ArgumentParser(description="IT 設備管理系統 SQLite 線上備份")
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("--destination", type=Path, default=DEFAULT_BACKUP_DIR)
    parser.add_argument("--keep", type=int, default=14, help="保留最近幾份備份，預設 14")
    args = parser.parse_args()
    target = create_backup(args.database.resolve(), args.destination.resolve(), args.keep)
    print(f"BACKUP_OK {target}")


if __name__ == "__main__":
    main()
