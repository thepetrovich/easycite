"""
Initialize the EasyCite application.

Boilerplate for Flask app factory pattern, with SQLAlchemy and Flask-Login setup.
"""

import hmac
import os
import secrets

from flask import Flask, abort, request, session
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message_category = "warning"


def csrf_token():
    """
    Generate or retrieve a CSRF token for the current session.
    """
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    return session["csrf_token"]


def create_app(test_config=None):
    """
    Create and configure the Flask application.
    """
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object("easycite.config.Config")

    if test_config is None:
        app.config.from_pyfile("config.py", silent=True)
    else:
        app.config.update(test_config)
    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)

    # register a before_request function to check CSRF tokens for all POST requests
    @app.before_request
    def csrf_protect():
        """
        Protect against CSRF attacks by checking the CSRF token on each POST request.
        """
        if request.method == "POST" and not app.config.get("TESTING"):
            expected = session.get("csrf_token", "")
            given = request.form.get("csrf_token", "")

            if not expected or not hmac.compare_digest(expected, given):
                abort(400, "Invalid CSRF token. Reload the page and try again.")

    app.jinja_env.globals["csrf_token"] = csrf_token

    from . import models
    from .auth import bp as auth_bp
    from .views import bp as main_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)

    with app.app_context():
        db.create_all()

    return app
