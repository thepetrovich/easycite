"""
Text utility functions for formatting and manipulating text.

All of these are mostly self-explanatory, but see the docstrings for details.
"""

import re

# regular expressions for matching DOIs, ISBNs, and URLs
REGEX_DOI = re.compile(
    r"^(doi:\s*|https?://(dx\.)?doi\.org/)?10\.\d{4,}/\S+$", re.IGNORECASE)
REGEX_DOI_PREFIX = re.compile(r"^(doi:\s*|https?://(dx\.)?doi\.org/)", re.IGNORECASE)
# ISBN-10 or ISBN-13 with optional "ISBN" prefix
REGEX_ISBN = re.compile(r"(97[89])?\d{9}[\dXx]")
# URL starting with http:// or https://
REGEX_URL = re.compile(r"^https?://", re.IGNORECASE)

# small words that should not be capitalized in title case,
# unless they are the first or last word, or follow punctuation
SMALL_WORDS = {"a", "an", "the", "and", "but", "or", "nor", "for", "so", "yet", "as",
               "at", "by", "in", "of", "off", "on", "per", "to", "up", "via", "from",
               "into", "with", "over", "vs."}


def clean_doi(doi):
    """
    Clean a DOI string by removing any leading "doi:" or "https://doi.org/" 
    or "http://dx.doi.org/" prefixes, and stripping whitespace.
    """
    doi = doi.strip()
    doi = REGEX_DOI_PREFIX.sub("", doi)

    return doi


def doi_link(value):
    """
    Create a DOI link from a DOI string.
    """
    value = value.strip()
    if not value:
        return ""
    if not REGEX_DOI.match(value):
        return value
    doi = clean_doi(value)

    return f"https://doi.org/{doi}"


def flip_name(name):
    """
    Flip a name from "First Last" to "Last, First" format.
    If the name is already in "Last, First" format or contains a comma, it is returned unchanged.
    """
    name = name.strip()

    if "," in name or " " not in name:
        return name

    first, last = name.rsplit(" ", 1)

    return f"{last}, {first}"


def end_with(text, mark="."):
    """
    Ensure that the text ends with a punctuation mark (default is period).
    """
    text = text.strip()

    if not text or text[-1] in ".?!":
        return text

    return text + mark


def split_name(name):
    """
    Split a name into last and first components. If the name does not contain a comma, return (None, name).
    We store names in the database as "Last, First" for consistency.
    """
    if "," not in name:
        return None, name.strip()

    last, first = name.split(",", 1)

    return last.strip(), first.strip()


def initials(first):
    """
    Return the initials of a first name, e.g. "John A. B." -> "J.A.B."
    """
    out = []
    for part in re.split(r"[\s.]+", first):
        if part:
            out.append("-".join(p[0].upper() +
                       "." for p in part.split("-") if p))
    return " ".join(out)


def capitalize_word(word):
    """
    Capitalize the first letter of a word, unless it contains an uppercase letter after the first character.
        """
    for i, ch in enumerate(word):
        if ch.isalpha():
            if any(c.isupper() for c in word[i + 1:]):
                return word
            return word[:i] + ch.upper() + word[i + 1:]
    return word


def title_case(title):
    """
    Convert a title to title case, capitalizing the first and last words, and any words that are not small words.
    """
    words = title.split()
    out = []
    for i, word in enumerate(words):
        forced = i == 0 or i == len(
            words) - 1 or (out and out[-1][-1] in ":?!.")
        bare = word.strip("\"'()[]{},;:").lower()
        # if the word is a small word and not forced, lowercase it
        # otherwise, capitalize it
        if not forced and bare in SMALL_WORDS and not (len(bare) > 1 and word.isupper()):
            out.append(word.lower())
        else:
            out.append("-".join(capitalize_word(p) for p in word.split("-")))
    return " ".join(out)


def ordinal(n):
    """
    Convert a number to its ordinal form (e.g., 1st, 2nd, 3rd, 4th, etc.).
    """
    n = n.strip()
    if not n.isdigit():
        return n
    num = int(n)

    if 10 <= num % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(num % 10, "th")

    return f"{num}{suffix}"
