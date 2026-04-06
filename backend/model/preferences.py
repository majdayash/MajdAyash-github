try:
    from ..app import db, ma
except ImportError:
    from app import db, ma


class Preference(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), unique=True, nullable=True)
    default_range_hours = db.Column(db.Integer, nullable=False, default=72)
    default_bucket = db.Column(db.String(10), nullable=False, default="hour")


class PreferenceSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = Preference
        include_fk = True
        load_instance = True


pref_schema = PreferenceSchema()
