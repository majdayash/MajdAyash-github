import os
import shutil
import datetime
from pathlib import Path
from flask import Blueprint, request, jsonify

try:
    from ..db_config import DB_CONFIG
except ImportError:
    from db_config import DB_CONFIG

try:
    from ..app import BackupJob, db, get_current_user, require_admin, json_error, audit
except ImportError:
    from app import BackupJob, db, get_current_user, require_admin, json_error, audit

backup_bp = Blueprint("backup", __name__, url_prefix="/admin")


def _db_file_path():
    if DB_CONFIG.startswith("sqlite:///"):
        return Path(DB_CONFIG.replace("sqlite:///", ""))
    return None


def _backups_dir():
    base = _db_file_path()
    if not base:
        return None
    return base.parent / "backups"


def _require_admin_user():
    user = get_current_user()
    require_admin(user)
    return user


@backup_bp.route("/backup", methods=["POST"])
def create_backup():
    admin = _require_admin_user()
    db_path = _db_file_path()
    backup_dir = _backups_dir()
    if not db_path or not db_path.exists():
        return json_error("Only SQLite backups supported", 400)
    backup_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.datetime.utcnow().strftime("%Y%m%d%H%M%S")
    dest = backup_dir / f"exchange-{timestamp}.db"

    job = BackupJob(filename=str(dest), status="RUNNING")
    db.session.add(job)
    db.session.commit()

    try:
        shutil.copy(db_path, dest)
        job.status = "COMPLETED"
        job.completed_at = datetime.datetime.utcnow()
        audit(admin.id, "BACKUP_CREATE", meta={"path": str(dest)})
        db.session.commit()
    except Exception as exc:
        job.status = "FAILED"
        db.session.commit()
        return json_error(f"Backup failed: {exc}", 500)

    return jsonify({"backup": str(dest), "status": job.status})


@backup_bp.route("/backup/status", methods=["GET"])
def backup_status():
    _require_admin_user()
    backup_dir = _backups_dir()
    if not backup_dir or not backup_dir.exists():
        return jsonify({"backups": []})
    files = sorted([f.name for f in backup_dir.glob("*.db")])
    return jsonify({"backups": files})


@backup_bp.route("/restore", methods=["POST"])
def restore_backup():
    admin = _require_admin_user()
    data = request.get_json(silent=True) or {}
    name = data.get("name")
    backup_dir = _backups_dir()
    db_path = _db_file_path()
    if not name or not backup_dir:
        return json_error("name is required", 400)
    source = backup_dir / name
    if not source.exists():
        return json_error("Backup not found", 404)
    try:
        shutil.copy(source, db_path)
        audit(admin.id, "BACKUP_RESTORE", meta={"source": str(source)})
    except Exception as exc:
        return json_error(f"Restore failed: {exc}", 500)
    return jsonify({"restored_from": str(source), "note": "Restart server for clean connections"})
