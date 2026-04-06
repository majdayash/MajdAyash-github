from flask import Blueprint, request, jsonify, abort

try:
    from ..app import (
        Alert,
        db,
        audit,
        notify,
        get_current_user,
        validate_positive_number,
        json_error,
    )
    from ..model.alert import alerts_schema, alert_schema
except ImportError:
    from app import (
        Alert,
        db,
        audit,
        notify,
        get_current_user,
        validate_positive_number,
        json_error,
    )
    from model.alert import alerts_schema, alert_schema

alerts_bp = Blueprint("alerts", __name__, url_prefix="/alerts")


@alerts_bp.route("", methods=["POST"])
def create_alert():
    user = get_current_user()
    data = request.get_json(silent=True)
    if not data:
        return json_error("Request body must be valid JSON", 400)

    direction = data.get("direction")
    threshold = data.get("threshold")
    if direction not in ("ABOVE", "BELOW"):
        return json_error("direction must be ABOVE|BELOW", 400)
    threshold_val = validate_positive_number(threshold, "threshold")

    alert = Alert(
        user_id=user.id,
        direction=direction,
        threshold=threshold_val,
        active=data.get("active", True),
    )
    db.session.add(alert)
    audit(user.id, "ALERT_CREATE", meta={"alert_id": alert.id})
    db.session.commit()
    return jsonify(alert_schema.dump(alert)), 201


@alerts_bp.route("", methods=["GET"])
def list_alerts():
    user = get_current_user()
    alerts = Alert.query.filter_by(user_id=user.id).all()
    return jsonify(alerts_schema.dump(alerts))


@alerts_bp.route("/<int:alert_id>", methods=["DELETE"])
def delete_alert(alert_id):
    user = get_current_user()
    alert = Alert.query.filter_by(id=alert_id, user_id=user.id).first()
    if not alert:
        return json_error("Alert not found", 404)
    db.session.delete(alert)
    audit(user.id, "ALERT_DELETE", meta={"alert_id": alert.id})
    db.session.commit()
    return "", 204


def trigger_alerts_if_needed(previous_rate: float, new_rate: float):
    """
    Trigger alerts only on threshold crossings to avoid repeated spam.
    Crossing definition:
      - ABOVE: prev < threshold <= new
      - BELOW: prev > threshold >= new
    """
    if new_rate is None:
        return
    matching = Alert.query.filter_by(active=True).all()
    for alert in matching:
        threshold = alert.threshold
        prev = previous_rate
        # If we have no previous rate, require hard pass of threshold to notify once.
        if alert.direction == "ABOVE":
            crossed = (prev is None and new_rate >= threshold) or (
                prev is not None and prev < threshold <= new_rate
            )
            if crossed:
                notify(alert.user_id, "ALERT_TRIGGER", f"Rate crossed above {threshold}")
        elif alert.direction == "BELOW":
            crossed = (prev is None and new_rate <= threshold) or (
                prev is not None and prev > threshold >= new_rate
            )
            if crossed:
                notify(alert.user_id, "ALERT_TRIGGER", f"Rate fell below {threshold}")
