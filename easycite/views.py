"""
All routes for the EasyCite web application. We use Flask blueprints to organize the code.

This is pretty much standard Flask code, with the exception of `apply_lookup` 
function which uses `easycite.lookup` module to fetch metadata from DOI and ISBN services.

Auth is handled by `flask_login` and the `current_user` object. The `login_required` 
decorator is used to protect routes that require authentication (also a standard setup).
"""

from flask import (Blueprint, Response, abort, flash, redirect, render_template, request,
                   session, url_for)
from flask_login import current_user, login_required

from . import db
from .export import to_bibtex, to_html, to_txt
from .formatter import STYLES, bibliography, bibliography_heading, format_reference, sort_key
from .lookup import MetadataError, lookup
from .models import (FIELD_LABELS, ITEM_TYPES, TYPE_FIELDS, Reference, empty_reference,
                     parse_reference_form)

bp = Blueprint("main", __name__)

SORTS = {"author": "Author", "title": "Title",
         "year": "Year", "added": "Recently added"}


@bp.app_context_processor
def globals_for_templates():
    """
    Pass through some global variables to templates, so we can use them in Jinja2 templates.
    """
    return {"STYLES": STYLES, "ITEM_TYPES": ITEM_TYPES, "FIELD_LABELS": FIELD_LABELS,
            "TYPE_FIELDS": TYPE_FIELDS}


def current_style():
    """
    Helper to get the current citation style from the session or request parameters.

    Valid returns are "apa" and "mla".
    """
    style = request.values.get("style")

    if style in STYLES:
        session["style"] = style

    # session is a flask object that persists across requests for the same
    # user (stored in a cookie)
    return session.get("style", "apa")


def get_own_reference(ref_id):
    """
    Helper to get a reference by ID with ownership check. 
    If the reference does not exist or does not belong to the current user, abort with 404.
    """
    ref = db.session.get(Reference, ref_id)

    # simple check to ensure the reference belongs to the current user
    if ref is None or ref.user_id != current_user.id:
        abort(404)

    return ref


@bp.route("/")
def index():
    """
    Home page, redirects to library if logged in.
    """
    if current_user.is_authenticated:
        return redirect(url_for("main.library"))

    # sample renderer uses the same code path as the library
    sample = {
        "item_type": "journal_article",
        "authors": ["Smith, John", "Doe, Jane"],
        "title": "Python applications in library science",
        "year": "2024",
        "journal_name": "Journal of Information Studies",
        "volume": "15",
        "issue": "2",
        "pages": "45-58",
        "doi_url": "10.1234/jis.2024.01",
    }

    return render_template("index.html", samples={s: format_reference(sample, s) for s in STYLES})


@bp.route("/library")
@login_required
def library():
    """
    The user's library page, displays user's saved references with search and sort functionality.
    """
    style = current_style()
    q = request.args.get("q", "").strip()
    item_type = request.args.get("type", "")
    sort = request.args.get("sort", "author")

    # One-to-many with References table, filter by current user and optional search parameters
    query = current_user.references

    if item_type in ITEM_TYPES:
        # Filter by item type if specified and valid
        query = query.filter(Reference.item_type == item_type)
    if q:
        # apply case-insensitive search across multiple text fields
        # ILIKE is SQL operator for case-insensitive pattern matching
        like = f"%{q}%"
        query = query.filter(db.or_(
            Reference.title.ilike(like), Reference.authors.ilike(like),
            Reference.journal_name.ilike(
                like), Reference.publisher.ilike(like),
            Reference.site_name.ilike(like), Reference.year.ilike(like),
        ))

    refs = query.all()

    # at last, apply sorting based on the selected sort option
    # we should probably move this to db query, but for now it's done in Python
    # it's not a big deal since the number of references is expected to be small
    if sort == "title":
        refs.sort(key=lambda r: r.title.lower())
    elif sort == "year":
        refs.sort(key=lambda r: r.year or "", reverse=True)
    elif sort == "added":
        refs.sort(key=lambda r: r.id, reverse=True)
    else:
        refs.sort(key=lambda r: sort_key(r.to_dict()))

    # prepare the rows for rendering, each row is a tuple of (Reference object, formatted citation)
    rows = [(r, format_reference(r.to_dict(), style)) for r in refs]
    total = current_user.references.count()

    return render_template("library.html", rows=rows, style=style, q=q, item_type=item_type,
                           sort=sort, sorts=SORTS, total=total)


def render_form(data, ref=None, errors=None, lookup_query=""):
    """
    Boilerplate to render the reference form template with the given data and errors.
    """
    previews = {}

    if data.get("title"):
        previews = {s: format_reference(data, s) for s in STYLES}

    return render_template("reference_form.html", data=data, ref=ref, errors=errors or [],
                           previews=previews, lookup_query=lookup_query)


def apply_lookup(data):
    """
    If the request has a "lookup" query parameter, attempt to fetch metadata for it.

    Returns a tuple of (data, query) where data is the updated reference data 
    and query is the original lookup query.
    """
    query = request.args.get("lookup", "").strip()

    if not query:
        return data, ""

    try:
        found = lookup(query)
    except MetadataError as e:
        flash(str(e), "danger")
        return data, query
    except Exception as e:
        # catch-all so that we don't throw around 500s
        flash(f"Error during lookup: {e}", "danger")
        return data, query

    flash("Metadata found. Check the fields below and save.", "success")
    return found, query


@bp.route("/references/new", methods=["GET", "POST"])
@login_required
def new_reference():
    """
    Route to create a new reference. Handles both GET (display form) and POST (submit form) requests.
    """
    if request.method == "POST":
        # form validation
        data, errors = parse_reference_form(request.form)

        if not errors:
            # persist the new reference to the database
            ref = Reference(user_id=current_user.id)
            ref.update_from(data)
            db.session.add(ref)
            db.session.commit()
            flash("Reference added.", "success")
            # if the user wants to add another reference, redirect to the new reference page
            if request.form.get("again"):
                return redirect(url_for("main.new_reference", type=data["item_type"]))

            return redirect(url_for("main.library"))

        return render_form(data, errors=errors)

    # GET request, display the form with optional lookup
    data = empty_reference(request.args.get("type", "journal_article"))
    if data["item_type"] not in ITEM_TYPES:
        data["item_type"] = "journal_article"
    data, query = apply_lookup(data)

    return render_form(data, lookup_query=query)


@bp.route("/references/<int:ref_id>/edit", methods=["GET", "POST"])
@login_required
def edit_reference(ref_id):
    """
    Route to edit an existing reference. Handles both GET (display form) and POST (submit form) requests.
    """
    # check ownership and existence of the reference first
    ref = get_own_reference(ref_id)
    if request.method == "POST":
        # form validation
        data, errors = parse_reference_form(request.form)

        if not errors:
            # auto-update changed fields and persist to the database
            ref.update_from(data)
            db.session.commit()
            flash("Reference updated.", "success")

            return redirect(url_for("main.library"))

        return render_form(data, ref=ref, errors=errors)

    # GET request, display the form with existing data and optional lookup
    data = ref.to_dict()
    if request.args.get("type") in ITEM_TYPES:
        data["item_type"] = request.args["type"]
    data, query = apply_lookup(data)

    return render_form(data, ref=ref, lookup_query=query)


@bp.route("/references/<int:ref_id>/delete", methods=["POST"])
@login_required
def delete_reference(ref_id):
    """
    Route to delete a reference. Only accepts POST requests for safety.
    """
    # check ownership and existence of the reference
    ref = get_own_reference(ref_id)

    db.session.delete(ref)
    db.session.commit()
    flash("Reference deleted.", "success")

    return redirect(url_for("main.library"))


@bp.route("/library/selected", methods=["POST"])
@login_required
def selected_action():
    """
    Handle actions on selected references in the library view. 
    Actions can be delete, export to txt, html, or bibtex.
    """
    style = current_style()
    action = request.form.get("action")

    # get the list of selected reference IDs from the form, filter out non-digit values
    ids = [int(i) for i in request.form.getlist("ids") if i.isdigit()]
    if not ids:
        flash("Select at least one reference first.", "warning")

        return redirect(url_for("main.library"))

    # check ownership and existence of all references
    refs = current_user.references.filter(Reference.id.in_(ids)).all()

    # mass delete
    if action == "delete":
        for ref in refs:
            # if one delete fails, nothing is committed to db, so we don't need to check for errors here
            db.session.delete(ref)
        db.session.commit()
        flash(f"Deleted {len(refs)} reference(s).", "success")

        return redirect(url_for("main.library"))

    # export actions
    data = [r.to_dict() for r in refs]
    if action == "txt":
        return download(to_txt(data, style), f"references-{style}.txt", "text/plain")
    if action == "html":
        return download(to_html(data, style), f"references-{style}.html", "text/html")
    if action == "bib":
        return download(to_bibtex(data), "references.bib", "application/x-bibtex")

    return render_template("bibliography.html", citations=bibliography(data, style),
                           heading=bibliography_heading(style), style=style, ids=ids)


def download(content, filename, mimetype):
    """
    Helper to return a Flask Response object for downloading content as a file.
    """
    return Response(content, mimetype=mimetype + "; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})
