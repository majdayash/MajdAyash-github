from flask import Blueprint, request, jsonify

try:
    from ..app import WatchItem, db, audit, get_current_user, json_error
    from ..model.watchlist import watchlist_schema, watch_item_schema
except ImportError:
    from app import WatchItem, db, audit, get_current_user, json_error
    from model.watchlist import watchlist_schema, watch_item_schema

watchlist_bp = Blueprint("watchlist", __name__, url_prefix="/watchlist")


@watchlist_bp.route("", methods=["POST"])
def add_watch_item():
    user = get_current_user()
    data = request.get_json(silent=True)
    if not data:
        return json_error("Request body must be valid JSON", 400)

    item_type = data.get("item_type")
    payload = data.get("payload")
    if not item_type or not isinstance(item_type, str):
        return json_error("item_type is required", 400)

    watch = WatchItem(user_id=user.id, item_type=item_type, payload=str(payload))
    db.session.add(watch)
    audit(user.id, "WATCH_ADD", meta={"watch_id": watch.id})
    db.session.commit()
    return jsonify(watch_item_schema.dump(watch)), 201


@watchlist_bp.route("", methods=["GET"])
def list_watch_items():
    user = get_current_user()
    items = WatchItem.query.filter_by(user_id=user.id).all()
    return jsonify(watchlist_schema.dump(items))


@watchlist_bp.route("/<int:item_id>", methods=["DELETE"])
def delete_watch_item(item_id):
    user = get_current_user()
    item = WatchItem.query.filter_by(id=item_id, user_id=user.id).first()
    if not item:
        return json_error("Watch item not found", 404)
    db.session.delete(item)
    audit(user.id, "WATCH_DELETE", meta={"watch_id": item.id})
    db.session.commit()
    return "", 204
