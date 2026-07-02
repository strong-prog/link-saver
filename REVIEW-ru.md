# REVIEW.md - Часть B: Код-ревью `server.js`

## Краткое резюме

В фрагменте **два критических бага** (один уничтожает все данные при каждом удалении, другой роняет приложение при первом запуске), плюс несколько средних проблем с обработкой ошибок и валидацией входных данных. Ниже - каждый баг, что он ломает, на каких входных данных и исправление.

---

## Найденные баги (по серьёзности)

### 🔴 1. DELETE уничтожает всю базу данных - Критический

**Код:**
```js
links = links.filter(l => l.id === req.params.id);
```

**Две накладывающиеся ошибки:**

1. **Инвертированная логика filter.** `filter()` *оставляет* элементы, для которых предикат истинен. Этот код оставляет ссылку, совпадающую с id, и выбрасывает всё остальное. Должно быть `!==`, чтобы оставить всё *кроме* удаляемой.

2. **Несовпадение типов.** `id: Date.now()` создаёт **число** (`1700000000000`). `req.params.id` - всегда **строка** (`"1700000000000"`). Строгое равенство `===` между числом и строкой всегда `false`.

**Совместный эффект:** Предикат всегда `false` → `filter` возвращает `[]` → пустой массив записывается в `links.json`. **Каждый DELETE-запрос уничтожает все сохранённые ссылки.**

**Входные данные, вызывающие баг:** `DELETE /links/anything` - срабатывает каждый раз.

**Исправление:**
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

### 🔴 2. Приложение падает при первом запуске, если `links.json` не существует - Критический

**Код:**
```js
let links = JSON.parse(fs.readFileSync('links.json'));
```

`fs.readFileSync` выбрасывает `ENOENT`, если файла нет. При свежем клонировании или новом деплое приложение падает мгновенно.

**Входные данные, вызывающие баг:** Первый запуск, отсутствие `links.json`.

**Исправление:**
```js
let links = [];
try {
  links = JSON.parse(fs.readFileSync('links.json'));
} catch (e) {
  if (e.code !== 'ENOENT') throw e;
}
```

---

### 🟠 3. POST падает при любой ошибке fetch или отсутствии `<title>` - Высокий

**Код:**
```js
const html = await fetch(url).then(r => r.text());
const title = html.match(/<title>(.*)<\/title>/)[1];
```

- `fetch(url)` выбрасывает исключение при сетевых ошибках, сбоях DNS, невалидных URL.
- `html.match(...)` возвращает `null`, когда на странице нет тега `<title>`. Обращение `[1]` к `null` выбрасывает `TypeError: Cannot read properties of null`.

В обработчике нет `try/catch`. Express 4 не ловит отклонённые промисы - запрос зависает до таймаута, клиент не получает ответа.

**Входные данные, вызывающие баг:**
- `POST /links` с `{"url": "https://nonexistent-domain-xyz.com"}`
- `POST /links` с `{"url": "https://example.com"}` где у страницы нет `<title>`

**Исправление:**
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

### 🟡 4. Нет валидации URL - Средний

`req.body.url` может быть `undefined`, пустой строкой или вовсе не URL. `fetch(undefined)` выбрасывает `TypeError`.

**Входные данные:** `POST /links` с `{}`, `{"url": ""}`, или `{"url": "not-a-url"}`.

**Исправление:** Валидировать до запроса:
```js
if (!url || !/^https?:\/\//.test(url)) {
  return res.status(400).json({ error: 'A valid http(s) URL is required' });
}
```

---

### 🟡 5. Хрупкое регулярное выражение - Средний

`/<title>(.*)<\/title>/` имеет несколько проблем:

| Проблема | Пример, который ломается |
|---|---|
| Нет флага `i` - не совпадёт с `<TITLE>` | Страницы с тегами в верхнем регистре |
| `.*` жадное - захватывает лишнее при нескольких тегах | `<title>Foo</title>...<title>Bar</title>` |
| Нет поддержки многострочности | Заголовок с переносами строк |
| Не обрабатывает `<title attr="...">` | Страницы с атрибутами у тега title |
| Не удаляет пробелы | `"<title>  Моя страница  </title>"` → `"  Моя страница  "` |

**Исправление:** флаг `i`, нежадный поиск и trim:
```js
const match = html.match(/<title[^>]*>([^<]*)<\/title>/i);
const title = match ? match[1].trim() : url;
```

---

### 🟢 6. Синхронный файловый I/O блокирует event loop - Низкий

`fs.writeFileSync` в обработчиках запросов блокирует все остальные запросы на время записи. Для демо терпимо, для прода неприемлемо.

**Исправление:** Использовать `fs.promises.writeFile` (асинхронно).

---

### 🟢 7. Несогласованность типа `savedAt` - Низкий

`new Date()` - это объект Date в памяти, но сериализуется в строку в JSON. При перезапуске, когда данные читаются из `links.json`, это строка, а не Date. Код, который позже вызовет `.getTime()` или `.toISOString()` на этом значении, упадёт.

**Исправление:** Сохранять как ISO-строку с самого начала: `savedAt: new Date().toISOString()`.

---

### 🟢 8. Косметические проблемы

- POST возвращает 200 вместо 201 Created.
- DELETE возвращает 200, даже если ничего не удалено (должен быть 404).
- Нет `.gitignore` для `links.json` - runtime-данные не должны быть под версионным контролем.
- Нет колбэка у `app.listen` и нет обработки ошибок при старте.

---

## Исправленный `server.js`

```js
const express = require('express');
const fs = require('fs');
const app = express();
app.use(express.json());

// Загрузка ссылок с безопасной обработкой отсутствующего файла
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

## Таблица серьёзности

| # | Баг | Серьёзность | Последствия |
|---|---|---|---|
| 1 | DELETE стирает все данные (инвертированный filter + несовпадение типов) | 🔴 Критическая | Полная потеря данных при каждом удалении |
| 2 | Падение при отсутствии `links.json` | 🔴 Критическая | Приложение не запускается на свежем деплое |
| 3 | Нет обработки ошибок в POST | 🟠 Высокая | Сервер зависает на битых URL / страницах без title |
| 4 | Нет валидации URL | 🟡 Средняя | Падение на невалидном вводе |
| 5 | Хрупкий regex для title | 🟡 Средняя | Не находит заголовки на многих реальных страницах |
| 6 | Синхронный файловый I/O | 🟢 Низкая | Блокирует event loop под нагрузкой |
| 7 | Несогласованность типа Date | 🟢 Низкая | Ломается, если код ожидает объект Date |
| 8 | Косметика (коды ответов и т.д.) | 🟢 Низкая | Плохая практика, не runtime-баг |
