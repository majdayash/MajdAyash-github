try:
    from ..app import db, ma, bcrypt
except ImportError:
    from app import db, ma, bcrypt

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_name = db.Column(db.String(30), unique=True, nullable=False)
    hashed_password = db.Column(db.String(128), nullable=False)
    role = db.Column(db.String(10), nullable=False, default="USER")
    status = db.Column(db.String(15), nullable=False, default="ACTIVE")
    usd_balance = db.Column(db.Float, nullable=False, default=0.0)
    lbp_balance = db.Column(db.Float, nullable=False, default=0.0)

    def __init__(self, user_name, password):
        super(User, self).__init__(user_name=user_name)
        hashed = bcrypt.generate_password_hash(password)
        self.hashed_password = hashed.decode("utf-8") if isinstance(hashed, bytes) else hashed


class UserSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = User
        fields = (
            "id",
            "user_name",
            "role",
            "status",
            "usd_balance",
            "lbp_balance",
        )
        load_instance = True

user_schema = UserSchema()
