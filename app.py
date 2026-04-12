import uuid
import os
from flask import Flask, render_template, request, redirect, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, UserMixin,
    login_user, login_required,
    logout_user, current_user
)
from flask_bcrypt import Bcrypt
from flask_socketio import SocketIO, emit, join_room
from dotenv import load_dotenv

# ✅ Load .env
load_dotenv()

try:
    from flask_migrate import Migrate
    _HAS_MIGRATE = True
except:
    Migrate = None
    _HAS_MIGRATE = False

from config import Config

# -------------------------------------------------
# APP CONFIG
# -------------------------------------------------
app = Flask(__name__)
app.config.from_object(Config)

db = SQLAlchemy(app)
bcrypt = Bcrypt(app)

if _HAS_MIGRATE:
    migrate = Migrate(app, db)

# ✅ IMPORTANT: use gevent for Railway
socketio = SocketIO(
    app,
    cors_allowed_origins="*",
    async_mode="gevent"
)

login_manager = LoginManager(app)
login_manager.login_view = "login"

# -------------------------------------------------
# MODELS
# -------------------------------------------------
class User(UserMixin, db.Model):
    __tablename__ = "user"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False)

    # relationship
    access_requests = db.relationship('ICUAccess', backref='user', lazy=True)


class ICUAccess(db.Model):
    __tablename__ = "icu_access"

    id = db.Column(db.Integer, primary_key=True)

    family_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id'),
        nullable=False
    )

    status = db.Column(
        db.String(20),
        default="pending"
    )


# -------------------------------------------------
# LOGIN LOADER
# -------------------------------------------------
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# -------------------------------------------------
# DEFAULT USERS
# -------------------------------------------------
def create_default_users():
    if not User.query.filter_by(username="admin").first():
        db.session.add(User(
            username="admin",
            password=bcrypt.generate_password_hash("admin123").decode(),
            role="admin"
        ))

    if not User.query.filter_by(username="staff").first():
        db.session.add(User(
            username="staff",
            password=bcrypt.generate_password_hash("staff123").decode(),
            role="staff"
        ))

    db.session.commit()


# -------------------------------------------------
# ROUTES
# -------------------------------------------------
@app.route("/")
def home():
    return render_template("home.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        user = User.query.filter_by(username=username).first()

        if user and bcrypt.check_password_hash(user.password, password):
            login_user(user)
            return redirect("/dashboard")

        flash("Invalid username or password")

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect("/login")


# -------------------------------------------------
# DASHBOARD ROUTER
# -------------------------------------------------
@app.route("/dashboard")
@login_required
def dashboard():
    if current_user.role == "admin":
        return render_template("admin_dashboard.html")

    if current_user.role == "staff":
        return redirect("/staff-dashboard")

    if current_user.role == "family":
        return render_template("family_dashboard.html")

    return redirect("/logout")


# -------------------------------------------------
# STAFF DASHBOARD
# -------------------------------------------------
@app.route("/staff-dashboard", methods=["GET", "POST"])
@login_required
def staff_dashboard():
    if current_user.role != "staff":
        return redirect("/dashboard")

    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        if User.query.filter_by(username=username).first():
            flash("Family username already exists")
        else:
            family = User(
                username=username,
                password=bcrypt.generate_password_hash(password).decode(),
                role="family"
            )
            db.session.add(family)
            db.session.commit()

            db.session.add(ICUAccess(
                family_id=family.id,
                status="pending"
            ))
            db.session.commit()

            flash("Family ID & Password created successfully")

    access_requests = ICUAccess.query.all()
    return render_template(
        "staff_dashboard.html",
        access_requests=access_requests
    )


# -------------------------------------------------
# STAFF APPROVES ICU ACCESS
# -------------------------------------------------
@app.route("/approve-icu/<int:family_id>")
@login_required
def approve_icu(family_id):
    if current_user.role != "staff":
        return redirect("/dashboard")

    access = ICUAccess.query.filter_by(family_id=family_id).first()
    if access:
        access.status = "approved"
        db.session.commit()
        flash("ICU access approved")

    return redirect("/staff-dashboard")


# -------------------------------------------------
# FAMILY REQUEST ICU
# -------------------------------------------------
@app.route("/request-icu")
@login_required
def request_icu():
    if current_user.role != "family":
        return redirect("/dashboard")

    access = ICUAccess.query.filter_by(family_id=current_user.id).first()
    if not access:
        db.session.add(ICUAccess(
            family_id=current_user.id,
            status="pending"
        ))
        db.session.commit()

    return render_template("request_sent.html")


# -------------------------------------------------
# ICU MONITORING
# -------------------------------------------------
@app.route("/icu")
@login_required
def icu():
    if current_user.role != "family":
        return redirect("/dashboard")

    access = ICUAccess.query.filter_by(
        family_id=current_user.id,
        status="approved"
    ).first()

    if not access:
        return render_template("access_denied.html")

    return render_template("icu_monitor.html")


# -------------------------------------------------
# SOCKET.IO – VIDEO CALL FLOW
# -------------------------------------------------
active_calls = {}

@socketio.on("staff_join")
def staff_join():
    if current_user.is_authenticated and current_user.role == "staff":
        join_room("staff")


@socketio.on("request_call")
def request_call():
    if not current_user.is_authenticated or current_user.role != "family":
        return

    room = "icu-" + str(uuid.uuid4())
    active_calls[current_user.id] = room

    emit(
        "incoming_call",
        {
            "family_id": current_user.id,
            "family_name": current_user.username,
            "room": room
        },
        room="staff"
    )


@socketio.on("accept_call")
def accept_call(data):
    room = data.get("room")
    emit("start_call", {"room": room}, broadcast=True)


# -------------------------------------------------
# RUN
# -------------------------------------------------
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        create_default_users()

    socketio.run(
        app,
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=False
    )