"""
Metadata lookup functions for fetching reference information from various sources.

This is the trickiest part of the whole thing, because there are so many different ways to get metadata from different sources. 
"""
import ipaddress
import re
import socket
from datetime import date
from urllib.parse import quote, urlparse

import requests
from bs4 import BeautifulSoup
from flask import current_app

from .models import empty_reference
from .textutils import *

MAX_PAGE_BYTES = 2 * 1024 * 1024

# known meta tags
DOI_TAGS = ["citation_doi", "dc.identifier"]
TITLE_TAGS = ["citation_title", "og:title", "twitter:title"]
SITENAME_TAGS = ["og:site_name", "application-name"]
AUTHOR_TAGS = ["citation_author", "author", "article:author"]
DATE_TAGS = ["citation_publication_date", "article:published_time", "date"]


# custom exception for metadata lookup errors
class MetadataError(Exception):
    pass


def detect_kind(query):
    """
    Detects the kind of metadata query based on the input string.
    Returns "doi", "isbn", "url", or None if the kind cannot be determined
    """
    q = query.strip()
    #  match doi pattern either via "doi:" prefix or via https://doi.org/ or https://dx.doi.org/ URLs
    if REGEX_DOI.match(q):
        return "doi"
    # try to match ISBN-10 or ISBN-13 with hyphens and spaces, and optional "ISBN" prefix
    if REGEX_ISBN.fullmatch(re.sub(r"[\s-]", "", q)):
        return "isbn"
    # match URL pattern starting with http:// or https://
    if REGEX_URL.match(q):
        return "url"

    return None


def lookup(query):
    """
    Dispatch the query to the appropriate metadata fetcher based on its kind.
    """
    kind = detect_kind(query)

    if kind == "doi":
        return fetch_doi(query)
    if kind == "isbn":
        return fetch_isbn(query)
    if kind == "url":
        return fetch_url(query)

    # if the kind is unsupported, raise an error
    raise MetadataError(
        "Enter a DOI (10.xxxx/...), an ISBN or a web address starting with http.")


def http_get(url, **kwargs):
    """
    Helper function to perform an HTTP GET request with a custom User-Agent and timeout.
    Raises MetadataError if the request fails.
    """

    # don't be an ass and set a proper User-Agent
    # TODO: ratelimit requests to avoid being blocked by the server
    headers = {"User-Agent": current_app.config["USER_AGENT"]}

    try:
        resp = requests.get(url, headers=headers, timeout=current_app.config["LOOKUP_TIMEOUT"],
                            **kwargs)
    except requests.RequestException:
        raise MetadataError(
            "Could not reach the metadata service. Try again later.")

    return resp


def fetch_doi(query):
    """
    Fetch metadata for a DOI using the CrossRef API.
    """
    # clean up to get just the standard DOI string
    # remove "doi:" prefix or DOI URL if present
    doi = REGEX_DOI.sub("", query.strip(), count=1)

    # ask CrossRef for the metadata in JSON format
    resp = http_get("https://api.crossref.org/works/" + quote(doi, safe="/"))
    if resp.status_code == 404:
        raise MetadataError("DOI not found in CrossRef.")
    if resp.status_code != 200:
        raise MetadataError("CrossRef returned an error.")

    msg = resp.json().get("message", {})

    # parse the metadata into a reference dictionary
    kind = msg.get("type", "")

    # collapse book/monograph/edited-book into "book" for our purposes
    data = empty_reference("book" if kind in (
        "book", "monograph", "edited-book") else "journal_article")

    # parse authors, which can be either a list of dicts with "given" and "family" keys,
    # or a list of dicts with a "name" key
    # this should be a DTO
    for a in msg.get("author", []):
        if a.get("family"):
            data["authors"].append(
                f"{a['family']}, {a['given']}" if a.get("given") else a["family"])
        elif a.get("name"):
            data["authors"].append(a["name"])

    # parse title cleaning up whitespace and combining multiple title parts
    data["title"] = " ".join((msg.get("title") or [""])[0].split())

    # if subtitle is present, append it to the title with a colon
    subtitle = (msg.get("subtitle") or [""])[0]
    if subtitle:
        data["title"] += ": " + subtitle

    # attempt to guess the year
    for key in ("published-print", "published-online", "issued"):
        parts = msg.get(key, {}).get("date-parts", [[None]])[0]
        if parts and parts[0]:
            data["year"] = str(parts[0])
            break

    # the rest of the fields are straightforward
    data["journal_name"] = (msg.get("container-title") or [""])[0]
    data["volume"] = msg.get("volume", "")
    data["issue"] = msg.get("issue", "")
    data["pages"] = msg.get("page", "")
    data["publisher"] = msg.get("publisher", "")
    data["isbn"] = (msg.get("ISBN") or [""])[0]
    data["doi_url"] = "https://doi.org/" + msg.get("DOI", doi)

    return data


def fetch_isbn(query):
    """
    Fetch metadata for an ISBN using Open Library or Google Books as a fallback.
    """
    # clean up the ISBN by removing spaces and hyphens
    # invalid ISBNs should have been caught by detect_kind() already
    isbn = re.sub(r"[\s-]", "", query)

    try:
        return fetch_isbn_openlibrary(isbn)
    except MetadataError:
        # don't catch this one
        return fetch_isbn_google(isbn)


def fetch_isbn_openlibrary(isbn):
    """
    Fetch metadata for an ISBN using the Open Library API.
    """
    key = "ISBN:" + isbn

    resp = http_get("https://openlibrary.org/api/books",
                    params={"bibkeys": key, "format": "json", "jscmd": "data"})

    info = resp.json().get(key) if resp.status_code == 200 else None
    if not info:
        raise MetadataError("ISBN not found in Open Library.")

    data = empty_reference("book")

    # parse authors, which is a list of dicts with "name" keys
    # try to normalize the names to "Last, First" format if possible
    data["authors"] = [flip_name(a["name"])
                       for a in info.get("authors", []) if a.get("name")]

    # parse title and subtitle, combining them with a colon if both are present
    data["title"] = info.get("title", "")
    if info.get("subtitle"):
        data["title"] += ": " + info["subtitle"]

    # attempt to guess the year from the publish_date field
    # this matches the first 4-digit number in the string, which may be wrong sometimes
    match = re.search(r"\d{4}", info.get("publish_date", ""))
    data["year"] = match.group(0) if match else ""

    # parse the rest of the fields, which are straightforward
    data["publisher"] = ", ".join(p["name"]
                                  for p in info.get("publishers", [])[:1])
    data["isbn"] = isbn
    return data


def fetch_isbn_google(isbn):
    """
    Fetch metadata for an ISBN using the Google Books API as a fallback.
    """
    resp = http_get("https://www.googleapis.com/books/v1/volumes",
                    params={"q": "isbn:" + isbn})

    if resp.status_code != 200:
        raise MetadataError(
            "ISBN not found, and Google Books is not available right now.")

    items = resp.json().get("items") or []

    # if this one fails, it means the ISBN was not found in either Open Library or Google Books
    if not items:
        raise MetadataError("ISBN not found in Open Library or Google Books.")

    info = items[0].get("volumeInfo", {})

    # similar to Open Library
    data = empty_reference("book")
    data["authors"] = [flip_name(a) for a in info.get("authors", [])]
    data["title"] = info.get("title", "")
    if info.get("subtitle"):
        data["title"] += ": " + info["subtitle"]

    # hopefully the published date is always starting with the year
    data["year"] = (info.get("publishedDate") or "")[:4]
    data["publisher"] = info.get("publisher", "")
    data["isbn"] = isbn
    return data


def check_host(url):
    """
    Check if a URL points to a public host.

    This is a security measure to prevent the app from being used to access internal network resources.
    """
    parsed = urlparse(url)

    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise MetadataError("Only http and https addresses are supported.")
    try:
        infos = socket.getaddrinfo(parsed.hostname, parsed.port or 443)
    except socket.gaierror:
        raise MetadataError("Could not resolve that address.")
    for info in infos:
        if not ipaddress.ip_address(info[4][0]).is_global:
            raise MetadataError("That address is not allowed.")


def html_meta(soup, *names):
    """
    Helper function to extract metadata from a BeautifulSoup object.
    It looks for meta tags with the given property or name attributes and returns the content of the first one found.
    """
    for name in names:
        tag = soup.find("meta", attrs={"property": name}) or soup.find(
            "meta", attrs={"name": name})
        if tag and tag.get("content"):
            return tag["content"].strip()
    return ""


def fetch_url(url):
    """
    Fetch metadata for a URL by scraping the page and looking for known meta tags.
    If a DOI is found in the meta tags, it will be used to fetch metadata from CrossRef instead.
    """
    # 5 redirects max, to avoid infinite loops
    for _ in range(5):
        check_host(url)
        resp = http_get(url, allow_redirects=False, stream=True)

        if resp.is_redirect:
            url = requests.compat.urljoin(
                url, resp.headers.get("Location", ""))
            continue
        break
    else:
        raise MetadataError("Too many redirects.")
    if resp.status_code != 200:
        raise MetadataError(f"The page returned HTTP {resp.status_code}.")
    if "html" not in resp.headers.get("Content-Type", ""):
        raise MetadataError("That address is not a web page.")

    body = resp.raw.read(MAX_PAGE_BYTES, decode_content=True)
    soup = BeautifulSoup(body, "html.parser")

    # try to find a DOI from the known meta tags
    doi = html_meta(soup, *DOI_TAGS)
    if doi and detect_kind(doi) == "doi":
        try:
            return fetch_doi(doi)
        except MetadataError:
            pass

    # extract metadata from the page using known meta tags,
    # falling back to the title and site name if necessary
    data = empty_reference("website")
    data["title"] = html_meta(soup, *TITLE_TAGS)
    if not data["title"] and soup.title and soup.title.string:
        data["title"] = soup.title.string.strip()

    data["site_name"] = html_meta(soup, *SITENAME_TAGS)

    author = html_meta(soup, *AUTHOR_TAGS)
    if author and not author.startswith("http"):
        data["authors"] = [flip_name(author)]

    # match anything that looks like a year, from 1500 to 2099
    published = html_meta(soup, *DATE_TAGS)
    match = re.search(r"\b(1[5-9]|20)\d{2}\b", published)
    if match:
        data["year"] = match.group(0)

    data["doi_url"] = url
    # set the accessed date to today, since we just looked it up
    data["accessed"] = date.today()

    return data
