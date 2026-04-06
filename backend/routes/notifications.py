from flask import Blueprint, jsonify

try:
    from ..app import Notification, db, get_current_user, json_error
    from ..model.notification import notifs_schema, notification_schema
except ImportError:
    from app import Notification, db, get_current_user, json_error
    from model.notification import notifs_schema, notification_schema

notifications_bp = Blueprint("notifications", __name__, url_prefix="/notifications")


@notifications_bp.route("", methods=["GET"])
def list_notifications():
    user = get_current_user()
    notifs = Notification.query.filter_by(user_id=user.id).order_by(Notification.created_at.desc()).all()
    return jsonify(notifs_schema.dump(notifs))


@notifications_bp.route("/<int:notif_id>/read", methods=["PATCH"])
def mark_read(notif_id):
    user = get_current_user()
    notif = Notification.query.filter_by(id=notif_id, user_id=user.id).first()
    if not notif:
        return json_error("Notification not found", 404)
    notif.is_read = True
    db.session.commit()
    return jsonify(notification_schema.dump(notif))


@notifications_bp.route("/<int:notif_id>", methods=["DELETE"])
def delete_notification(notif_id):
    user = get_current_user()
    notif = Notification.query.filter_by(id=notif_id, user_id=user.id).first()
    if not notif:
        return json_error("Notification not found", 404)
    db.session.delete(notif)
    db.session.commit()
    return "", 204
