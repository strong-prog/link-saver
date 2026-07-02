# Key AI Prompts

Prompts that actually moved the work forward. Not polished specs - just what I typed.

---

## Prompt 1 - Kickoff

> задача: /home/strong/Загрузки/Link-Saver_Candidate-Brief.pdf

That's it. I didn't write a spec. I gave the AI the PDF and let it read and understand the
requirements itself. It parsed both parts (build the tool + review the snippet), proposed
Flask + SQLite + vanilla JS. I agreed and told it to go.

---

## Prompt 2 - Backend

> сделай flask приложение для сохранения ссылок. post /api/links принимает url, сам
> вытаскивает title страницы через requests и beautifulsoup, сохраняет в sqlite с датой.
> get /api/links возвращает список, delete /api/links/id удаляет. если fetch падает или
> нет title - пусть возвращает сам url как заголовок. если url без схемы - добавь https://.
> init_db создаёт таблицу если нет. используй flask.g для соединения. всё в одном файле.

The AI delivered the scaffold in one shot. I didn't need a second pass on the backend - the
code worked as-is. The fallback behavior and URL normalisation were in the prompt upfront, not
added later.

---

## Prompt 3 - Frontend

> собери html страницу, без фреймворков. форма с полем url и кнопкой save. список карточек:
> заголовок, ссылка, дата, кнопка удаления. звездочка избранного и фильтр. чистый
> минимальный css

The AI produced a working template with the structure, PATCH logic, and filter. One thing I
caught on review: user-supplied titles and URLs weren't escaped - XSS vector. I didn't bother
with another prompt; I added `escapeHtml()` by hand through textContent. Faster than explaining
to the AI what to fix.

---

## Prompt 4 - Code review (Part B)

> проревьюй этот server.js. он написан специально с багами. найди всё, объясни что и на
> каких входных данных ломается, раскидай по критичности, дай исправленный код
>
> [pasted the broken server.js snippet]

The AI found the inverted filter, missing try/catch, fragile regex, and sync I/O. But it
missed the type mismatch: `Date.now()` returns a number, `req.params.id` is always a string,
so `===` is always `false`. That's why the DELETE bug doesn't just delete the wrong link - it
destroys the entire database every time. I found that during my own review and wrote it into
REVIEW.md. The AI's corrected version used `Number()` which works, but didn't name the problem.

---

## How it actually went

1. One prompt to start: the PDF path.
2. AI read it, understood both parts, scaffolded the backend in one shot.
3. One prompt for the frontend. Got 90% there.
4. Manual review pass: XSS fix done by hand, because reading and fixing directly was faster
   than describing the fix to the AI.
5. One prompt for the code review. AI got the big bugs but missed the type mismatch - proof
   I actually read the code, not just copy-pasted the output.
