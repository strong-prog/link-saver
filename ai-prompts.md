# Key AI Prompts

These are the main prompts I used to direct the AI during development, lightly edited for readability.

---

## Prompt 1 — Backend scaffold

> I need a Flask app for a "link saver" tool. Requirements:
> - POST /api/links — accepts a URL, fetches the page's <title> using requests + BeautifulSoup, saves to SQLite with a timestamp. If the fetch fails, fall back to the URL as the title.
> - GET /api/links — returns all saved links, newest first.
> - DELETE /api/links/<id> — deletes a link by ID, returns 404 if not found.
> - SQLite table: id (autoincrement), url, title, saved_at, favourite (default 0).
> - init_db() creates the table if it doesn't exist.
> - Use Flask's g for connection management with teardown_appcontext.
> Give me a single app.py file.

## Prompt 2 — Frontend

> Build a single-page HTML template for a link saver tool. Vanilla JS, no frameworks.
> - Form with a URL input and a Save button.
> - On submit, POST to /api/links, show "Fetching title…" status, reload the list.
> - Render each link as a card: title (bold), URL (link), timestamp, and a Delete button.
> - Add a ★/☆ favourite toggle button on each card — PATCH /api/links/<id>/favourite.
> - Add a "Favourites only" checkbox that filters the list client-side.
> - Clean, minimal CSS. Max-width 640px, centered.
> - Escape HTML in user-provided content to prevent XSS.

## Prompt 3 — Code review (Part B)

> Review this Express.js snippet from a link saver app. It was written in a hurry and has several bugs planted on purpose. Find each bug, explain what input triggers it and what breaks, rank by severity, and provide corrected code:
>
> [pasted server.js snippet]
>
> Focus on: the DELETE handler, the POST handler's error handling, the regex for extracting <title>, and the file I/O at startup.

---

## How I used the AI

I directed the AI to generate the initial scaffold for each part, then reviewed and adjusted the output:

- **Backend:** The AI suggested using `requests.get` with a timeout and BeautifulSoup for title extraction. I added the graceful fallback (return URL as title on failure) and the URL scheme normalisation myself, since the AI's initial version would crash on schemeless URLs.
- **Frontend:** The AI produced a working template, but I caught that it wasn't escaping HTML in the title/URL fields — I added the `escapeHtml()` function to prevent XSS.
- **Code review:** The AI identified the inverted filter and missing try/catch, but initially missed the type mismatch between `Date.now()` (number) and `req.params.id` (string). I caught that on review and pointed it out — it's the compounding factor that makes the DELETE bug catastrophic rather than just wrong.
