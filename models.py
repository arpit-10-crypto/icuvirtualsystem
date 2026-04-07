from app import db, login_manager
from flask_login import UserMixin

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True)
    password = db.Column(db.String(200))
    role = db.Column(db.String(20))  # admin, staff, family

class ICURequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    family_id = db.Column(db.Integer)
    room_id = db.Column(db.String(20))
    status = db.Column(db.String(20))  # pending, approved
