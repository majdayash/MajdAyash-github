import datetime
from flask import Blueprint, request, jsonify

try:
    from ..app import (
        Transaction,
        Trade,
        get_current_user,
        require_admin,
        json_error,
        db,
    )
except ImportError:
    from app import (
        Transaction,
        Trade,
        get_current_user,
        require_admin,
        json_error,
        db,
    )

reports_bp = Blueprint("reports", __name__, url_prefix="/admin/reports")


def _parse_iso(date_str):
    try:
        return datetime.datetime.fromisoformat(date_str) if date_str else None
    except ValueError:
        return None


def _require_admin_user():
    user = get_current_user()
    require_admin(user)
    return user


@reports_bp.route("/volume", methods=["GET"])
def report_volume():
    _require_admin_user()
    start = _parse_iso(request.args.get("from"))
    end = _parse_iso(request.args.get("to")) or datetime.datetime.utcnow()
    if request.args.get("from") and not start:
        return json_error("Invalid from date", 400)
    query = Transaction.query.filter(Transaction.added_date <= end)
    if start:
        query = query.filter(Transaction.added_date >= start)

    total = query.count()
    total_usd = sum(t.usd_amount for t in query)
    total_lbp = sum(t.lbp_amount for t in query)
    return jsonify({"count": total, "total_usd": total_usd, "total_lbp": total_lbp})


@reports_bp.route("/active-users", methods=["GET"])
def report_active_users():
    _require_admin_user()
    start = _parse_iso(request.args.get("from"))
    end = _parse_iso(request.args.get("to")) or datetime.datetime.utcnow()
    if request.args.get("from") and not start:
        return json_error("Invalid from date", 400)
    query = Transaction.query.filter(Transaction.added_date <= end)
    if start:
        query = query.filter(Transaction.added_date >= start)
    active_users = query.with_entities(Transaction.user_id).distinct().count()
    return jsonify({"active_users": active_users})


@reports_bp.route("/marketplace", methods=["GET"])
def report_marketplace():
    _require_admin_user()
    start = _parse_iso(request.args.get("from"))
    end = _parse_iso(request.args.get("to")) or datetime.datetime.utcnow()
    if request.args.get("from") and not start:
        return json_error("Invalid from date", 400)
    query = Trade.query.filter(Trade.created_at <= end)
    if start:
        query = query.filter(Trade.created_at >= start)
    count = query.count()
    avg_rate = db.session.query(db.func.avg(Trade.executed_rate)).scalar()
    return jsonify({"trades": count, "avg_rate": float(avg_rate or 0)})
