# Developer Landing — Backend API с AI-интеграцией

Backend-сервис для лендинг-презентации разработчика: REST API для формы обратной связи
с валидацией, файловым rate limiting, AI-анализом обращений (тональность + классификация),
e-mail уведомлениями и файловым хранением логов/статистики. В комплекте — простой
статический фронтенд (лендинг с формой), который обращается к этому API.

Тестовое задание выполнено на **Python 3.11+ / FastAPI**.

---

## Содержание

1. [Как запустить проект](#1-как-запустить-проект)
2. [Стек технологий](#2-стек-технологий)
3. [Архитектура](#3-архитектура)
4. [Реализация API](#4-реализация-api)
5. [AI-интеграция](#5-ai-интеграция)
6. [Что сделано с помощью AI](#6-что-сделано-с-помощью-ai)
7. [Хранение данных](#7-хранение-данных)
8. [Postman / curl примеры](#8-postman--curl-примеры)
9. [Деплой](#9-деплой)

---

## 1. Как запустить проект

### Вариант A — локально (venv)

Требования: Python 3.11+ (проверено на 3.14).

```bash
cd backend
python -m venv .venv

# Windows
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate

pip install -r requirements.txt

# Настройка переменных окружения
copy .env.example .env        # Windows
# cp .env.example .env        # Linux / macOS

# Запуск сервера
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

После запуска:

- Лендинг с формой: **http://localhost:8000/**
- Swagger UI: **http://localhost:8000/docs**
- ReDoc: **http://localhost:8000/redoc**
- OpenAPI JSON: **http://localhost:8000/openapi.json**

### Вариант B — Docker / docker-compose

Требования: Docker + Docker Compose.

```bash
cd backend
copy .env.example .env   # заполните нужные значения (см. ниже)
cd ..
docker compose up --build
```

Сервис будет доступен на `http://localhost:8000`. Каталоги `backend/data` и `backend/logs`
смонтированы как volume — данные и логи переживают перезапуск контейнера.

### Переменные окружения

Все настройки читаются из `backend/.env` (шаблон — `backend/.env.example`). Ключевые группы:

| Группа | Переменные | Назначение |
|---|---|---|
| Приложение | `APP_ENV`, `APP_HOST`, `APP_PORT`, `CORS_ORIGINS` | окружение, адрес, разрешённые CORS-origin'ы |
| Логирование | `LOG_LEVEL`, `LOG_DIR`, `LOG_MAX_BYTES`, `LOG_BACKUP_COUNT` | путь и ротация лог-файлов |
| Хранилище | `DATA_DIR` | каталог для файлового хранилища (JSON/JSONL) |
| Rate limiting | `RATE_LIMIT_MAX_REQUESTS`, `RATE_LIMIT_WINDOW_SECONDS` | лимит запросов на IP |
| AI (OpenAI) | `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_TIMEOUT_SECONDS` | ключ и модель OpenAI; **пустой ключ → автоматический fallback** |
| SMTP | `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `OWNER_EMAIL` | отправка почты; **не настроено → письма только логируются** |

Сервис **полностью работоспособен без единого внешнего ключа** — просто не заполняйте
`OPENAI_API_KEY` и `SMTP_*`, всё остальное продолжит работать (graceful degradation).

### Тесты

```bash
cd backend
pytest -v
```

19 тестов покрывают валидацию, rate limiting, AI fallback, health/metrics эндпоинты.

---

## 2. Стек технологий

| Категория | Выбор | Почему |
|---|---|---|
| Язык | Python 3.11+ | быстрая разработка, богатая экосистема для AI-интеграций |
| Web-фреймворк | **FastAPI** | из коробки даёт OpenAPI/Swagger, асинхронность, декларативную валидацию через Pydantic, отличную производительность и DI-контейнер (`Depends`) |
| Валидация | **Pydantic v2** + `email-validator` + `phonenumbers` | типобезопасная валидация с понятными сообщениями об ошибках, строгая проверка email и телефона (реальные, "дозваниваемые" номера, а не просто похожая на номер строка) |
| Сервер | **Uvicorn** | ASGI-сервер, рекомендуемый для FastAPI |
| Конфигурация | **pydantic-settings** | типизированное чтение `.env`, единая точка правды по конфигу |
| AI | **OpenAI API** (`gpt-4o-mini` по умолчанию) | наиболее распространённый провайдер, дешёвая и быстрая модель достаточна для классификации/тональности |
| Почта | `smtplib` (стандартная библиотека) | никаких лишних зависимостей для простой задачи отправки письма через SMTP |
| Хранение | Файловая система (JSON / JSON-Lines) | по условиям задания БД не обязательна; файлового хранилища достаточно для логов, rate-limit и статистики небольшого лендинга |
| Тесты | `pytest`, `TestClient` (Starlette) | стандарт для FastAPI-проектов |
| Контейнеризация | Docker / docker-compose | воспроизводимый локальный запуск и готовность к деплою на любой Docker-хостинг |
| Фронтенд | Чистый HTML/CSS/JS (без сборщиков) | тестовое задание backend-ориентированное; простой статический лендинг достаточен, чтобы показать полный цикл запрос → API → ответ |

---

## 3. Архитектура

### Структура проекта

```
testTask/
├── backend/
│   ├── app/
│   │   ├── main.py                  # точка входа: FastAPI app, CORS, middleware, error handlers
│   │   ├── api/
│   │   │   ├── deps.py              # composition root — сборка зависимостей (DI)
│   │   │   └── routes/
│   │   │       ├── contact.py       # POST /api/contact
│   │   │       ├── health.py        # GET  /api/health
│   │   │       └── metrics.py       # GET  /api/metrics
│   │   ├── schemas/                 # Pydantic-модели (запросы/ответы, валидация)
│   │   │   ├── contact.py
│   │   │   ├── health.py
│   │   │   ├── metrics.py
│   │   │   └── common.py
│   │   ├── services/                # бизнес-логика (Controllers → Services)
│   │   │   ├── contact_service.py   # оркестрация полного цикла обращения
│   │   │   ├── ai_service.py        # AI-анализ + heuristic fallback
│   │   │   ├── email_service.py     # отправка писем (SMTP)
│   │   │   └── rate_limiter.py      # бизнес-правило лимита запросов
│   │   ├── repositories/            # доступ к данным (Services → Repositories)
│   │   │   ├── base.py              # потокобезопасный JSON/JSONL файловый стор
│   │   │   ├── contact_repository.py
│   │   │   ├── metrics_repository.py
│   │   │   └── rate_limit_repository.py
│   │   ├── core/                    # инфраструктура
│   │   │   ├── config.py            # Settings (pydantic-settings)
│   │   │   ├── logging.py           # настройка логирования (ротация файлов)
│   │   │   ├── middleware.py        # логирование запросов, X-Request-ID
│   │   │   ├── error_handlers.py    # глобальный обработчик ошибок
│   │   │   └── exceptions.py        # иерархия доменных исключений
│   │   └── utils/
│   │       └── sanitization.py      # очистка пользовательского текста
│   ├── tests/                       # pytest: unit + интеграционные тесты
│   ├── data/                        # файловое хранилище (создаётся автоматически)
│   ├── logs/                        # логи (создаются автоматически)
│   ├── requirements.txt
│   ├── Dockerfile
│   ├── pytest.ini
│   └── .env.example
├── frontend/                        # статический лендинг с формой обратной связи
│   ├── index.html
│   └── assets/{styles.css,script.js}
├── docker-compose.yml
├── postman_collection.json
└── README.md
```

### Паттерны проектирования

- **Слоистая архитектура** (Controllers → Services → Repositories), как и требовалось в задании:
  - **`api/routes/*`** (controllers) — тонкий адаптер HTTP: разбор запроса, вызов сервиса,
    формирование ответа. Никакой бизнес-логики.
  - **`services/*`** — вся бизнес-логика: `ContactService` оркестрирует полный цикл
    (rate limit → санитизация → AI → сохранение → письма → метрики), делегируя частные
    задачи специализированным сервисам (`AIService`, `EmailService`, `RateLimiterService`).
  - **`repositories/*`** — единственный слой, который знает о файловой системе. Если позже
    понадобится перейти на БД, меняется только этот слой.
- **Dependency Injection** через FastAPI `Depends` + `functools.lru_cache` (`api/deps.py`
  — composition root): каждый сервис создаётся один раз и внедряется в роуты, что упрощает
  тестирование (легко подменить зависимость в тестах).
- **Graceful degradation / fallback** как сквозной архитектурный принцип: `AIService` и
  `EmailService` никогда не "роняют" основной запрос — при сбое внешнего провайдера они
  логируют проблему и возвращают безопасный результат по умолчанию.
- **Единый формат ошибок** (`core/error_handlers.py`): все ошибки (валидация, rate limit,
  доменные исключения, неожиданные исключения) нормализуются в один JSON-конверт
  `{success, error: {code, message, details}, request_id}`.
- **Атомарная запись в файлы** (`repositories/base.py`): запись во временный файл +
  `os.replace`, под `threading.Lock` — защита от гонок и повреждения файла при
  параллельных запросах в рамках одного процесса.

### Почему такие технологические решения

- **FastAPI vs Flask/Django**: FastAPI даёт готовую OpenAPI-документацию и валидацию через
  типы Python "из коробки" — это напрямую закрывает требования задания (Swagger + валидация)
  с минимумом кода, оставляя больше времени на архитектуру и AI-интеграцию.
- **Файлы vs БД**: задание явно не требует БД. Файловое JSON/JSONL-хранилище с атомарной
  записью и локом полностью закрывает требования (логи, rate limiting, статистика) для
  нагрузки лендинга и упрощает деплой (нет внешней БД).
- **Один AI-вызов на два признака**: вместо двух отдельных запросов к OpenAI (тональность +
  классификация) используется один структурированный JSON-ответ — это снижает задержку и
  стоимость вдвое без потери качества.

---

## 4. Реализация API

Базовый URL: `http://localhost:8000`. Все ответы — JSON. Ошибки — единый формат (см. ниже).

### `POST /api/contact`

Приём формы обратной связи. Полный цикл: **валидация → rate limit → санитизация → AI-анализ
→ сохранение → письма (владельцу + копия пользователю) → метрики → ответ**.

**Request body:**

```json
{
  "name": "Ivan Petrov",
  "phone": "+12025550123",
  "email": "ivan@example.com",
  "comment": "I would like to discuss a freelance project with you."
}
```

Валидация (Pydantic, `app/schemas/contact.py`):

| Поле | Правила |
|---|---|
| `name` | 2–100 символов, только буквы/пробелы/дефис/апостроф |
| `phone` | реальный, "дозваниваемый" номер в любом формате, приводится к E.164 (`phonenumbers`) |
| `email` | RFC-валидный адрес (`email-validator`) |
| `comment` | 5–2000 символов, HTML-escape + удаление управляющих символов перед сохранением/отправкой |

**Success response — `201 Created`:**

```json
{
  "success": true,
  "message": "Thank you! Your message has been received.",
  "data": {
    "submission_id": "19f327a5-c80b-4727-ab95-4636cc5b3c3c",
    "ai_insights": {
      "sentiment": "positive",
      "category": "proposal",
      "confidence": 0.92,
      "used_fallback": false,
      "summary": "Visitor wants to discuss a freelance project."
    },
    "email_status": {
      "owner_notified": true,
      "user_confirmed": true
    }
  }
}
```

**Validation error — `422 Unprocessable Content`:**

```json
{
  "success": false,
  "error": {
    "code": "validation_error",
    "message": "One or more fields failed validation.",
    "details": {
      "errors": [
        { "field": "email", "message": "value is not a valid email address: ...", "type": "value_error" }
      ]
    }
  },
  "request_id": "892b7617-..."
}
```

**Rate limit exceeded — `429 Too Many Requests`** (заголовок `Retry-After` в секундах):

```json
{
  "success": false,
  "error": { "code": "rate_limit_exceeded", "message": "Too many requests. ...", "details": {"limit": 5, "window_seconds": 600} },
  "request_id": "..."
}
```

> Отправка e-mail никогда не приводит к отказу запроса: если SMTP недоступен/не настроен,
> `email_status` вернёт `false`, а обращение всё равно будет сохранено (важно не терять лиды).

### `GET /api/health`

Проверка живости сервиса + статус зависимостей (файловое хранилище, AI-провайдер, SMTP).
`200 OK`, статус `"ok"` или `"degraded"`.

### `GET /api/metrics`

Агрегированная статистика (счётчики хранятся в `data/metrics.json` и обновляются
инкрементально): всего запросов, успешных обращений, срабатываний rate limit, распределение
по тональности/категории/дням, доля AI-fallback, статус доставки писем.

### Обработка ошибок

- Глобальный обработчик (`core/error_handlers.py`) перехватывает: доменные исключения
  (`AppError` и наследники), ошибки валидации Pydantic, `HTTPException`, и *любое* необработанное
  исключение — клиент никогда не увидит трейсбек, только безопасный JSON. Все ошибки 5xx
  полностью логируются в `logs/error.log` с деталями для отладки.
- Каждой ошибке присвоен `error.code` (`validation_error`, `rate_limit_exceeded`,
  `email_delivery_error`, `internal_error`, ...) — удобно для обработки на фронтенде.
- Каждому запросу присваивается `request_id` (UUID), который возвращается в заголовке
  `X-Request-ID` и во всех логах — позволяет сквозно трассировать запрос.

### CORS

Настраивается через `CORS_ORIGINS` в `.env` (список через запятую). По умолчанию разрешён
только `localhost` — в продакшене нужно явно указать домен фронтенда.

---

## 5. AI-интеграция

**Провайдер:** OpenAI API (`gpt-4o-mini` по умолчанию, настраивается через `OPENAI_MODEL`).

**Функция:** один вызов `chat.completions.create` с `response_format: json_object`
одновременно решает две задачи из задания:

1. **Анализ тональности** комментария (`positive` / `neutral` / `negative`).
2. **Классификация типа обращения** (`question` / `complaint` / `proposal` / `praise` / `other`).

Плюс модель возвращает `confidence` (0..1) и короткое `summary` — используется в письме
владельцу для быстрого просмотра без необходимости открывать весь текст.

### Промпт (`app/services/ai_service.py`)

```
You are a backend classification service for a developer's portfolio contact form.
Given a visitor's comment, analyse it and respond with ONLY a compact JSON object
(no markdown, no commentary) matching this schema exactly:
{"sentiment": "positive"|"neutral"|"negative",
 "category": "question"|"complaint"|"proposal"|"praise"|"other",
 "confidence": <number 0..1>,
 "summary": "<one short sentence (max 20 words) summarising the message, in the same language as the message>"}
Definitions: 'question' = asking about services/pricing/availability,
'complaint' = expressing a problem or dissatisfaction,
'proposal' = job offer / collaboration / project proposal,
'praise' = pure compliment with no ask, 'other' = anything else.
```

Модели передаётся `temperature=0.2` (стабильность классификации) и `max_tokens=200`.

### Graceful fallback

AI-сервис **никогда не приводит к ошибке запроса**. Логика в `AIService.analyze()`:

1. Если `OPENAI_API_KEY` не задан — OpenAI даже не вызывается, сразу используется fallback.
2. Если вызов OpenAI падает (сеть, таймаут (`OPENAI_TIMEOUT_SECONDS`, по умолчанию 8с),
   лимит запросов, невалидный JSON в ответе) — ошибка перехватывается, событие логируется
   (`app.ai` logger, уровень `WARNING`), и сервис переходит на **эвристический fallback**:
   - Тональность — по спискам ключевых слов (RU/EN): позитивные/негативные слова.
   - Категория — по ключевым фразам (жалоба/предложение/вопрос/похвала) + проверка на "?".
3. Результат всегда возвращается в одинаковой структуре (`AIAnalysisResult`), с флагом
   `used_fallback: bool`, который прозрачно передаётся в ответе API и e-mail владельцу —
   видно, работал ли реальный AI или сработал резервный механизм.

Таким образом полный цикл **запрос → валидация → бизнес-логика → AI → отправка → ответ**
выполняется всегда, независимо от доступности AI-провайдера — именно это и требуется по
условиям задания ("Graceful fallback… сервис продолжает работать").

---

## 6. Что сделано с помощью AI

Весь проект разработан в паре с AI-агентом (**Cursor**, на базе Claude), в соответствии с
пунктом задания "используете AI-инструменты в backend"/разработке. Ниже — честный отчёт.

**Что было сгенерировано AI:**
- Полный каркас проекта: слоистая архитектура (routes/services/repositories/core),
  Pydantic-схемы, файловые репозитории с атомарной записью, middleware логирования,
  глобальный обработчик ошибок, AI-сервис с fallback, email-сервис, rate limiter, фронтенд
  (HTML/CSS/JS), тесты, Dockerfile/docker-compose, Postman-коллекция, README.

**Промпты, которые использовались** (сокращённо, реальный диалог был на русском):
- *"Реализовать тестовое задание на Python/FastAPI: контроллеры → сервисы →
  репозитории, POST /api/contact с валидацией/AI/письмами/rate limiting, GET
  /api/health, GET /api/metrics, файловое хранилище без БД, .env, CORS, Swagger,
  graceful fallback для AI и почты, логирование в файл, простой фронтенд-лендинг."*
- Уточняющие вопросы AI перед началом работы (стек, AI-провайдер, фронтенд, деплой) были
  заданы через структурированный опрос (см. историю чата) — это позволило сразу выбрать
  Python/FastAPI, OpenAI, файловое хранилище, простой фронтенд и Docker без лишних
  итераций согласования.
- Промпт для самой AI-функции сервиса (тональность + классификация) — см. раздел 5, он
  написан и настроен как системный промпт для OpenAI Chat Completions.

**Что пришлось проверять и исправлять руками:**
- **Совместимость версий пакетов**: изначально запросил конкретные пины (`pydantic==2.10.4`
  и т.п.), но на установленном Python 3.14 для `pydantic-core` этой версии не было готового
  wheel'а. Пришлось переустановить зависимости без жёстких пинов, прогнать `pip freeze`
  и зафиксировать актуальные, реально совместимые версии в `requirements.txt`.
- **Синтаксическая ошибка** в `app/api/routes/metrics.py`, возникшая при точечном
  редактировании файла (декоратор `@router.get` оказался отделён от функции вставленным
  между ними блоком кода) — найдена запуском тестов и обработчика ошибок, исправлена
  вручную перестановкой блоков.
- **Валидация телефона**: тестовый номер `+15551234567` (555-XXXX) не проходил
  `phonenumbers.is_valid_number` (зарезервированный вымышленный диапазон в NANP) — эмпирически
  проверено в Python REPL и заменено на реальный проходящий пример `+12025550123` во всех
  тестах, схемах и плейсхолдерах фронтенда.
- **Ручная сквозная проверка**: локальный запуск `uvicorn`, ручные вызовы всех эндпоинтов
  (`/api/health`, `/api/contact` — валидный/невалидный/rate-limited, `/api/metrics`,
  `/docs`, статика фронтенда), проверка содержимого `logs/*.log` и `data/*.json(l)`,
  прогон полного набора тестов `pytest` (19/19 passed) — до тех пор, пока не было
  зафиксировано, что весь цикл работает end-to-end без ключей OpenAI/SMTP (fallback-режим).

---

## 7. Хранение данных

Все данные хранятся на файловой системе в каталоге `backend/data/` (путь настраивается
через `DATA_DIR`). Доступ к файлам инкапсулирован в слое `repositories/` за потокобезопасной
оболочкой `JsonFileStore` / `JsonlFileStore` (`app/repositories/base.py`): чтение/запись
под `threading.Lock`, запись — атомарная (temp-файл + `os.replace`), чтобы конкурентные
запросы никогда не повредили файл.

| Файл | Формат | Назначение |
|---|---|---|
| `data/contacts.jsonl` | JSON-Lines (append-only) | журнал всех обращений (аудит): исходные данные + результат AI-анализа + IP/User-Agent |
| `data/metrics.json` | JSON (объект) | инкрементально обновляемые счётчики для `/api/metrics` (без пересчёта по всему журналу) |
| `data/rate_limit.json` | JSON (словарь `ip -> [timestamps]`) | скользящее окно rate limiting, переживает перезапуск сервиса |

**Rate limiting** (`app/services/rate_limiter.py` + `repositories/rate_limit_repository.py`):
скользящее окно на файловом хранилище. При каждом запросе IP регистрируется с текущим
timestamp'ом, старые записи (вне окна `RATE_LIMIT_WINDOW_SECONDS`) вычищаются "по ходу". Если
число запросов за окно превышает `RATE_LIMIT_MAX_REQUESTS` — возвращается `429` с
`Retry-After`. IP резолвится с учётом `X-Forwarded-For`/`X-Real-IP` (сервис предполагается за
реверс-прокси на реальном хостинге).

**Логи** хранятся в `backend/logs/` (путь — `LOG_DIR`), с ротацией (`RotatingFileHandler`,
лимиты — `LOG_MAX_BYTES`/`LOG_BACKUP_COUNT`):

- `access.log` — одна строка на каждый HTTP-запрос (метод, путь, IP, статус, длительность,
  request id) — отдельно от общего лога, как того требует задание ("логирование всех запросов
  в файл").
- `app.log` — общий лог приложения (старт/стоп, AI-вызовы, email, бизнес-события).
- `error.log` — только ошибки (`ERROR` и выше) для быстрой диагностики.

---

## 8. Postman / curl примеры

Готовая коллекция — [`postman_collection.json`](postman_collection.json) (импортируйте в
Postman, переменная `baseUrl` по умолчанию `http://127.0.0.1:8000`).

```bash
# Health check
curl http://127.0.0.1:8000/api/health

# Валидная форма обратной связи
curl -X POST http://127.0.0.1:8000/api/contact \
  -H "Content-Type: application/json" \
  -d '{
        "name": "Ivan Petrov",
        "phone": "+12025550123",
        "email": "ivan@example.com",
        "comment": "I would like to discuss a freelance project with you, your portfolio looks great!"
      }'

# Невалидные данные -> 422
curl -X POST http://127.0.0.1:8000/api/contact \
  -H "Content-Type: application/json" \
  -d '{"name": "A1", "phone": "abc", "email": "not-an-email", "comment": "hi"}'

# Метрики
curl http://127.0.0.1:8000/api/metrics
```

---

## 9. Деплой

Проект подготовлен для запуска через **Docker / docker-compose** (см. раздел 1, вариант B) —
этого достаточно, чтобы задеплоить на любой Docker-совместимый хостинг (Render, Railway,
собственный сервер + ngrok и т.д.): образ собирается из `backend/Dockerfile`
(build context — корень репозитория, чтобы упаковать и `backend/`, и `frontend/`), команда
запуска — `docker compose up --build`, health check уже встроен (`GET /api/health`).

Для локальной проверки без Docker — см. раздел 1, вариант A (`venv` + `uvicorn`).
