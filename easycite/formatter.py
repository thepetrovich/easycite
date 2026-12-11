"""
Formatter for creating citations in different styles.
"""
import re

from markupsafe import Markup, escape

from .textutils import *

# typographical characters
EN_DASH = "–"
LDQUO = "“"
RDQUO = "”"

STYLES = {"apa": "APA 7th", "mla": "MLA 9th"}

# month formats for APA and MLA styles
APA_MONTHS = ["January", "February", "March", "April", "May", "June", "July",
              "August", "September", "October", "November", "December"]
MLA_MONTHS = ["Jan.", "Feb.", "Mar.", "Apr.", "May", "June", "July",
              "Aug.", "Sept.", "Oct.", "Nov.", "Dec."]


class Citation:
    """
    Helper class to build a citation string with optional italic formatting.
    """

    def __init__(self):
        self.parts = []

    def add(self, text, italic=False):
        """
        Add a part to the citation, optionally italicized.
        """
        if text:
            self.parts.append((text, italic))

    def html(self):
        """
        Return the citation as an HTML string.
        """
        out = []
        for text, italic in self.parts:
            out.append(
                f"<i>{escape(text)}</i>" if italic else str(escape(text)))
        return Markup("".join(out))

    def text(self):
        return "".join(text for text, _ in self.parts)


def apa_name(name):
    """
    Format a name in APA style.
    """
    last, first = split_name(name)

    if last is None:
        return first

    return f"{last}, {initials(first)}" if first else last


def mla_name(name, inverted):
    """
    Format a name in MLA style, optionally inverted (Last, First).
    """
    last, first = split_name(name)

    if last is None or not first:
        return last or first

    return f"{last}, {first}" if inverted else f"{first} {last}"


def apa_authors(authors):
    """
    Format a list of authors in APA style.
    """
    names = [apa_name(a) for a in authors]

    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]}, & {names[1]}"
    if len(names) <= 20:
        return ", ".join(names[:-1]) + ", & " + names[-1]

    # long list of authors is truncated with ". . ." after the 20th author
    return ", ".join(names[:19]) + ", . . . " + names[-1]


def mla_authors(authors):
    """
    Format a list of authors in MLA style.
    """
    # mostly self-explanatory
    if not authors:
        return ""
    if len(authors) == 1:
        return mla_name(authors[0], True)
    if len(authors) == 2:
        return f"{mla_name(authors[0], True)}, and {mla_name(authors[1], False)}"

    return f"{mla_name(authors[0], True)}, et al"


def edition_text(edition):
    """
    Format an edition string for a book in APA or MLA style.
    """
    edition = edition.strip()

    if not edition:
        return ""
    if re.search(r"ed\.?$", edition, re.IGNORECASE):
        return end_with(edition)

    return f"{ordinal(edition)} ed."


def page_range(pages):
    """
    Format a page range for a journal article in APA or MLA style.
    """
    return re.sub(r"\s*[-–—]+\s*", EN_DASH, pages.strip())


def mla_link(value):
    """
    Create a link for MLA style, which should not include the "https://" prefix.
    """
    url = doi_link(value)
    if url.startswith("https://doi.org/"):
        return url

    return re.sub(r"^https?://", "", url)


def apa(ref):
    """
    Format a reference in APA style. 

    ref is a dictionary in the format returned by Reference.to_dict(),
    including "authors" as a list of strings.
    """
    c = Citation()

    authors = apa_authors(ref["authors"])
    year = ref.get("year") or "n.d."
    title = ref["title"].strip()
    kind = ref["item_type"]
    # italicize everything except journal articles, which have the journal name italicized instead
    italic_title = kind != "journal_article"

    if authors:
        c.add(end_with(authors) + " ")
        c.add(f"({year}). ")

    # add the title, italicized if appropriate
    if italic_title:
        c.add(title.rstrip("."), True)
        if kind == "book" and ref.get("edition"):
            c.add(f" ({edition_text(ref['edition'])})")
        c.add("" if title[-1] in "?!" else ".")
        c.add(" ")
    else:
        c.add(end_with(title) + " ")
    if not authors:
        c.add(f"({year}). ")

    # add the container and other elements depending on the item type
    if kind == "journal_article":
        journal = ref.get("journal_name", "")
        # very annoying
        if journal:
            c.add(journal, True)
            if ref.get("volume"):
                c.add(", ")
                c.add(ref["volume"], True)
            if ref.get("issue"):
                c.add(f"({ref['issue']})")
            if ref.get("pages"):
                c.add(", " + page_range(ref["pages"]))
            c.add(". ")
    elif kind == "book":
        if ref.get("publisher"):
            c.add(end_with(ref["publisher"]) + " ")
    elif kind == "website":
        site = ref.get("site_name", "")
        if site and site != authors:
            c.add(end_with(site) + " ")

    url = doi_link(ref.get("doi_url", ""))
    if url:
        c.add(url)

    # remove trailing whitespace from the last part
    c.parts[-1] = (c.parts[-1][0].rstrip(), c.parts[-1][1])

    return c


def mla_date(d):
    """
    Format a date for MLA style as "day month year", e.g. "5 Mar. 2021".
    """
    return f"{d.day} {MLA_MONTHS[d.month - 1]} {d.year}"


def mla(ref):
    """
    Format a reference in MLA style.

    ref is a dictionary in the format returned by Reference.to_dict(),
    including "authors" as a list of strings.
    """
    c = Citation()
    authors = mla_authors(ref["authors"])
    title = title_case(ref["title"].strip())
    kind = ref["item_type"]

    if authors:
        c.add(end_with(authors) + " ")

    if kind == "book":
        c.add(title.rstrip("."), True)
        c.add("" if title[-1] in "?!" else ".")
        c.add(" ")
    else:
        c.add(LDQUO + end_with(title) + RDQUO + " ")

    # MLA is a bit different from APA in that the container (journal name, website name, etc.)
    # is italicized, and the other elements are not
    # but also more straightforward in that we don't have to worry about punctuation and spacing between the elements
    container = None
    elements = []
    if kind == "journal_article":
        container = ref.get("journal_name")
        if ref.get("volume"):
            elements.append(f"vol. {ref['volume']}")
        if ref.get("issue"):
            elements.append(f"no. {ref['issue']}")
        if ref.get("year"):
            elements.append(ref["year"])
        if ref.get("pages"):
            pages = page_range(ref["pages"])
            elements.append(("pp. " if EN_DASH in pages else "p. ") + pages)
    elif kind == "book":
        if ref.get("edition"):
            elements.append(edition_text(ref["edition"]))
        if ref.get("publisher"):
            elements.append(ref["publisher"])
        if ref.get("year"):
            elements.append(ref["year"])
    elif kind == "website":
        container = ref.get("site_name")
        if ref.get("year"):
            elements.append(ref["year"])

    url = mla_link(ref.get("doi_url", ""))
    if url:
        elements.append(url)

    if container:
        c.add(title_case(container), True)
        c.add(", " if elements else ". ")

    # elements are separated by commas, and the last element ends with a period
    if elements:
        c.add(end_with(", ".join(elements)) + " ")

    if kind == "website" and ref.get("accessed"):
        c.add(f"Accessed {mla_date(ref['accessed'])}.")

    # remove trailing whitespace from the last part
    c.parts[-1] = (c.parts[-1][0].rstrip(), c.parts[-1][1])
    return c


def format_reference(ref, style="apa"):
    """
    Dispatch to the appropriate formatter based on the style.

    Defaults to APA style if the style is not recognized.
    """
    return mla(ref) if style == "mla" else apa(ref)


def sort_key(ref):
    """
    Return a tuple that can be used to sort references in a bibliography.
    """
    if ref["authors"]:
        last, first = split_name(ref["authors"][0])
        head = last if last is not None else first
    else:
        head = re.sub(r"^(the|a|an)\s+", "",
                      ref["title"].strip(), flags=re.IGNORECASE)

    return (head.lower(), ref.get("year") or "", ref["title"].lower())


def bibliography(refs, style="apa"):
    """
    Format a list of references in the specified style, returning a list of Citation objects.
    """
    return [format_reference(r, style) for r in sorted(refs, key=sort_key)]


def bibliography_heading(style):
    """
    Return the appropriate heading for a bibliography in the specified style.
    """
    return "Works Cited" if style == "mla" else "References"
