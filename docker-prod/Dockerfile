#############
# FRONTEND  #
#############

FROM harbor.gd-urengoy.gazprom.ru/docker_hub/node:22-alpine AS frontend

WORKDIR /frontend

COPY ./frontend/package.json package.json
COPY ./frontend/package-lock.json package-lock.json

RUN npm config set registry=https://repo.gd-urengoy.gazprom.ru/repository/npm-proxy/
RUN npm config set strict-ssl false

RUN npm ci && npm cache clean --force

COPY ./frontend/ .

ARG VITE_API_URL=https://app.gdu.ru/officegym
ARG VITE_BASE_PATH=/officegym/

ENV VITE_API_URL=$VITE_API_URL \
    VITE_BASE_PATH=$VITE_BASE_PATH \
    VITE_DEV=

RUN rm -f .env .env.local .env.development.local .env.production.local \
    && npm run build


###########
# BUILDER #
###########

FROM harbor.gd-urengoy.gazprom.ru/python/python:3.11-slim AS builder

WORKDIR /usr/src/app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY ./docker-prod/root.crt /usr/local/share/ca-certificates/
RUN update-ca-certificates
RUN rm -rf /etc/apt/sources.list && rm -rf /etc/apt/sources.list.d/*
RUN echo "deb [trusted=yes] https://repo.gd-urengoy.gazprom.ru/repository/debian-bookworm/ bookworm main contrib non-free non-free-firmware" > /etc/apt/sources.list

COPY ./backend/requirements.txt .
RUN pip wheel --no-cache-dir --no-deps --wheel-dir /usr/src/app/wheels -r requirements.txt \
    -i https://repo.gd-urengoy.gazprom.ru/repository/pypi-org-proxy/simple \
    --trusted-host repo.gd-urengoy.gazprom.ru

#########
# FINAL #
#########

FROM harbor.gd-urengoy.gazprom.ru/python/python:3.11-slim

COPY ./docker-prod/root.crt /usr/local/share/ca-certificates/
RUN update-ca-certificates
RUN rm -rf /etc/apt/sources.list && rm -rf /etc/apt/sources.list.d/*
RUN echo "deb [trusted=yes] https://repo.gd-urengoy.gazprom.ru/repository/debian-bookworm/ bookworm main contrib non-free non-free-firmware" > /etc/apt/sources.list

RUN mkdir -p /home/app

RUN addgroup --system app && useradd -g app app

ENV HOME=/home/app
ENV APP_HOME=/home/app/web
RUN mkdir $APP_HOME
WORKDIR $APP_HOME

COPY --from=builder /usr/src/app/wheels /wheels

RUN pip install --no-cache /wheels/* \
    -i https://repo.gd-urengoy.gazprom.ru/repository/pypi-org-proxy/simple \
    --trusted-host repo.gd-urengoy.gazprom.ru

COPY ./backend $APP_HOME
COPY --from=frontend /frontend/dist $APP_HOME/frontend_dist

RUN chown -R app:app $APP_HOME

USER app

EXPOSE 8000

# Один контейнер: API + SPA. HAProxy шлёт весь /officegym на :8077 и снимает префикс.
# Сюда приходит /api/..., /assets/..., /.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--root-path", "/officegym"]
