#!/bin/sh

docker compose -f docker-compose-linux-prod.yml down
docker compose -f docker-compose-linux-prod.yml pull
docker compose -f docker-compose-linux-prod.yml up -d
docker image prune --force

exec "$@"
