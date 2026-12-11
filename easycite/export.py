"""
Export utility functions for formatting and exporting bibliographic data.

All of these are mostly self-explanatory, but see the docstrings for details.
"""

import re

from bibtexparser.bibdatabase import BibDatabase
from bibtexparser.bwriter import BibTexWriter
from flask import render_template

from .formatter import bibliography, bibliography_heading, split_name
from .textutils import *

BIBTEX_TYPES = {"journal_article": "article",
                "book": "book", "website": "misc"}


def to_txt(refs, style):
    """
    Format a list of references in the specified style, returning a plain text string.
    """
    lines = [bibliography_heading(style)] + [c.text()
                                             for c in bibliography(refs, style)]
    return "\n\n".join(lines) + "\n"


def to_html(refs, style):
    """
    Format a list of references in the specified style, returning an HTML string.
    """
    return render_template("export.html", heading=bibliography_heading(style),
                           citations=bibliography(refs, style))


def bibtex_key(ref, used):
    """
    Generate a unique bibtex key for a reference.
    """
    # the key is based on the first author's last name, the year,
    # and the first long word in the title.
    if ref["authors"]:
        last, first = split_name(ref["authors"][0])
        head = last if last is not None else first
    else:
        head = ref["title"]

    word = next((w for w in re.findall(
        r"[A-Za-z]+", ref["title"]) if len(w) > 3), "")

    # remove non-alphanumeric characters and convert to lowercase
    base = re.sub(r"[^A-Za-z0-9]", "", head).lower() + \
        (ref.get("year") or "") + word.lower()

    base = base or "ref"
    key, n = base, 1

    # ensure the key is unique by appending a number if necessary
    while key in used:
        n += 1
        key = f"{base}{n}"

    used.add(key)

    return key


def bibtex_author(name):
    """
    Format an author's name for use in a bibtex entry.
    """
    last, first = split_name(name)

    if last is None:
        return "{" + first + "}"

    return f"{last}, {first}" if first else last


def to_bibtex(refs):
    """
    Format a list of references as a bibtex string.
    """
    used = set()
    entries = []

    for ref in refs:
        # create a bibtex entry for each reference
        entry = {
            "ENTRYTYPE": BIBTEX_TYPES.get(ref["item_type"], "misc"),
            "ID": bibtex_key(ref, used),
            "title": ref["title"],
        }

        if ref["authors"]:
            entry["author"] = " and ".join(
                bibtex_author(a) for a in ref["authors"])
        if ref.get("year"):
            entry["year"] = ref["year"]

        # handle DOI and URL, preferring DOI if available
        url = doi_link(ref.get("doi_url", ""))
        if url.startswith("https://doi.org/"):
            entry["doi"] = url[len("https://doi.org/"):]
        elif url:
            entry["url"] = url

        # handle item-type-specific fields
        simple = {
            "journal_article": {"journal_name": "journal", "volume": "volume",
                                "issue": "number", "pages": "pages"},
            "book": {"publisher": "publisher", "edition": "edition", "isbn": "isbn"},
            "website": {"site_name": "howpublished"},
        }[ref["item_type"]]

        for field, bib_field in simple.items():
            if ref.get(field):
                value = ref[field]
                # for pages, replace single hyphens with double hyphens for bibtex
                entry[bib_field] = value.replace(
                    "-", "--") if field == "pages" else value

        if ref["item_type"] == "website" and ref.get("accessed"):
            entry["urldate"] = ref["accessed"].isoformat()

        entries.append(entry)

    # create a BibDatabase and write it to a string using BibTexWriter
    db = BibDatabase()
    db.entries = entries

    writer = BibTexWriter()
    writer.order_entries_by = None

    return writer.write(db)
