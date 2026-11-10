#############
# FRONTEND  #
#############

FROM harbor.gd-urengoy.gazprom.ru/docker_hub/node:22-alpine AS builder

WORKDIR /app

COPY ./frontend/package.json package.json
COPY ./frontend/package-lock.json package-lock.json

RUN npm config set registry=https://repo.gd-urengoy.gazprom.ru/repository/npm-proxy/
RUN npm config set strict-ssl false

RUN npm ci && npm cache clean --force

COPY ./frontend/ .

ARG VITE_API_URL=https://app.gdu.ru/officegym
ARG VITE_BASE_PATH=/officegym/
ARG VITE_KEYCLOAK_URL=
ARG VITE_KEYCLOAK_REALM=
ARG VITE_KEYCLOAK_CLIENT_ID=

ENV VITE_API_URL=$VITE_API_URL \
    VITE_BASE_PATH=$VITE_BASE_PATH \
    VITE_KEYCLOAK_URL=$VITE_KEYCLOAK_URL \
    VITE_KEYCLOAK_REALM=$VITE_KEYCLOAK_REALM \
    VITE_KEYCLOAK_CLIENT_ID=$VITE_KEYCLOAK_CLIENT_ID

RUN npm run build

#########
# NGINX #
#########

FROM harbor.gd-urengoy.gazprom.ru/docker_hub/nginx:1.25.2-alpine

RUN rm -rf /etc/localtime
RUN ln -s /usr/share/zoneinfo/Asia/Yekaterinburg /etc/localtime
RUN echo "Asia/Yekaterinburg" > /etc/timezone
RUN mkdir -p /etc/nginx/sites-enabled

ADD ./docker-prod/nginx/backend.conf /etc/nginx/sites-enabled/default
ADD ./docker-prod/nginx/nginx.conf /etc/nginx/nginx.conf

COPY ./docker-prod/nginx/custom_50x.html /usr/share/nginx/html/custom_50x.html
COPY --from=builder /app/dist /usr/share/nginx/html/officegym

COPY ./docker-prod/backend/root.crt /usr/local/share/ca-certificates/root.crt
COPY ./docker-prod/backend/root.crt /usr/share/ca-certificates/root.crt
RUN update-ca-certificates

EXPOSE 80
