import datetime

try:
    from ..app import db, ma
except ImportError:
    from app import db, ma


class Trade(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    offer_id = db.Column(db.Integer, db.ForeignKey('offer.id'), nullable=True)
    buyer_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    seller_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    executed_rate = db.Column(db.Float, nullable=True)
    from_amount = db.Column(db.Float, nullable=True)
    to_amount = db.Column(db.Float, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)


class TradeSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = Trade
        include_fk = True
        load_instance = True


trade_schema = TradeSchema()
trades_schema = TradeSchema(many=True)
