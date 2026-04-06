import datetime
from collections import defaultdict

from flask import Blueprint, request, jsonify

try:
    from ..app import Transaction, validate_direction, json_error
except ImportError:
    from app import Transaction, validate_direction, json_error

graph_bp = Blueprint("graph", __name__)


def _bucket_start(ts: datetime.datetime, bucket: str):
    if bucket == "day":
        return ts.replace(hour=0, minute=0, second=0, microsecond=0)
    # default hour bucket
    return ts.replace(minute=0, second=0, microsecond=0)


@graph_bp.route("/graph", methods=["GET"])
def graph():
    direction = request.args.get("direction")
    validate_direction(direction)

    try:
        range_hours = int(request.args.get("range_hours", 72))
    except ValueError:
        return json_error("range_hours must be integer", 400)
    bucket = request.args.get("bucket", "hour")
    if bucket not in ("hour", "day"):
        return json_error("bucket must be hour|day", 400)
    try:
        smoothing = int(request.args.get("smoothing", 0))
    except ValueError:
        return json_error("smoothing must be integer window size", 400)

    end = datetime.datetime.utcnow()
    start = end - datetime.timedelta(hours=range_hours)

    txs = Transaction.query.filter(
        Transaction.added_date.between(start, end),
        Transaction.usd_to_lbp == (direction == "USD_TO_LBP"),
    ).all()

    buckets = defaultdict(list)
    for t in txs:
        b_start = _bucket_start(t.added_date, bucket)
        if t.usd_to_lbp and t.usd_amount:
            rate = t.lbp_amount / t.usd_amount
        elif t.lbp_amount:
            rate = t.usd_amount / t.lbp_amount
        else:
            continue
        buckets[b_start].append(rate)

    series = []
    for b_start, values in sorted(buckets.items()):
        series.append(
            {
                "bucket_start": b_start.isoformat(),
                "avg_rate": sum(values) / len(values),
                "min_rate": min(values),
                "max_rate": max(values),
            }
        )

    if smoothing and smoothing > 1:
        smoothed = []
        for idx, point in enumerate(series):
            window = series[max(0, idx - smoothing + 1) : idx + 1]
            sma = sum(p["avg_rate"] for p in window) / len(window)
            smoothed.append({**point, "sma": sma})
        series = smoothed

    return jsonify(series)
