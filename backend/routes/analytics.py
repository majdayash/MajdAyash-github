import datetime
from flask import Blueprint, request, jsonify

try:
    from ..app import (
        Transaction,
        get_current_user,
        validate_direction,
        json_error,
    )
except ImportError:
    from app import (
        Transaction,
        get_current_user,
        validate_direction,
        json_error,
    )

analytics_bp = Blueprint("analytics", __name__)


def _parse_iso(date_str, default=None):
    if not date_str:
        return default
    try:
        return datetime.datetime.fromisoformat(date_str)
    except ValueError:
        return None


@analytics_bp.route("/analytics", methods=["GET"])
def analytics():
    direction = request.args.get("direction")
    validate_direction(direction)

    end = _parse_iso(request.args.get("to"), datetime.datetime.utcnow())
    start = _parse_iso(request.args.get("from"))
    if not end or (request.args.get("from") and not start):
        return json_error("Invalid date format; use ISO-8601", 400)
    if not start:
        start = end - datetime.timedelta(hours=72)

    tx_query = Transaction.query.filter(
        Transaction.added_date.between(start, end),
        Transaction.usd_to_lbp == (direction == "USD_TO_LBP"),
    )
    txs = tx_query.all()
    rates = []
    for t in txs:
        if t.usd_to_lbp and t.usd_amount:
            rates.append(t.lbp_amount / t.usd_amount)
        elif not t.usd_to_lbp and t.lbp_amount:
            rates.append(t.usd_amount / t.lbp_amount)

    if not rates:
        return jsonify(
            {"min": None, "max": None, "avg": None, "percent_change": None, "count": 0}
        )

    rates_sorted = sorted(rates)
    avg_rate = sum(rates) / len(rates)
    percent_change = ((rates[-1] - rates[0]) / rates[0]) * 100 if rates[0] else None
    # Volatility: population standard deviation
    variance = sum((r - avg_rate) ** 2 for r in rates) / len(rates)
    volatility = variance ** 0.5

    return jsonify(
        {
            "min": rates_sorted[0],
            "max": rates_sorted[-1],
            "avg": avg_rate,
            "percent_change": percent_change,
            "count": len(rates),
            "volatility": volatility,
        }
    )
