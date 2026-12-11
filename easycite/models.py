"""
DB models for SQLAlchemy and common constants for the app.
"""
from datetime import date, datetime

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from . import db, login_manager

# known citation item types
ITEM_TYPES = {
    "journal_article": "Journal article",
    "book": "Book",
    "website": "Website",
}

# field names for each item type, in order of display
TYPE_FIELDS = {
    "journal_article": ["title", "year", "journal_name", "volume", "issue", "pages", "doi_url"],
    "book": ["title", "year", "edition", "publisher", "isbn", "doi_url"],
    "website": ["title", "year", "site_name", "doi_url", "accessed"],
}

# human-readable labels for each field
# no i18n (can't write Chinese, also can't be bothered to mess with gettext ¯\_(ツ)_/¯)
FIELD_LABELS = {
    "title": "Title",
    "year": "Year",
    "journal_name": "Journal",
    "volume": "Volume",
    "issue": "Issue",
    "pages": "Pages",
    "edition": "Edition",
    "publisher": "Publisher",
    "isbn": "ISBN",
    "site_name": "Website name",
    "doi_url": "DOI or URL",
    "accessed": "Date accessed",
}

# fields that are stored as text in the database
TEXT_FIELDS = ["title", "year", "journal_name", "volume", "issue", "pages",
               "edition", "publisher", "isbn", "site_name", "doi_url"]


class User(UserMixin, db.Model):
    """
    User model for the application.
    """
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)

    # One-to-many relationship with Reference model (backref)
    # used to list all references for a user and delete them when the user is deleted
    references = db.relationship("Reference", backref="owner", lazy="dynamic",
                                 cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


@login_manager.user_loader
def load_user(user_id):
    """
    Boilerplate user loader for Flask-Login. Returns a User object or None if not found.
    """
    return db.session.get(User, int(user_id))


class Reference(db.Model):
    """
    Reference model for the application, the useful part of the app. 
    Each reference belongs to a user and has fields populated depending on its item type.

    Required fields `item_type`, `authors`, and `title` are marked non-nullable, everything else is optional.
    """
    __tablename__ = "refs"

    id = db.Column(db.Integer, primary_key=True)

    # FK to User model for ownership, indexed for faster queries
    user_id = db.Column(db.Integer, db.ForeignKey(
        "users.id"), nullable=False, index=True)

    item_type = db.Column(db.String(32), nullable=False,
                          default="journal_article")
    # authors are stored as a newline-separated string in the database,
    # but exposed as a list of strings in the app
    authors = db.Column(db.Text, nullable=False, default="")
    title = db.Column(db.Text, nullable=False)

    # optional fields for each item type, stored as text in the database
    # populated depending on the item type, but all are nullable to allow for missing data
    # field lengths set arbitrarly, extend if needed
    year = db.Column(db.String(16), default="")
    journal_name = db.Column(db.String(255), default="")
    volume = db.Column(db.String(32), default="")
    issue = db.Column(db.String(32), default="")
    pages = db.Column(db.String(32), default="")
    edition = db.Column(db.String(32), default="")
    publisher = db.Column(db.String(255), default="")
    isbn = db.Column(db.String(32), default="")
    site_name = db.Column(db.String(255), default="")
    doi_url = db.Column(db.String(512), default="")
    accessed = db.Column(db.Date, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(
        db.DateTime, default=datetime.now, onupdate=datetime.now)

    @property
    def author_list(self):
        """
        Helper property to return the authors as a list of strings, splitting on newlines and stripping whitespace.
        """
        return [a.strip() for a in (self.authors or "").splitlines() if a.strip()]

    def to_dict(self):
        """
        Convert the reference to a dictionary, including the authors as a list.
        """
        data = {"id": self.id, "item_type": self.item_type, "authors": self.author_list,
                "accessed": self.accessed}

        for field in TEXT_FIELDS:
            data[field] = getattr(self, field) or ""

        return data

    def update_from(self, data):
        """
        Update the reference from a dictionary of data, including the authors as a list.
        """
        self.item_type = data["item_type"]
        # store authors as a newline-separated string in the database
        self.authors = "\n".join(data["authors"])

        for field in TEXT_FIELDS:
            setattr(self, field, data.get(field, ""))

        # may explode if not a date object, but this is supposed to be caught in the form validation
        self.accessed = data.get("accessed")


def empty_reference(item_type="journal_article"):
    """
    Helper to create an empty reference dictionary for a given item type.
    """
    data = {field: "" for field in TEXT_FIELDS}
    data.update(item_type=item_type, authors=[], accessed=None)

    return data


def parse_reference_form(form):
    """
    Form validation and parsing for reference creation/editing. 

    Returns a tuple of (data, errors) where data is a dictionary of the parsed reference data and errors is a list of error messages.
    """
    errors = []
    item_type = form.get("item_type", "journal_article")

    # check 1: item type is valid, otherwise default to journal_article
    if item_type not in ITEM_TYPES:
        item_type = "journal_article"

    # initialize
    data = empty_reference(item_type)
    data["authors"] = [a.strip() for a in form.get(
        "authors", "").splitlines() if a.strip()]

    # get all field lengths, skip accessed date for now
    max_lengths = {c.name: c.type.length for c in Reference.__table__.columns
                   if getattr(c.type, "length", None)}
    for field in TYPE_FIELDS[item_type]:
        # skip "accessed" because it's a date
        if field == "accessed":
            continue
        value = form.get(field, "").strip()
        limit = max_lengths.get(field)

        # check 2: field length is within the limit, otherwise add an error
        if limit and len(value) > limit:
            errors.append(
                f"{FIELD_LABELS[field]} is too long (max {limit} characters).")

        # add the value to the data dictionary regardless of errors,
        # so the form can be re-rendered with the user's input preserved
        data[field] = value

    # check 3: validate "accessed" date if present
    if "accessed" in TYPE_FIELDS[item_type] and form.get("accessed"):
        try:
            data["accessed"] = date.fromisoformat(form["accessed"])
        except ValueError:
            errors.append("Date accessed is not a valid date.")

    # check 4: title is required
    if not data["title"]:
        errors.append("Title is required.")
    return data, errors
