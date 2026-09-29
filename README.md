# Office Gymnastics / Office Notifications

Клиент-серверные desktop-уведомления для Astra Linux (Fly).

Первый сценарий — **производственная гимнастика**. Архитектура универсальная: любые виды уведомлений (`notification_kinds`) с текстом, картинкой, расписанием и исключениями. Срочные события (например ракетная опасность) уходят **сразу** через webhook.

## Содержание

- [Архитектура](#архитектура)
    - [Домен](#домен)
- [Backend — разработка](#backend--разработка)
- [Агент (.deb) — каталог agent](#агент-deb--каталог-agent)
- [Структура](#структура)

## Архитектура

```
┌──────────────────────┐  POST /agents/register   ┌──────────────────────┐
│  .deb агент          │ ───────────────────────► │  FastAPI + PostgreSQL│
│  HTTP :listen_port   │ ◄─────────────────────── │  officegymnastics DB │
│  POST /v1/notify     │   pending[] при старте   │                      │
└──────────────────────┘                          └──────────────────────┘
         ▲                                                   │
         │         POST http://<ip>:<port>/v1/notify         │
         └───────────────────────────────────────────────────┘
              только при событии (broadcast / слот расписания)
```

- **Сервер** — источник правды: виды, тексты, картинки, расписание, исключения, журнал доставки, регистрации агентов.
- **Агент** — демон в GUI-сессии: поднимает локальный HTTP-приёмник, регистрирует `callback_base_url`, показывает `notify-send` по входящему webhook. Периодический poll «есть ли уведомление» не используется.
- **Срочное** — `POST /api/v1/broadcasts` (например `kind_code=rocket_alert`) → fan-out webhook всем онлайн-агентам.
- **По расписанию** — фоновый цикл на сервере раз в минуту сам пушит слот; агент расписание не считает.
- **Offline** — недоставленное (без ack) отдаётся в `pending` при следующем `register` (TTL из `PENDING_DELIVERY_TTL_HOURS`).
- Пока обычное уведомление на экране (`expire_seconds`), следующее normal не показывается; `priority=urgent` обходит gate.

**Сеть:** с хоста backend должен быть доступен `http://<ip_пк>:<listen_port>/v1/notify` (файрвол / сегмент LAN).

### Домен

| Сущность | Назначение |
|----------|------------|
| `notification_kinds` | Вид: `office_gymnastics`, `rocket_alert`, … |
| `notification_payloads` | Текст уведомления (+ опциональная ссылка на файл) |
| `notification_files` | Файлы (картинки и т.п.), отдельно от текста |
| `notification_schedules` | `fixed_times` или `interval` |
| `notification_exclusions` | username / hostname / даты |
| `notification_deliveries` | Идемпотентность `event_key` + ack |
| `agent_registrations` | Callback агентов для server-push |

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

Пример срочной рассылки:

```bash
curl -X POST http://localhost:8000/api/v1/broadcasts \
  -H "Content-Type: application/json" \
  -d '{"kind_code":"rocket_alert","priority":"urgent"}'
```

## Агент (.deb) — каталог agent

Всё, что относится к desktop-клиенту и сборке пакета, лежит в `agent/`.

| Путь | Назначение |
|------|------------|
| `agent/cmd/officegym/` | Точка входа бинарника |
| `agent/internal/` | API-клиент, конфиг, webhook-приёмник, notify, session, кэш картинок |
| `agent/packaging/` | desktop autostart, postinst, prerm |
| `agent/build.sh` | Сборка `.deb` |
| `agent/internal/config/default.json` | Вшиваемый конфиг (`api_base_url`, `agent_token`, `listen_port`, `kinds`) |

По умолчанию агент — **демон**: HTTP-приёмник + register при старте и раз в `reregister_every_seconds` (обновление IP, не опрос уведомлений). Запускается из `/etc/xdg/autostart` при входе в сессию.

```bash
cd agent
# перед сборкой: api_base_url, agent_token (= AGENT_SHARED_TOKEN), listen_port
chmod +x build.sh
./build.sh
sudo dpkg -i packages/officegymnastics_1.0.0_amd64.deb
officegymnastics -once     # тест GUI без API
officegymnastics           # демон: webhook + register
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
