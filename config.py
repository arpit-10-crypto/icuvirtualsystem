import os

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "icu-secret-key")

    uri = os.getenv("DATABASE_URL")

    # 🔥 fix Railway postgres bug
    if uri and uri.startswith("postgres://"):
        uri = uri.replace("postgres://", "postgresql://", 1)

    SQLALCHEMY_DATABASE_URI = uri or "sqlite:///icu.db"

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_size": int(os.getenv("DB_POOL_SIZE", 10)),
        "pool_recycle": int(os.getenv("DB_POOL_RECYCLE", 280)),
        "pool_pre_ping": True,
    }