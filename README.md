# Office Gymnastics / Office Notifications

Клиент-серверные desktop-уведомления для Astra Linux (Fly).

Первый сценарий — **производственная гимнастика**. Архитектура универсальная: любые виды уведомлений (`notification_kinds`) с текстом, картинкой, расписанием и исключениями.

## Содержание

- [Архитектура](#архитектура)
  - [Домен](#домен)
- [Backend — разработка](#backend--разработка)
- [Агент (.deb) — каталог agent](#агент-deb--каталог-agent)
- [Структура](#структура)

## Архитектура

```
┌─────────────────┐     POST /api/v1/agent/tick      ┌──────────────────────┐
│  .deb агент     │ ───────────────────────────────► │  FastAPI + PostgreSQL│
│  (daemon poll)  │ ◄─────────────────────────────── │  officegymnastics DB │
│  notify-send    │     items[] + image URL          │                      │
└─────────────────┘                                  └──────────────────────┘
```

- **Сервер** — источник правды: виды, тексты, картинки, расписание, исключения, журнал доставки.
- **Агент** — демон в GUI-сессии (autostart), сам опрашивает API по `poll_every_seconds`; cron не используется.
- Пока уведомление на экране (`expire_seconds`), тик не запрашивается и второе не показывается.

### Домен

| Сущность | Назначение |
|----------|------------|
| `notification_kinds` | Вид: `office_gymnastics`, позже любой другой |
| `notification_payloads` | Текст уведомления (+ опциональная ссылка на файл) |
| `notification_files` | Файлы (картинки и т.п.), отдельно от текста |
| `notification_schedules` | `fixed_times` или `interval` |
| `notification_exclusions` | username / hostname / даты |
| `notification_deliveries` | Идемпотентность слота минуты |

## Backend — разработка

| Путь | Назначение |
|------|------------|
| `backend/.env.example` → `.env` | Переменные окружения |
| `backend/root.crt` | Корпоративный CA (`CERT_PATH=./root.crt`) |
| `backend/pyproject.toml` | Ruff, basedpyright, import-linter |
| `backend/check.py` | Проверки: `python check.py` / `python check.py --fix` |
| `backend/run.py` | Локальный запуск API с reload |
| `backend/alembic_rewrite_schema.py` | post-write hook Alembic (схема из settings) |

```bash
cd backend
python -m venv venv
# Windows: venv\Scripts\activate
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

alembic upgrade head
python run.py

# проверки
python check.py
python check.py --fix

# новая миграция после изменения models
alembic revision --autogenerate -m "краткое_описание"
alembic upgrade head
```

Swagger (локальный бандл, без CDN): `http://<host>:8000/api/docs`

## Агент (.deb) — каталог agent

Всё, что относится к desktop-клиенту и сборке пакета, лежит в `agent/`.

| Путь | Назначение |
|------|------------|
| `agent/cmd/officegym/` | Точка входа бинарника |
| `agent/internal/` | API-клиент, конфиг, notify, session, кэш картинок |
| `agent/packaging/` | desktop autostart, postinst, prerm |
| `agent/build.sh` | Сборка `.deb` |
| `agent/internal/config/default.json` | Вшиваемый конфиг (`api_base_url`, `agent_token`, `poll_every_seconds`) |

По умолчанию агент — **демон**: цикл опроса API. Запускается из `/etc/xdg/autostart` при входе в сессию.

```bash
cd agent
# перед сборкой: api_base_url и agent_token (= AGENT_SHARED_TOKEN с сервера)
chmod +x build.sh
./build.sh
sudo dpkg -i packages/officegymnastics_1.0.0_amd64.deb
officegymnastics -once     # тест GUI без API
officegymnastics -notify   # один тик
officegymnastics           # демон (после логина стартует сам)
```

Отключить: убрать `/etc/xdg/autostart/officegymnastics.desktop` или `pkill -x officegymnastics`.

## Структура

```
backend/          FastAPI + PostgreSQL
agent/            Go-агент и сборка .deb
  cmd/officegym/
  internal/
  packaging/
  build.sh
  go.mod
```
