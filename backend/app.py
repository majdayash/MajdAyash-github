import csv
import datetime
import io
import os
import json
from contextlib import contextmanager

from dotenv import load_dotenv
from flask import (
    Flask,
    abort,
    jsonify,
    request,
    send_file,
)
from flask_cors import CORS
try:
    from flask_bcrypt import Bcrypt
except ImportError:  # fallback for environments without flask-bcrypt installed
    from werkzeug.security import generate_password_hash, check_password_hash

    class Bcrypt:
        def __init__(self, app=None):
            self.app = app

        def generate_password_hash(self, password):
            return generate_password_hash(password)

        def check_password_hash(self, hashed, password):
            return check_password_hash(hashed, password)
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
try:
    from flask_marshmallow import Marshmallow
except ImportError:  # minimal fallback without flask-marshmallow extension
    try:
        from marshmallow_sqlalchemy import SQLAlchemyAutoSchema
    except ImportError:
        # Last-resort stub schemas to keep app importable without deps (for offline environments)
        class _SimpleSchema:
            def __init__(self, many=False):
                self.many = many

            def dump(self, obj):
                if self.many and isinstance(obj, (list, tuple)):
                    return [self.dump(o) for o in obj]
                if hasattr(obj, "__dict__"):
                    return {k: v for k, v in obj.__dict__.items() if not k.startswith("_")}
                return obj

        class Marshmallow:
            def __init__(self, app=None):
                self.SQLAlchemyAutoSchema = _SimpleSchema
    else:
        class Marshmallow:
            def __init__(self, app=None):
                # expose API similar enough for model schemas
                self.SQLAlchemyAutoSchema = SQLAlchemyAutoSchema
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.exc import SQLAlchemyError
from flask_limiter.errors import RateLimitExceeded
try:
    import jwt
except ImportError:  # lightweight fallback JWT implementation
    import base64
    import json
    import hmac
    import hashlib
    import time

    class InvalidTokenError(Exception):
        pass

    class _MiniJWT:
        def encode(self, payload, key, algorithm="HS256"):
            header = {"alg": algorithm, "typ": "JWT"}

            def _b64(obj):
                return (
                    base64.urlsafe_b64encode(
                        json.dumps(obj, separators=(",", ":")).encode("utf-8")
                    )
                    .rstrip(b"=")
                    .decode("utf-8")
                )

            header_b64 = _b64(header)
            payload_b64 = _b64(payload)
            signing_input = f"{header_b64}.{payload_b64}".encode("utf-8")
            sig = hmac.new(key.encode("utf-8"), signing_input, hashlib.sha256).digest()
            sig_b64 = base64.urlsafe_b64encode(sig).rstrip(b"=").decode("utf-8")
            return f"{header_b64}.{payload_b64}.{sig_b64}"

        def decode(self, token, key, algorithms=None):
            try:
                header_b64, payload_b64, sig_b64 = token.split(".")
            except ValueError:
                raise InvalidTokenError("Invalid token segments")

            def _b64d(data):
                padding = "=" * (-len(data) % 4)
                return base64.urlsafe_b64decode((data + padding).encode("utf-8"))

            try:
                payload = json.loads(_b64d(payload_b64))
            except Exception:
                raise InvalidTokenError("Invalid payload")

            signing_input = f"{header_b64}.{payload_b64}".encode("utf-8")
            expected = hmac.new(key.encode("utf-8"), signing_input, hashlib.sha256).digest()
            try:
                sig = _b64d(sig_b64)
            except Exception:
                raise InvalidTokenError("Invalid signature")
            if not hmac.compare_digest(sig, expected):
                raise InvalidTokenError("Bad signature")
            exp = payload.get("exp")
            if exp and time.time() > exp:
                raise InvalidTokenError("Token expired")
            return payload

    jwt = _MiniJWT()
    jwt.InvalidTokenError = InvalidTokenError

try:
    from .db_config import DB_CONFIG
except ImportError:
    from db_config import DB_CONFIG

load_dotenv()

app = Flask(__name__)
with app.app_context():
    # Enable CORS so the Vite dev server can call the API during local development.
    CORS(app, resources={r"/*": {"origins": "*"}}, supports_credentials=True)

# Config
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret")
SECRET_KEY = os.getenv("JWT_SECRET_KEY") or app.config["SECRET_KEY"]
app.config["SQLALCHEMY_DATABASE_URI"] = DB_CONFIG
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Extensions
db = SQLAlchemy(app)
ma = Marshmallow(app)
bcrypt = Bcrypt(app)


def _user_or_ip_key():
    """Limiter key: prefer authenticated user id, else IP."""
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header.split(" ", 1)[1].strip()
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
            user_id = payload.get("sub")
            if user_id:
                return f"user:{user_id}"
        except jwt.InvalidTokenError:
            return get_remote_address()
    return get_remote_address()


def user_or_ip_limit_key():
    """Public wrapper for limiter key func."""
    return _user_or_ip_key()


limiter = Limiter(
    key_func=get_remote_address,
    app=app,
    default_limits=["60 per minute"],
    storage_uri="memory://",
)

# Import models AFTER extensions
try:
    from .model.user import User, user_schema
    from .model.transaction import Transaction, transaction_schema, transactions_schema
    from .model.audit_log import AuditLog
    from .model.notification import Notification
    from .model.offer import Offer
    from .model.trade import Trade
    from .model.alert import Alert
    from .model.watchlist import WatchItem
    from .model.preferences import Preference
    from .model.exchange_rate import (
        ExchangeRateRecord,
        ExchangeRateSource,
        rate_record_schema,
        rate_records_schema,
        rate_sources_schema,
    )
    from .model.backup import BackupJob
except ImportError:
    from model.user import User, user_schema
    from model.transaction import Transaction, transaction_schema, transactions_schema
    from model.audit_log import AuditLog
    from model.notification import Notification
    from model.offer import Offer
    from model.trade import Trade
    from model.alert import Alert
    from model.watchlist import WatchItem
    from model.preferences import Preference
    from model.exchange_rate import (
        ExchangeRateRecord,
        ExchangeRateSource,
        rate_record_schema,
        rate_records_schema,
        rate_sources_schema,
    )
    from model.backup import BackupJob


# ---- Helper utilities ----
def json_error(message, code):
    resp = jsonify({"error": message})
    resp.status_code = code
    return resp


def _decode_token(raw_token: str):
    try:
        payload = jwt.decode(raw_token, SECRET_KEY, algorithms=["HS256"])
        return payload
    except jwt.InvalidTokenError:
        abort(401)


def get_user_id_from_token() -> int:
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        abort(401)
    token = auth_header.split(" ", 1)[1].strip()
    payload = _decode_token(token)
    user_id = payload.get("sub")
    if not user_id:
        abort(401)
    try:
        return int(user_id)
    except (TypeError, ValueError):
        abort(401)


def create_token(user_id: int) -> str:
    payload = {
        "exp": datetime.datetime.utcnow() + datetime.timedelta(days=4),
        "iat": datetime.datetime.utcnow(),
        "sub": str(user_id),
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm="HS256")
    return token.decode("utf-8") if isinstance(token, bytes) else token


def audit(user_id, action, meta=None):
    serialized_meta = (
        json.dumps(meta) if meta is not None and not isinstance(meta, str) else meta
    )
    entry = AuditLog(user_id=user_id, action=action, meta=serialized_meta)
    db.session.add(entry)


def notify(user_id, notif_type, message):
    notification = Notification(user_id=user_id, notif_type=notif_type, message=message)
    db.session.add(notification)


def require_active_user(user):
    if user.status in ("SUSPENDED", "BANNED"):
        abort(403)


def require_admin(user):
    if user.role != "ADMIN":
        abort(403)


def get_current_user():
    user_id = get_user_id_from_token()
    user = User.query.get(user_id)
    if not user:
        abort(401)
    require_active_user(user)
    return user


def validate_direction(direction):
    if direction not in ("USD_TO_LBP", "LBP_TO_USD"):
        abort(json_error("Invalid direction", 400))


def validate_positive_number(value, name):
    try:
        num = float(value)
    except (TypeError, ValueError):
        abort(json_error(f"{name} must be a number", 400))
    if num <= 0:
        abort(json_error(f"{name} must be > 0", 400))
    return num


def _get_or_create_rate_source(name: str):
    src = ExchangeRateSource.query.filter_by(name=name).first()
    if not src:
        src = ExchangeRateSource(name=name)
        db.session.add(src)
        db.session.flush()
    return src


def _latest_clean_rate(direction: str):
    return (
        ExchangeRateRecord.query.filter_by(direction=direction, is_outlier=False)
        .order_by(ExchangeRateRecord.created_at.desc())
        .first()
    )


def is_outlier_rate(direction: str, rate_value: float, window: int = 10, threshold: float = 0.3):
    """Simple outlier detection: if deviation from recent average exceeds threshold (30% default)."""
    recent = (
        ExchangeRateRecord.query.filter_by(direction=direction, is_outlier=False)
        .order_by(ExchangeRateRecord.created_at.desc())
        .limit(window)
        .all()
    )
    if not recent:
        return False
    avg = sum(r.rate for r in recent) / len(recent)
    if avg == 0:
        return False
    return abs(rate_value - avg) / avg > threshold


def record_rate(direction: str, rate_value: float, source_name: str = "INTERNAL_TX", is_outlier: bool = False):
    src = _get_or_create_rate_source(source_name)
    rec = ExchangeRateRecord(
        rate=rate_value,
        direction=direction,
        source_id=src.id,
        is_outlier=is_outlier,
    )
    db.session.add(rec)


@contextmanager
def atomic_transaction():
    try:
        yield
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        raise


@app.errorhandler(RateLimitExceeded)
@app.errorhandler(429)
def handle_ratelimit(e):
    return json_error("Too many requests", 429)


@app.errorhandler(401)
def handle_unauthorized(e):
    return json_error("Unauthorized", 401)


@app.errorhandler(403)
def handle_forbidden(e):
    return json_error("Forbidden", 403)


@app.errorhandler(404)
def handle_not_found(e):
    return json_error("Not found", 404)


def _process_transaction_payload(data, current_user):
    if not data:
        return json_error("Request body must be valid JSON", 400)

    required = ["usd_amount", "lbp_amount", "usd_to_lbp"]
    for field in required:
        if field not in data:
            return json_error(f"Missing field: {field}", 400)

    usd_amount = validate_positive_number(data["usd_amount"], "usd_amount")
    lbp_amount = validate_positive_number(data["lbp_amount"], "lbp_amount")
    if type(data["usd_to_lbp"]) is not bool:
        return json_error("usd_to_lbp must be boolean (true/false)", 400)

    direction = "USD_TO_LBP" if data["usd_to_lbp"] else "LBP_TO_USD"
    rate_value = (
        lbp_amount / usd_amount if data["usd_to_lbp"] else usd_amount / lbp_amount
    )

    # Outlier guard: block if new rate deviates too much from recent history
    if is_outlier_rate(direction, rate_value):
        try:
            with atomic_transaction():
                record_rate(direction, rate_value, is_outlier=True)
        except SQLAlchemyError:
            db.session.rollback()
        return json_error("Rate flagged as outlier; transaction blocked", 400)

    previous_rate_rec = _latest_clean_rate(direction)
    previous_rate = previous_rate_rec.rate if previous_rate_rec else None

    # Real-time balance validation
    if data["usd_to_lbp"]:
        if current_user.usd_balance < usd_amount:
            return json_error("Insufficient USD balance", 400)
    else:
        if current_user.lbp_balance < lbp_amount:
            return json_error("Insufficient LBP balance", 400)

    t = Transaction(
        usd_amount=usd_amount,
        lbp_amount=lbp_amount,
        usd_to_lbp=data["usd_to_lbp"],
        user_id=current_user.id,
    )

    try:
        with atomic_transaction():
            db.session.add(t)
            if data["usd_to_lbp"]:
                current_user.usd_balance -= usd_amount
                current_user.lbp_balance += lbp_amount
            else:
                current_user.lbp_balance -= lbp_amount
                current_user.usd_balance += usd_amount
            audit(current_user.id, "TRANSACTION_CREATE")
            record_rate(
                direction,
                rate_value,
            )
            try:
                from .routes.alerts import trigger_alerts_if_needed

                trigger_alerts_if_needed(previous_rate, rate_value)
            except Exception:
                pass
    except SQLAlchemyError:
        return json_error("Transaction failed", 500)

    return jsonify(transaction_schema.dump(t)), 201


# ---- Baseline routes ----
@app.route("/transaction", methods=["POST"])
@limiter.limit("5 per minute", key_func=_user_or_ip_key)
def add_transaction():
    current_user = get_current_user()
    data = request.get_json(silent=True)
    return _process_transaction_payload(data, current_user)


@app.route("/transaction", methods=["GET"])
def get_transactions():
    current_user = get_current_user()
    user_transactions = Transaction.query.filter_by(user_id=current_user.id).all()
    return jsonify(transactions_schema.dump(user_transactions)), 200


# ---- Compatibility routes for frontend integration ----
@app.route("/transactions", methods=["GET"])
def list_transactions():
    return get_transactions()


@app.route("/transactions/<int:txn_id>", methods=["GET"])
def get_transaction_by_id(txn_id):
    current_user = get_current_user()
    txn = Transaction.query.get_or_404(txn_id)
    if txn.user_id != current_user.id:
        abort(403)
    return jsonify(transaction_schema.dump(txn)), 200


@app.route("/transactions", methods=["POST"])
@limiter.limit("5 per minute", key_func=_user_or_ip_key)
def create_transaction_compat():
    current_user = get_current_user()
    payload = request.get_json(silent=True) or {}

    # Accept simplified payload {amount, direction} and map to legacy fields
    if "usd_to_lbp" not in payload and "direction" in payload:
        direction = str(payload.get("direction", "")).lower()
        payload["usd_to_lbp"] = direction in ("usd-to-lbp", "usd_to_lbp", "usd", "usd2lbp")

    if "usd_amount" not in payload and "amount" in payload:
        amount = payload.get("amount")
        try:
            amount_val = float(amount)
        except (TypeError, ValueError):
            return json_error("amount must be a number", 400)
        if payload.get("usd_to_lbp"):
            payload["usd_amount"] = amount_val
            payload.setdefault("lbp_amount", amount_val)
        else:
            payload["lbp_amount"] = amount_val
            payload.setdefault("usd_amount", amount_val)

    return _process_transaction_payload(payload, current_user)


@app.route("/transactions/mine", methods=["GET"])
def list_transactions_mine():
    return get_transactions()


@app.route("/export/transactions", methods=["GET"])
def export_transactions_alias():
    return export_transactions()


# ---- Exchange compatibility ----
@app.route("/exchange/rates", methods=["GET"])
def exchange_rates_v2():
    # Reuse existing /exchangeRate data but rename fields for the UI.
    def _resp_json(resp):
        if isinstance(resp, tuple):
            resp = resp[0]
        return resp.get_json()

    resp = _resp_json(exchange_rate())
    return jsonify(
        {
            "usdToLbp": resp.get("usd_to_lbp"),
            "lbpToUsd": resp.get("lbp_to_usd"),
            "timestamp": datetime.datetime.utcnow().isoformat(),
        }
    )


@app.route("/exchange/analytics", methods=["GET"])
def exchange_analytics_v2():
    # Map to existing /analytics endpoint. Default direction USD_TO_LBP.
    def _parse_iso_z(s):
        if not s:
            return None
        try:
            return datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
        except Exception:
            return None

    args = request.args.to_dict()
    direction = args.get("direction") or "USD_TO_LBP"
    # accept frontend direction strings
    if direction.lower() in ("usd-lbp", "usd_to_lbp", "usd"):
        direction = "USD_TO_LBP"
    elif direction.lower() in ("lbp-usd", "lbp_to_usd", "lbp"):
        direction = "LBP_TO_USD"
    args["direction"] = direction

    # Normalize ISO timestamps to match analytics() parser
    if "from" in args:
        parsed = _parse_iso_z(args["from"])
        if parsed:
            args["from"] = parsed.isoformat()
    if "to" in args:
        parsed = _parse_iso_z(args["to"])
        if parsed:
            args["to"] = parsed.isoformat()

    try:
        from .routes.analytics import analytics
    except ImportError:
        from routes.analytics import analytics

    with app.test_request_context(query_string=args):
        return analytics()


@app.route("/exchange/graph", methods=["GET"])
def exchange_graph_v2():
    # Convert from/to to range_hours + bucket.
    def _parse_iso_z(s):
        if not s:
            return None
        try:
            return datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
        except Exception:
            return None

    args = request.args.to_dict()
    interval = args.get("interval", "hour")
    args["bucket"] = "day" if interval == "day" else "hour"
    frm = args.get("from")
    to = args.get("to")
    if frm and to:
        try:
            dt_from = _parse_iso_z(frm)
            dt_to = _parse_iso_z(to)
            if dt_from and dt_to:
                diff = dt_to - dt_from
                args["range_hours"] = max(int(diff.total_seconds() // 3600), 1)
        except Exception:
            pass
    direction = args.get("direction") or "USD_TO_LBP"
    if direction.lower() in ("usd-lbp", "usd_to_lbp", "usd"):
        direction = "USD_TO_LBP"
    elif direction.lower() in ("lbp-usd", "lbp_to_usd", "lbp"):
        direction = "LBP_TO_USD"
    args["direction"] = direction
    try:
        from .routes.graph import graph
    except ImportError:
        from routes.graph import graph

    with app.test_request_context(query_string=args):
        return graph()


@app.route("/exchange/insights", methods=["GET"])
def exchange_insights_v2():
    # Simple derived insights from analytics.
    analytics_resp = exchange_analytics_v2().get_json()
    avg = analytics_resp.get("avg") or analytics_resp.get("average") or 0
    trend = "stable"
    pct = analytics_resp.get("percent_change")
    if pct is not None:
        if pct > 1:
            trend = "up"
        elif pct < -1:
            trend = "down"
    return jsonify(
        {
            "trend": trend,
            "volatility": "low" if analytics_resp.get("volatility", 0) < 0.05 else "medium",
            "biggestSpike": {"timestamp": datetime.datetime.utcnow().isoformat(), "value": avg},
            "message": "Derived from recent transaction rates",
        }
    )


@app.route("/transaction/export.csv", methods=["GET"])
def export_transactions():
    current_user = get_current_user()
    user_transactions = Transaction.query.filter_by(user_id=current_user.id).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id", "usd_amount", "lbp_amount", "usd_to_lbp", "added_date"])
    for t in user_transactions:
        writer.writerow([t.id, t.usd_amount, t.lbp_amount, t.usd_to_lbp, t.added_date])
    output.seek(0)
    return send_file(
        io.BytesIO(output.getvalue().encode("utf-8")),
        mimetype="text/csv",
        as_attachment=True,
        download_name="transactions.csv",
    )


@app.route("/exchangeRate", methods=["GET"])
def exchange_rate():
    end_date = datetime.datetime.now()
    start_date = end_date - datetime.timedelta(hours=72)

    usd_to_lbp_tx = Transaction.query.filter(
        Transaction.added_date.between(start_date, end_date),
        Transaction.usd_to_lbp == True,
    ).all()

    lbp_to_usd_tx = Transaction.query.filter(
        Transaction.added_date.between(start_date, end_date),
        Transaction.usd_to_lbp == False,
    ).all()

    usd_to_lbp_rate = None
    if usd_to_lbp_tx:
        total_usd = sum(t.usd_amount for t in usd_to_lbp_tx)
        total_lbp = sum(t.lbp_amount for t in usd_to_lbp_tx)
        usd_to_lbp_rate = (total_lbp / total_usd) if total_usd else None

    lbp_to_usd_rate = None
    if lbp_to_usd_tx:
        total_lbp = sum(t.lbp_amount for t in lbp_to_usd_tx)
        total_usd = sum(t.usd_amount for t in lbp_to_usd_tx)
        lbp_to_usd_rate = (total_usd / total_lbp) if total_lbp else None

    return jsonify({"usd_to_lbp": usd_to_lbp_rate, "lbp_to_usd": lbp_to_usd_rate}), 200


@app.route("/user", methods=["POST"])
def create_user():
    data = request.get_json(silent=True)
    if not data:
        return json_error("Request body must be valid JSON", 400)

    if "user_name" not in data or "password" not in data:
        return json_error("Missing user_name or password", 400)

    user_name = data["user_name"]
    password = data["password"]

    if not isinstance(user_name, str) or not user_name.strip():
        return json_error("user_name must be a non-empty string", 400)
    if not isinstance(password, str) or not password:
        return json_error("password must be a non-empty string", 400)

    if User.query.filter_by(user_name=user_name).first():
        return json_error("user_name already exists", 409)

    u = User(user_name=user_name, password=password)
    db.session.add(u)
    audit(u.id, "USER_CREATE")
    db.session.commit()

    return jsonify(user_schema.dump(u)), 201


@app.route("/authentication", methods=["POST"])
@limiter.limit("5 per minute")
def authenticate():
    data = request.get_json(silent=True)
    if not data or "user_name" not in data or "password" not in data:
        return json_error("Missing user_name or password", 400)

    user_name = data["user_name"]
    password = data["password"]

    user = User.query.filter_by(user_name=user_name).first()
    if not user:
        audit(None, "LOGIN_FAILED", meta={"user_name": user_name})
        abort(403)

    if not bcrypt.check_password_hash(user.hashed_password, password):
        audit(user.id, "LOGIN_FAILED")
        abort(403)

    require_active_user(user)
    token = create_token(user.id)
    audit(user.id, "LOGIN_SUCCESS")
    return jsonify({"token": token}), 200


# Compatibility aliases for frontend auth flows
@app.route("/auth/login", methods=["POST"])
@limiter.limit("5 per minute", key_func=_user_or_ip_key)
def auth_login():
    return authenticate()


@app.route("/auth/register", methods=["POST"])
def auth_register():
    return create_user()


@app.route("/auth/me", methods=["GET"])
def auth_me():
    user = get_current_user()
    return jsonify(
        {
            "id": user.id,
            "name": user.user_name,
            "email": "",
            "role": user.role,
            "status": user.status,
            "usd_balance": user.usd_balance,
            "lbp_balance": user.lbp_balance,
        }
    )


# ---- Marketplace compatibility ----
@app.route("/marketplace/offers", methods=["GET", "POST"])
def marketplace_offers():
    try:
        from .routes.market import list_offers, create_offer
    except ImportError:
        from routes.market import list_offers, create_offer

    if request.method == "POST":
        return create_offer()
    return list_offers()


@app.route("/marketplace/offers/<int:offer_id>/accept", methods=["POST"])
def marketplace_accept(offer_id):
    try:
        from .routes.market import accept_offer
    except ImportError:
        from routes.market import accept_offer

    return accept_offer(offer_id)


@app.route("/marketplace/offers/<int:offer_id>/cancel", methods=["POST"])
def marketplace_cancel(offer_id):
    try:
        from .routes.market import cancel_offer
    except ImportError:
        from routes.market import cancel_offer

    return cancel_offer(offer_id)


@app.route("/marketplace/trades", methods=["GET"])
def marketplace_trades():
    try:
        from .routes.market import my_trades
    except ImportError:
        from routes.market import my_trades

    return my_trades()


# ---- Admin compatibility ----
@app.route("/admin/stats", methods=["GET"])
def admin_stats_alias():
    try:
        from .routes.admin import transaction_stats
    except ImportError:
        from routes.admin import transaction_stats

    stats_json = transaction_stats().get_json()
    return jsonify(
        {
            "totalUsers": User.query.count(),
            "totalTransactions": stats_json.get("count", 0),
            "totalAlerts": Alert.query.count(),
            "uptime": 0,
        }
    )


@app.route("/admin/audit", methods=["GET"])
def admin_audit_alias():
    try:
        from .routes.logs import admin_logs
    except ImportError:
        from routes.logs import admin_logs

    return admin_logs()


@app.route("/admin/data-quality", methods=["GET"])
def admin_data_quality_alias():
    try:
        from .routes.data_quality import list_anomalies
    except ImportError:
        from routes.data_quality import list_anomalies

    return list_anomalies()


@app.route("/admin/users/<int:user_id>/status", methods=["POST"])
def admin_set_status_alias(user_id):
    try:
        from .routes.admin import update_user_status
    except ImportError:
        from routes.admin import update_user_status

    return update_user_status(user_id)


# ---- Notifications compatibility ----
@app.route("/notifications/<int:notif_id>/read", methods=["POST"])
def mark_notification_read_post(notif_id):
    from routes.notifications import mark_read

    return mark_read(notif_id)


# ---- Blueprints registration ----
try:
    from .routes.analytics import analytics_bp
    from .routes.graph import graph_bp
    from .routes.market import market_bp
    from .routes.alerts import alerts_bp
    from .routes.watchlist import watchlist_bp
    from .routes.preferences import preferences_bp
    from .routes.admin import admin_bp
    from .routes.logs import logs_bp
    from .routes.notifications import notifications_bp
    from .routes.reports import reports_bp
    from .routes.backup import backup_bp
    from .routes.data_quality import dq_bp
except ImportError:
    from routes.analytics import analytics_bp
    from routes.graph import graph_bp
    from routes.market import market_bp
    from routes.alerts import alerts_bp
    from routes.watchlist import watchlist_bp
    from routes.preferences import preferences_bp
    from routes.admin import admin_bp
    from routes.logs import logs_bp
    from routes.notifications import notifications_bp
    from routes.reports import reports_bp
    from routes.backup import backup_bp
    from routes.data_quality import dq_bp

app.register_blueprint(analytics_bp)
app.register_blueprint(graph_bp)
app.register_blueprint(market_bp)
app.register_blueprint(alerts_bp)
app.register_blueprint(watchlist_bp)
app.register_blueprint(preferences_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(logs_bp)
app.register_blueprint(notifications_bp)
app.register_blueprint(reports_bp)
app.register_blueprint(backup_bp)
app.register_blueprint(dq_bp)


with app.app_context():
    db.create_all()
