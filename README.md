# Link Saver

A tiny single-page tool to save URLs with auto-fetched page titles.

Paste a URL → the tool fetches the page's real `<title>` → saves it with a timestamp → you can delete links and mark favourites.

## How to run

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python3 app.py
```

Open http://127.0.0.1:5000 in your browser.

## Stack choice

**Flask + SQLite + vanilla HTML/JS.** I picked this because the task is small and focused — a single-page tool with four endpoints doesn't need a frontend framework or an ORM. Flask gives me routing and JSON in a few lines, SQLite persists to a file with zero config, and a single HTML template with inline JS avoids a build step entirely. If the project had to grow (auth, multiple users, tagging, search), I'd split the backend into blueprints, move to PostgreSQL, add a proper frontend framework, and introduce a migration tool like Alembic.

## Features

- ✅ Paste a URL and save it — title is fetched automatically from the page
- ✅ List of saved links with title, URL, and timestamp
- ✅ Delete a link
- ✅ Data persists across restarts (SQLite)
- ✅ Mark a link as favourite (★) and filter to show favourites only

## Files touched for the favourite feature

The favourite feature was built in from the start, but if it were added as a separate change it would touch:

1. **`app.py`** — added `favourite` column to the `links` table schema, added `PATCH /api/links/<id>/favourite` endpoint to toggle the flag.
2. **`templates/index.html`** — added the ★/☆ toggle button on each link, added the "Favourites only" checkbox filter, added `toggleFav()` function and filter logic in the render loop.

## Assumptions I made

- **Title fetching can fail gracefully.** If the URL is unreachable or has no `<title>` tag, the tool falls back to using the URL itself as the title rather than rejecting the save.
- **URLs without a scheme are auto-prefixed with `https://`.** Users often paste `example.com` without `https://`.
- **Single user, no auth.** The brief doesn't mention authentication, so I kept it simple.
- **SQLite is sufficient.** No need for a separate database server for this scale.

## What I'd improve with more time

- **Async title fetching** with a background queue (Celery/RQ) so the UI doesn't wait for slow sites.
- **URL deduplication** — warn or prevent saving the same URL twice.
- **Tags/folders** for organising links beyond just favourites.
- **Export/import** (JSON, CSV) for portability.
- **Rate limiting** on the POST endpoint to prevent abuse.
- **Tests** — at minimum, integration tests for each endpoint.

## What I deliberately left out

- **Authentication / multi-user support** — not in scope.
- **A frontend framework** — vanilla JS is enough for this size; adding React/Vue would be over-engineering.
- **Docker** — the app runs with two commands; containerisation would add complexity without value at this scale.

## Questions I would have asked

> "Should the tool support multiple users with separate link collections, or is it a single-user tool? And for the title-fetching — if a page is slow to respond or blocks bots, should we save the link immediately with a placeholder and retry in the background, or block the save until we have the title?"

## Project structure

```
link-saver/
├── app.py              # Flask backend — routes, DB, title fetching
├── templates/
│   └── index.html      # Single-page frontend
├── requirements.txt
├── REVIEW.md           # Part B: code review of the broken server.js
├── ai-prompts.md       # Key AI prompts used during development
├── .gitignore
└── README.md
```
