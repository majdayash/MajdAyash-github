import datetime

try:
    from ..app import db, ma
except ImportError:
    from app import db, ma


class Alert(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    direction = db.Column(db.String(20), nullable=True)
    threshold = db.Column(db.Float, nullable=True)
    active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)


class AlertSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = Alert
        include_fk = True
        load_instance = True


alert_schema = AlertSchema()
alerts_schema = AlertSchema(many=True)
