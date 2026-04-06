import datetime

try:
    from ..app import db, ma
except ImportError:
    from app import db, ma


class BackupJob(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(30), nullable=False, default="PENDING")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    completed_at = db.Column(db.DateTime, nullable=True)


class BackupJobSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = BackupJob
        load_instance = True


backup_job_schema = BackupJobSchema()
backup_jobs_schema = BackupJobSchema(many=True)
