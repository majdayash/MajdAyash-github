from flask import Blueprint, request, jsonify, abort

try:
    from ..app import (
        Offer,
        Trade,
        User,
        db,
        audit,
        notify,
        get_current_user,
        json_error,
        validate_positive_number,
        require_active_user,
        user_or_ip_limit_key,
        atomic_transaction,
        SQLAlchemyError,
        limiter,
    )
    from ..model.offer import offers_schema, offer_schema
    from ..model.trade import trades_schema, trade_schema
except ImportError:
    from app import (
        Offer,
        Trade,
        User,
        db,
        audit,
        notify,
        get_current_user,
        json_error,
        validate_positive_number,
        require_active_user,
        user_or_ip_limit_key,
        atomic_transaction,
        SQLAlchemyError,
        limiter,
    )
    from model.offer import offers_schema, offer_schema
    from model.trade import trades_schema, trade_schema

market_bp = Blueprint("market", __name__, url_prefix="/market")


def _validate_currency_code(code):
    if code not in ("USD", "LBP"):
        abort(json_error("Unsupported currency code", 400))


@market_bp.route("/offers", methods=["POST"])
def create_offer():
    user = get_current_user()
    require_active_user(user)
    data = request.get_json(silent=True)
    if not data:
        return json_error("Request body must be valid JSON", 400)

    required = ["from_currency", "to_currency", "from_amount"]
    for field in required:
        if field not in data:
            return json_error(f"Missing field: {field}", 400)

    _validate_currency_code(data["from_currency"])
    _validate_currency_code(data["to_currency"])
    from_amount = validate_positive_number(data["from_amount"], "from_amount")
    to_amount = data.get("to_amount")
    if to_amount is not None:
        to_amount = validate_positive_number(to_amount, "to_amount")

    offer = Offer(
        creator_id=user.id,
        from_currency=data["from_currency"],
        to_currency=data["to_currency"],
        from_amount=from_amount,
        to_amount=to_amount,
        status="OPEN",
    )

    db.session.add(offer)
    audit(user.id, "OFFER_CREATE", meta={"offer_id": offer.id})
    db.session.commit()

    return jsonify(offer_schema.dump(offer)), 201


@market_bp.route("/offers", methods=["GET"])
def list_offers():
    status = request.args.get("status", "OPEN")
    query = Offer.query
    if status:
        query = query.filter_by(status=status)
    from_currency = request.args.get("from_currency")
    to_currency = request.args.get("to_currency")
    if from_currency:
        query = query.filter_by(from_currency=from_currency)
    if to_currency:
        query = query.filter_by(to_currency=to_currency)

    offers = query.order_by(Offer.created_at.desc()).all()
    return jsonify(offers_schema.dump(offers))


@market_bp.route("/offers/<int:offer_id>/cancel", methods=["POST"])
def cancel_offer(offer_id):
    user = get_current_user()
    offer = Offer.query.get_or_404(offer_id)
    if offer.creator_id != user.id:
        abort(403)
    if offer.status != "OPEN":
        return json_error("Offer is not open", 400)

    offer.status = "CANCELLED"
    audit(user.id, "OFFER_CANCEL", meta={"offer_id": offer.id})
    db.session.commit()
    return jsonify(offer_schema.dump(offer)), 200


@market_bp.route("/offers/<int:offer_id>/accept", methods=["POST"])
@limiter.limit("5 per minute", key_func=user_or_ip_limit_key)
def accept_offer(offer_id):
    buyer = get_current_user()
    offer = Offer.query.get_or_404(offer_id)
    if offer.status != "OPEN":
        return json_error("Offer not available", 400)
    seller = User.query.get(offer.creator_id)
    if not seller:
        return json_error("Offer creator missing", 404)
    require_active_user(seller)

    payload = request.get_json(silent=True) or {}
    # to_amount required for validation; serves as agreed counter-value
    if "to_amount" not in payload:
        return json_error("Missing to_amount", 400)
    to_amount = validate_positive_number(payload["to_amount"], "to_amount")
    from_amount = offer.from_amount

    # Balance checks (real-time)
    if offer.from_currency == "USD" and offer.to_currency == "LBP":
        if seller.usd_balance < from_amount:
            return json_error("Seller USD balance insufficient", 400)
        if buyer.lbp_balance < to_amount:
            return json_error("Buyer LBP balance insufficient", 400)
    elif offer.from_currency == "LBP" and offer.to_currency == "USD":
        if seller.lbp_balance < from_amount:
            return json_error("Seller LBP balance insufficient", 400)
        if buyer.usd_balance < to_amount:
            return json_error("Buyer USD balance insufficient", 400)
    else:
        return json_error("Unsupported currency pair", 400)

    executed_rate = to_amount / from_amount if from_amount else None
    direction = "USD_TO_LBP" if offer.from_currency == "USD" else "LBP_TO_USD"

    # Outlier guard for marketplace trades
    from ..app import is_outlier_rate, record_rate, _latest_clean_rate
    previous_rate_rec = _latest_clean_rate(direction)
    previous_rate = previous_rate_rec.rate if previous_rate_rec else None
    if executed_rate and is_outlier_rate(direction, executed_rate):
        try:
            with atomic_transaction():
                record_rate(direction, executed_rate, source_name="MARKET_TRADE", is_outlier=True)
        except SQLAlchemyError:
            db.session.rollback()
        return json_error("Trade rate flagged as outlier", 400)

    try:
        with atomic_transaction():
            offer.status = "CLOSED"
            trade = Trade(
                offer_id=offer.id,
                buyer_id=buyer.id,
                seller_id=seller.id,
                executed_rate=executed_rate,
                from_amount=from_amount,
                to_amount=to_amount,
            )
            db.session.add(trade)

            if offer.from_currency == "USD":
                seller.usd_balance -= from_amount
                seller.lbp_balance += to_amount
                buyer.lbp_balance -= to_amount
                buyer.usd_balance += from_amount
            else:
                seller.lbp_balance -= from_amount
                seller.usd_balance += to_amount
                buyer.usd_balance -= to_amount
                buyer.lbp_balance += from_amount

            audit(buyer.id, "OFFER_ACCEPT", meta={"offer_id": offer.id})
            audit(seller.id, "OFFER_FILLED", meta={"offer_id": offer.id})
            notify(buyer.id, "TRADE_EXECUTED", f"Filled offer {offer.id}")
            notify(seller.id, "TRADE_EXECUTED", f"Offer {offer.id} filled")
            if executed_rate:
                record_rate(direction, executed_rate, source_name="MARKET_TRADE")
                from ..routes.alerts import trigger_alerts_if_needed
                try:
                    trigger_alerts_if_needed(previous_rate, executed_rate)
                except Exception:
                    pass
    except SQLAlchemyError:
        return json_error("Trade failed", 500)

    return jsonify(trade_schema.dump(trade)), 201


@market_bp.route("/trades/me", methods=["GET"])
def my_trades():
    user = get_current_user()
    trades = Trade.query.filter(
        (Trade.buyer_id == user.id) | (Trade.seller_id == user.id)
    ).order_by(Trade.created_at.desc())
    return jsonify(trades_schema.dump(trades))
