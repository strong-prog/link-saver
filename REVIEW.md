# REVIEW.md - Part B: Code Review of `server.js`

## Summary

The snippet has **two critical bugs** (one destroys all data on every delete, the other crashes the app on first run), plus several moderate issues around error handling and input validation. Below is each bug, what it breaks, on what input, and the fix.

---

## Bugs found (ranked by severity)

### 🔴 1. DELETE wipes the entire database - **Critical**

**The code:**
```js
links = links.filter(l => l.id === req.params.id);
```

**Two compounding bugs:**

1. **Inverted filter logic.** `filter()` *keeps* elements where the predicate is true. This keeps the link matching the id and throws away everything else. It should be `!==` to keep everything *except* the one being deleted.

2. **Type mismatch.** `id: Date.now()` produces a **number** (`1700000000000`). `req.params.id` is always a **string** (`"1700000000000"`). Strict equality `===` between a number and a string is always `false`.

**Combined effect:** The predicate is always `false` → `filter` returns `[]` → the entire array is written to `links.json`. **Every DELETE request destroys all saved links.**

**Input that triggers it:** `DELETE /links/anything` - every single time.

**Fix:**
```js
app.delete('/links/:id', (req, res) => {
  const id = Number(req.params.id);
  const before = links.length;
  links = links.filter(l => l.id !== id);
  if (links.length === before) {
    return res.sendStatus(404);
  }
  fs.writeFileSync('links.json', JSON.stringify(links));
  res.sendStatus(204);
});
```

---

### 🔴 2. App crashes on first run if `links.json` doesn't exist - **Critical**

**The code:**
```js
let links = JSON.parse(fs.readFileSync('links.json'));
```

`fs.readFileSync` throws `ENOENT` if the file doesn't exist. On a fresh clone or new deployment, the app crashes immediately.

**Input that triggers it:** First run, no `links.json` present.

**Fix:**
```js
let links = [];
try {
  links = JSON.parse(fs.readFileSync('links.json'));
} catch (e) {
  if (e.code !== 'ENOENT') throw e;
}
```

---

### 🟠 3. POST crashes on any fetch failure or missing `<title>` - **High**

**The code:**
```js
const html = await fetch(url).then(r => r.text());
const title = html.match(/<title>(.*)<\/title>/)[1];
```

- `fetch(url)` throws on network errors, DNS failures, invalid URLs.
- `html.match(...)` returns `null` when there's no `<title>` tag. Accessing `[1]` on `null` throws `TypeError: Cannot read properties of null`.

There is no `try/catch` around the async handler. Express 4 does not catch rejected promises - the request hangs until timeout and the client gets no response.

**Input that triggers it:**
- `POST /links` with `{"url": "https://nonexistent-domain-xyz.com"}`
- `POST /links` with `{"url": "https://example.com"}` where the page has no `<title>`

**Fix:**
```js
app.post('/links', async (req, res) => {
  try {
    const { url } = req.body;
    if (!url) return res.status(400).json({ error: 'url is required' });

    const resp = await fetch(url);
    const html = await resp.text();
    const match = html.match(/<title[^>]*>([^<]*)<\/title>/i);
    const title = match ? match[1].trim() : url;

    const link = { id: Date.now(), url, title, savedAt: new Date().toISOString() };
    links.push(link);
    fs.writeFileSync('links.json', JSON.stringify(links, null, 2));
    res.status(201).json(link);
  } catch (err) {
    res.status(500).json({ error: 'Failed to fetch title', detail: err.message });
  }
});
```

---

### 🟡 4. No URL validation - **Medium**

`req.body.url` could be `undefined`, empty string, or not a URL. `fetch(undefined)` throws a `TypeError`.

**Input:** `POST /links` with `{}`, `{"url": ""}`, or `{"url": "not-a-url"}`.

**Fix:** Validate before fetching:
```js
if (!url || !/^https?:\/\//.test(url)) {
  return res.status(400).json({ error: 'A valid http(s) URL is required' });
}
```

---

### 🟡 5. Regex is fragile - **Medium**

`/<title>(.*)<\/title>/` has several issues:

| Issue | Example that breaks |
|---|---|
| No `i` flag - won't match `<TITLE>` | Pages with uppercase tags |
| `.*` is greedy - captures too much if multiple tags exist | `<title>Foo</title>...<title>Bar</title>` |
| No multiline support | Title content with newlines |
| Doesn't handle `<title attr="...">` | Pages with attributes on title tag |
| Doesn't strip whitespace | `"<title>  My Page  </title>"` → `"  My Page  "` |

**Fix:** Use `/i` flag, non-greedy match, and trim:
```js
const match = html.match(/<title[^>]*>([^<]*)<\/title>/i);
const title = match ? match[1].trim() : url;
```

---

### 🟢 6. Synchronous file I/O blocks the event loop - **Low**

`fs.writeFileSync` in request handlers blocks all other requests while writing. Fine for a toy, bad for production.

**Fix:** Use `fs.promises.writeFile` (async).

---

### 🟢 7. `savedAt` type inconsistency - **Low**

`new Date()` is a Date object in memory but serializes to a string in JSON. On restart, when read back from `links.json`, it's a string - not a Date. Code that later calls `.getTime()` or `.toISOString()` on it will fail.

**Fix:** Store as ISO string from the start: `savedAt: new Date().toISOString()`.

---

### 🟢 8. Cosmetic issues

- POST returns 200 instead of 201 Created.
- DELETE returns 200 even when nothing was deleted (should be 404).
- No `.gitignore` for `links.json` - runtime data shouldn't be in version control.
- No `app.listen` callback or graceful error handling.

---

## Corrected `server.js`

```js
const express = require('express');
const fs = require('fs');
const app = express();
app.use(express.json());

// Load links safely - default to [] if file doesn't exist yet.
let links = [];
try {
  links = JSON.parse(fs.readFileSync('links.json'));
} catch (e) {
  if (e.code !== 'ENOENT') throw e;
}

app.post('/links', async (req, res) => {
  try {
    const { url } = req.body;
    if (!url || !/^https?:\/\//.test(url)) {
      return res.status(400).json({ error: 'A valid http(s) URL is required' });
    }

    const resp = await fetch(url);
    const html = await resp.text();
    const match = html.match(/<title[^>]*>([^<]*)<\/title>/i);
    const title = match ? match[1].trim() : url;

    const link = {
      id: Date.now(),
      url,
      title,
      savedAt: new Date().toISOString(),
    };
    links.push(link);
    fs.writeFileSync('links.json', JSON.stringify(links, null, 2));
    res.status(201).json(link);
  } catch (err) {
    res.status(500).json({ error: 'Failed to fetch title', detail: err.message });
  }
});

app.delete('/links/:id', (req, res) => {
  const id = Number(req.params.id);
  const before = links.length;
  links = links.filter(l => l.id !== id);
  if (links.length === before) {
    return res.sendStatus(404);
  }
  fs.writeFileSync('links.json', JSON.stringify(links, null, 2));
  res.sendStatus(204);
});

app.listen(3000, () => console.log('Link Saver running on :3000'));
```

## Severity ranking

| # | Bug | Severity | Impact |
|---|---|---|---|
| 1 | DELETE wipes all data (inverted filter + type mismatch) | 🔴 Critical | Total data loss on every delete |
| 2 | Crash if `links.json` missing | 🔴 Critical | App won't start on fresh deploy |
| 3 | No error handling on POST | 🟠 High | Server hangs on bad URLs / missing titles |
| 4 | No URL validation | 🟡 Medium | Crashes on invalid input |
| 5 | Fragile title regex | 🟡 Medium | Misses titles on many real pages |
| 6 | Sync file I/O | 🟢 Low | Blocks event loop under load |
| 7 | Date type inconsistency | 🟢 Low | Breaks if code expects Date object |
| 8 | Cosmetic (status codes, etc.) | 🟢 Low | Bad practice, not a runtime bug |
