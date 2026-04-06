from flask import Blueprint, jsonify

try:
    from ..app import (
        ExchangeRateSource,
        ExchangeRateRecord,
        get_current_user,
        require_admin,
        rate_sources_schema,
        rate_records_schema,
    )
except ImportError:
    from app import (
        ExchangeRateSource,
        ExchangeRateRecord,
        get_current_user,
        require_admin,
        rate_sources_schema,
        rate_records_schema,
    )

dq_bp = Blueprint("data_quality", __name__, url_prefix="/admin/rates")


def _require_admin_user():
    user = get_current_user()
    require_admin(user)
    return user


@dq_bp.route("/sources", methods=["GET"])
def list_sources():
    _require_admin_user()
    sources = ExchangeRateSource.query.all()
    return jsonify(rate_sources_schema.dump(sources))


@dq_bp.route("/anomalies", methods=["GET"])
def list_anomalies():
    _require_admin_user()
    anomalies = ExchangeRateRecord.query.filter_by(is_outlier=True).order_by(
        ExchangeRateRecord.created_at.desc()
    )
    return jsonify(rate_records_schema.dump(anomalies))
