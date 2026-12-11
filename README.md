# EasyCite

APA 7th / MLA 9th citation formatter and reference manager (Flask + SQLAlchemy).

## Local run

```
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt
.venv/Scripts/python app.py          # http://127.0.0.1:8080, SQLite in instance/
```

No tests (can't be bothered to write them, sorry). You can run `python -m easycite.lookup` to test the DOI/ISBN lookup.

The app should work on any platform. Production deployment was tested on beget.com shared hosting (Python 3.11, Passenger), works with MySQL 8.whatever. The app is small and should run fine on a $1/month shared hosting plan.

See the demo: https://easycite.jfkerman.me/

## Production deployment

1. Upload the project to the site directory (next to `public_html`).
2. `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`
3. Copy `instance.example/config.py` to `instance/config.py`, set `SECRET_KEY` and the MySQL URI.
4. `passenger_wsgi.py` re-executes itself with `.venv/bin/python`. Tables are created on first start automatically.
5. Restart: `touch tmp/restart.txt`.

## Warning about .htaccess
Beget deploy tool in its infinite wisdom places everything in public_html, and does not set up .htaccess for you. Add this if you don't want to leak all your credentials:

```
RewriteEngine On
RewriteRule ^(easycite|venv)(/|$) - [F,L]
RewriteRule \.(py|pyc|db|cfg|ini)$ - [F,L]
```

## Layout

- `easycite/models.py` - users and references, form parsing
- `easycite/formatter.py` - APA/MLA formatting
- `easycite/lookup.py` - DOI (CrossRef), ISBN (Open Library, Google Books), URL metadata
- `easycite/export.py` - .txt, .html and .bib export
- `easycite/views.py`, `easycite/auth.py` - routes
