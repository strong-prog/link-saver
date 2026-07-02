"""Link Saver — a tiny single-page tool to save URLs with auto-fetched titles.

Stack: Flask + SQLite. One file backend, one HTML template.
"""
import sqlite3
from datetime import datetime, timezone

import requests
from bs4 import BeautifulSoup
from flask import Flask, g, jsonify, render_template, request

app = Flask(__name__)
DB_PATH = "links.db"


# ── Database helpers ────────────────────────────────────────────────
def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS links (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            url       TEXT NOT NULL,
            title     TEXT,
            saved_at  TEXT NOT NULL,
            favourite INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    conn.commit()
    conn.close()


# ── Title fetching ──────────────────────────────────────────────────
def fetch_title(url: str) -> str:
    """Fetch the real <title> of the page at *url*.

    Returns a fallback string when the page can't be reached or has no title.
    """
    try:
        resp = requests.get(
            url,
            timeout=10,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/125.0.0.0 Safari/537.36"
                )
            },
        )
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        title = soup.title.string.strip() if soup.title and soup.title.string else None
        return title or url
    except Exception:
        return url


# ── Routes ──────────────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html")


@app.get("/api/links")
def list_links():
    db = get_db()
    rows = db.execute(
        "SELECT * FROM links ORDER BY id DESC"
    ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.post("/api/links")
def create_link():
    body = request.get_json(silent=True) or {}
    url = (body.get("url") or "").strip()
    if not url:
        return jsonify({"error": "url is required"}), 400

    # Basic normalisation — allow users to paste without a scheme.
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    title = fetch_title(url)
    saved_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    db = get_db()
    cur = db.execute(
        "INSERT INTO links (url, title, saved_at, favourite) VALUES (?, ?, ?, 0)",
        (url, title, saved_at),
    )
    db.commit()
    link = dict(db.execute(
        "SELECT * FROM links WHERE id = ?", (cur.lastrowid,)
    ).fetchone())
    return jsonify(link), 201


@app.delete("/api/links/<int:link_id>")
def delete_link(link_id: int):
    db = get_db()
    cur = db.execute("DELETE FROM links WHERE id = ?", (link_id,))
    db.commit()
    if cur.rowcount == 0:
        return jsonify({"error": "not found"}), 404
    return "", 204


@app.patch("/api/links/<int:link_id>/favourite")
def toggle_favourite(link_id: int):
    """Flip the favourite flag and return the updated row."""
    db = get_db()
    row = db.execute("SELECT * FROM links WHERE id = ?", (link_id,)).fetchone()
    if row is None:
        return jsonify({"error": "not found"}), 404
    new_val = 0 if row["favourite"] else 1
    db.execute(
        "UPDATE links SET favourite = ? WHERE id = ?", (new_val, link_id)
    )
    db.commit()
    return jsonify(dict(db.execute(
        "SELECT * FROM links WHERE id = ?", (link_id,)
    ).fetchone()))


if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=5000)
