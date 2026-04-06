import datetime

try:
    from ..app import db, ma
except ImportError:
    from app import db, ma


class Offer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    creator_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    from_currency = db.Column(db.String(3), nullable=True)
    to_currency = db.Column(db.String(3), nullable=True)
    from_amount = db.Column(db.Float, nullable=True)
    to_amount = db.Column(db.Float, nullable=True)
    status = db.Column(db.String(15), nullable=False, default="OPEN")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)


class OfferSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = Offer
        include_fk = True
        load_instance = True


offer_schema = OfferSchema()
offers_schema = OfferSchema(many=True)
