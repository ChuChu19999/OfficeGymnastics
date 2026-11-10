#!/bin/bash

export DOCKER_BUILDKIT=1
export COMPOSE_DOCKER_CLI_BUILD=1

docker compose -f docker-compose-prod.yml down
BUILDKIT_PROGRESS=plain docker compose -f docker-compose-prod.yml up -d --build
docker compose -f docker-compose-prod.yml push

exec "$@"
