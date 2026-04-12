from app import app, db, create_default_users

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        create_default_users()
        print('Database tables created (or already exist).')
