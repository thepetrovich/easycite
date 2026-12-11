"""
Authentication routes for the EasyCite application.

Mostly boilerplate for Flask-Login, with some additional validation for registration.
"""

import re
from urllib.parse import urlparse

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from . import db
from .models import User

bp = Blueprint("auth", __name__)


def safe_next(target):
    """
    Ensure that the next URL is safe to redirect to.
    """
    # extra protection against clickjacking and path traversal
    # (probably not necessary)
    if target and not urlparse(target).netloc and target.startswith("/") and not target.startswith("//"):
        return target

    return url_for("main.library")


@bp.route("/register", methods=["GET", "POST"])
def register():
    """
    User registration. 
    Handles both GET (display form) and POST (submit form) requests. 
    Validates input and creates a new user if valid.
    """
    # redirect logged-in users to the library page
    if current_user.is_authenticated:
        return redirect(url_for("main.library"))

    error = None
    if request.method == "POST":
        # normalize and validate input
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")

        if not re.fullmatch(r"[A-Za-z0-9_.-]{3,64}", username):
            error = "Username must be 3-64 characters containing only letters, digits, dot, dash or underscore."
        elif len(password) < 8:
            error = "Password must be at least 8 characters."
        elif password != confirm:
            error = "Passwords do not match."
        elif User.query.filter(db.func.lower(User.username) == username.lower()).first():
            error = "This username is already taken."
        else:
            # create the new user and log them in
            user = User(username=username)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            login_user(user)

            flash("Welcome to EasyCite!", "success")
            return redirect(url_for("main.library"))

    return render_template("register.html", error=error)


@bp.route("/login", methods=["GET", "POST"])
def login():
    """
    User login.
    Handles both GET (display form) and POST (submit form) requests.
    Validates credentials and logs the user in if valid.
    """
    # redirect logged-in users to the library page
    if current_user.is_authenticated:
        return redirect(url_for("main.library"))

    error = None
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        user = User.query.filter(db.func.lower(
            User.username) == username.lower()).first()

        # check password and log in if valid
        if user and user.check_password(request.form.get("password", "")):
            login_user(user, remember=bool(request.form.get("remember")))

            return redirect(safe_next(request.args.get("next")))

        error = "Incorrect username or password."

    return render_template("login.html", error=error)


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    """
    User logout.
    Logs the user out and redirects to the index page.
    """
    logout_user()
    return redirect(url_for("main.index"))
