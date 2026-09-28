#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
OUT_DIR="${ROOT}/dist"
mkdir -p "${OUT_DIR}"

cd "${ROOT}"
go fmt ./...
go vet ./...

export CGO_ENABLED=0
export GOOS=linux
export GOARCH=amd64

go build -trimpath -ldflags="-s -w" -o "${OUT_DIR}/officegym" "${ROOT}/cmd/officegym"
cp -f "${ROOT}/config.example.json" "${OUT_DIR}/config.json"

echo "Готово: ${OUT_DIR}/officegym"
echo "Скопируйте каталог dist на рабочую станцию Astra Linux."
