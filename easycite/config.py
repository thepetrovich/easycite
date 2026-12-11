"""
Configuration settings for the EasyCite application.
"""
import os


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-not-secret")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", "sqlite:///easycite.db")
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True, "pool_recycle": 280}
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    LOOKUP_TIMEOUT = 10
    USER_AGENT = "EasyCite/1.0 (+https://easycite.jfkerman.me)"
