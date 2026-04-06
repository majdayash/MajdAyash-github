from flask import Blueprint, request, jsonify

try:
    from ..app import (
        User,
        Alert,
        Preference,
        Transaction,
        db,
        audit,
        get_current_user,
        require_admin,
        json_error,
    )
    from ..model.preferences import pref_schema
    from ..model.user import UserSchema
    from ..model.alert import alert_schema
except ImportError:
    from app import (
        User,
        Alert,
        Preference,
        Transaction,
        db,
        audit,
        get_current_user,
        require_admin,
        json_error,
    )
    from model.preferences import pref_schema
    from model.user import UserSchema
    from model.alert import alert_schema

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

user_list_schema = UserSchema(many=True)


def _require_admin_user():
    user = get_current_user()
    require_admin(user)
    return user


@admin_bp.route("/users", methods=["GET"])
def list_users():
    _require_admin_user()
    users = User.query.all()
    return jsonify(user_list_schema.dump(users))


@admin_bp.route("/users/<int:user_id>/status", methods=["PATCH"])
def update_user_status(user_id):
    admin = _require_admin_user()
    data = request.get_json(silent=True) or {}
    status = data.get("status")
    if status not in ("ACTIVE", "SUSPENDED", "BANNED"):
        return json_error("Invalid status", 400)
    user = User.query.get_or_404(user_id)
    user.status = status
    audit(admin.id, "USER_STATUS_UPDATE", meta={"user_id": user_id, "status": status})
    db.session.commit()
    return jsonify({"id": user.id, "status": user.status})


@admin_bp.route("/stats/transactions", methods=["GET"])
def transaction_stats():
    _require_admin_user()
    total = db.session.query(db.func.count(Transaction.id)).scalar()
    sum_usd = db.session.query(db.func.sum(Transaction.usd_amount)).scalar()
    sum_lbp = db.session.query(db.func.sum(Transaction.lbp_amount)).scalar()
    return jsonify(
        {
            "count": total or 0,
            "total_usd": float(sum_usd or 0),
            "total_lbp": float(sum_lbp or 0),
        }
    )


@admin_bp.route("/users/<int:user_id>/preferences", methods=["PUT"])
def update_user_preferences(user_id):
    admin = _require_admin_user()
    pref = Preference.query.filter_by(user_id=user_id).first()
    if not pref:
        pref = Preference(user_id=user_id)
        db.session.add(pref)

    data = request.get_json(silent=True) or {}
    if "default_range_hours" in data:
        try:
            pref.default_range_hours = int(data["default_range_hours"])
        except (TypeError, ValueError):
            return json_error("default_range_hours must be integer", 400)
    if "default_bucket" in data:
        pref.default_bucket = data["default_bucket"]

    audit(admin.id, "ADMIN_PREFERENCES_UPDATE", meta={"user_id": user_id})
    db.session.commit()
    return jsonify(pref_schema.dump(pref))


@admin_bp.route("/users/<int:user_id>/alerts/<int:alert_id>", methods=["DELETE"])
def admin_delete_alert(user_id, alert_id):
    admin = _require_admin_user()
    alert = Alert.query.filter_by(id=alert_id, user_id=user_id).first()
    if not alert:
        return json_error("Alert not found", 404)
    db.session.delete(alert)
    audit(admin.id, "ADMIN_ALERT_DELETE", meta={"user_id": user_id, "alert_id": alert_id})
    db.session.commit()
    return "", 204
