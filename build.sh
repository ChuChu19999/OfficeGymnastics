#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
OUT_DIR="${ROOT}/packages"
BIN_NAME="officegymnastics"
OUT_BIN="${OUT_DIR}/${BIN_NAME}"

cd "${ROOT}"
go fmt ./...
go vet ./...

mkdir -p "${OUT_DIR}"

export CGO_ENABLED=0
export GOOS=linux
export GOARCH=amd64

go build -trimpath -ldflags="-s -w" -o "${OUT_BIN}" "${ROOT}/cmd/officegym"
chmod +x "${OUT_BIN}"

echo "Готово: ${OUT_BIN}"
echo "На рабочей станции достаточно запустить этот файл."
