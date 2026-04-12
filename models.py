class ICUAccess(db.Model):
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

    # 🔥 relationship
    user = db.relationship('User', backref='access_requests')