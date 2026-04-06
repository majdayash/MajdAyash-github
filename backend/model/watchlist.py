import datetime

try:
    from ..app import db, ma
except ImportError:
    from app import db, ma


class WatchItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    item_type = db.Column(db.String(30), nullable=True)
    payload = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)


class WatchItemSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = WatchItem
        include_fk = True
        load_instance = True


watch_item_schema = WatchItemSchema()
watchlist_schema = WatchItemSchema(many=True)
