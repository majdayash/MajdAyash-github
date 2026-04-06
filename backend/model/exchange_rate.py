import datetime

try:
    from ..app import db, ma
except ImportError:
    from app import db, ma


class ExchangeRateSource(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    description = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)


class ExchangeRateRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    rate = db.Column(db.Float, nullable=False)
    direction = db.Column(db.String(15), nullable=False)  # USD_TO_LBP or LBP_TO_USD
    source_id = db.Column(db.Integer, db.ForeignKey("exchange_rate_source.id"), nullable=True)
    is_outlier = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)

    source = db.relationship("ExchangeRateSource", backref="rate_records")


class ExchangeRateSourceSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = ExchangeRateSource
        load_instance = True


class ExchangeRateRecordSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = ExchangeRateRecord
        include_fk = True
        load_instance = True


rate_source_schema = ExchangeRateSourceSchema()
rate_sources_schema = ExchangeRateSourceSchema(many=True)
rate_record_schema = ExchangeRateRecordSchema()
rate_records_schema = ExchangeRateRecordSchema(many=True)
