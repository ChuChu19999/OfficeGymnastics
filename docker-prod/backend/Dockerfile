###########
# BUILDER #
###########

FROM harbor.gd-urengoy.gazprom.ru/python/python:3.11-slim AS builder

WORKDIR /usr/src/app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY ./docker-prod/backend/root.crt /usr/local/share/ca-certificates/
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

COPY ./docker-prod/backend/root.crt /usr/local/share/ca-certificates/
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

RUN chown -R app:app $APP_HOME

USER app

# workers=1: в lifespan крутится schedule_loop, несколько воркеров дали бы параллельные tick.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--root-path", "/officegym"]
