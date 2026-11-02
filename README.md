# Office Gymnastics / Office Notifications

Клиент-серверные desktop-уведомления для Astra Linux (Fly).

Первый сценарий — **производственная гимнастика**. Архитектура универсальная: любые виды уведомлений (`notification_kinds`) с текстом, картинкой, расписанием и исключениями. Срочные события (например ракетная опасность) уходят **сразу** через webhook.

## Содержание

- [Архитектура](#архитектура)
    - [Домен](#домен)
- [Backend — разработка](#backend--разработка)
- [Превью уведомления](#превью-уведомления)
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

- **Сервер** — виды, тексты, картинки, расписание, исключения, журнал доставки, регистрации агентов.
- **Агент** — программа на ПК: поднимает HTTP-приёмник, регистрируется на сервере (`callback_base_url`), показывает уведомление по входящему запросу. Сам «есть ли что показать?» не опрашивает.
- **Срочное** — `POST /api/v1/broadcasts` с `kind_code` (например `rocket_alert`) → сразу всем онлайн-ПК.
- **По расписанию** — сервер раз в минуту сам рассылает слот; агент время не считает.
- **ПК был выключен** — недоставленное придёт в `pending` при следующей регистрации (срок хранения — `PENDING_DELIVERY_TTL_HOURS`).
- Обычное уведомление не перекрывает уже открытое (`expire_seconds`); срочное (`priority=urgent`) показывается сразу.

**Сеть:** с сервера должен быть доступен `http://<ip_пк>:<listen_port>/v1/notify` (файрвол / сегмент LAN).

### Домен

| Сущность | Назначение |
|----------|------------|
| `notification_kinds` | Вид: `office_gymnastics`, `rocket_alert`, … (`code` — короткое имя латиницей) |
| `notification_payloads` | Текст уведомления (+ опциональная картинка) |
| `notification_files` | Файлы (картинки), отдельно от текста |
| `notification_schedules` | `fixed_times` или `interval` |
| `notification_exclusions` | Кому / на каких ПК / в какие даты не слать |
| `notification_deliveries` | Журнал доставок (`event_key` + подтверждение показа) |
| `agent_registrations` | Адреса программ на ПК для рассылки |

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

Swagger: `http://127.0.0.1:8000/api/docs`  
Разделы: health, kinds, payloads, **preview**, schedules, exclusions, broadcasts, agents.

Пример срочной рассылки:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/broadcasts \
  -H "Content-Type: application/json" \
  -d "{\"kind_code\":\"rocket_alert\",\"priority\":\"urgent\"}"
```

## Превью уведомления

Чтобы проверить текст и картинку в браузере (без Astra):

1. Создайте текст в `POST /payloads`, при необходимости загрузите картинку.
2. Откройте превью:

`http://127.0.0.1:8000/api/v1/payloads/<id_текста>/preview`

В Swagger — раздел **preview**, либо поле `preview_url` в ответе payloads.  
Страницу превью лучше открывать в новой вкладке браузера (не смотреть сырой HTML в окне Execute).

## Агент (.deb) — каталог agent

Всё, что относится к desktop-клиенту и сборке пакета, лежит в `agent/`.

| Путь | Назначение |
|------|------------|
| `agent/cmd/officegym/` | Точка входа бинарника |
| `agent/internal/` | API-клиент, конфиг, webhook-приёмник, notify, session, кэш картинок |
| `agent/packaging/` | desktop autostart, postinst, prerm |
| `agent/build.sh` | Сборка `.deb` |
| `agent/internal/config/default.json` | Вшиваемый конфиг: `api_base_url`, `agent_token`, `listen_port`, `kinds`, `expire_seconds` (`0` — висит до закрытия) |

Перед сборкой в `default.json` укажите адрес backend (`api_base_url`) и токен (= `AGENT_SHARED_TOKEN` на сервере).  
Даже если API на этой же машине, в callback уйдёт LAN-IP ПК (не `127.0.0.1`), чтобы сервер мог достучаться до webhook.

По умолчанию агент — **демон**: HTTP-приёмник + register при старте и раз в `reregister_every_seconds` (обновление IP, не опрос уведомлений). Запускается из `/etc/xdg/autostart` при входе в сессию.

```bash
cd agent
chmod +x build.sh
./build.sh
sudo dpkg -i packages/officegymnastics_1.0.0_amd64.deb
officegymnastics -once     # тест GUI без API
officegymnastics           # демон: webhook + register
# отладка с внешним конфигом:
# officegymnastics -config /path/to/config.json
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
