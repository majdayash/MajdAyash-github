from flask import Blueprint, request, jsonify

try:
    from ..app import AuditLog, get_current_user, require_admin
    from ..model.audit_log import audits_schema
except ImportError:
    from app import AuditLog, get_current_user, require_admin
    from model.audit_log import audits_schema

logs_bp = Blueprint("logs", __name__)


@logs_bp.route("/logs/me", methods=["GET"])
def my_logs():
    user = get_current_user()
    entries = (
        AuditLog.query.filter_by(user_id=user.id)
        .order_by(AuditLog.created_at.desc())
        .all()
    )
    return jsonify(audits_schema.dump(entries))


@logs_bp.route("/admin/logs", methods=["GET"])
def admin_logs():
    admin = get_current_user()
    require_admin(admin)
    action_filter = request.args.get("action")
    query = AuditLog.query
    if action_filter:
        query = query.filter_by(action=action_filter)
    logs = query.order_by(AuditLog.created_at.desc()).all()
    return jsonify(audits_schema.dump(logs))
