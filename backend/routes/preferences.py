from flask import Blueprint, request, jsonify

try:
    from ..app import Preference, db, get_current_user, audit, json_error
    from ..model.preferences import pref_schema
except ImportError:
    from app import Preference, db, get_current_user, audit, json_error
    from model.preferences import pref_schema

preferences_bp = Blueprint("preferences", __name__, url_prefix="/preferences")


def _get_or_create_pref(user_id):
    pref = Preference.query.filter_by(user_id=user_id).first()
    if not pref:
        pref = Preference(user_id=user_id)
        db.session.add(pref)
        db.session.flush()
    return pref


@preferences_bp.route("", methods=["GET"])
def get_preferences():
    user = get_current_user()
    pref = _get_or_create_pref(user.id)
    db.session.commit()
    return jsonify(pref_schema.dump(pref))


@preferences_bp.route("", methods=["PUT"])
def update_preferences():
    user = get_current_user()
    pref = _get_or_create_pref(user.id)
    data = request.get_json(silent=True) or {}

    if "default_range_hours" in data:
        try:
            pref.default_range_hours = int(data["default_range_hours"])
        except (TypeError, ValueError):
            return json_error("default_range_hours must be integer", 400)
    if "default_bucket" in data:
        pref.default_bucket = data["default_bucket"]

    audit(user.id, "PREFERENCES_UPDATE")
    db.session.commit()
    return jsonify(pref_schema.dump(pref))
