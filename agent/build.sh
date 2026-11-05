#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
OUT_DIR="${ROOT}/packages"
STAGE="${ROOT}/.build/deb"
PKG_NAME="officenotifications"
PKG_VERSION="1.0.0"
PKG_ARCH="amd64"
DEB_NAME="${PKG_NAME}_${PKG_VERSION}_${PKG_ARCH}.deb"
ROOTFS="${STAGE}/${PKG_NAME}_${PKG_VERSION}_${PKG_ARCH}"

cd "${ROOT}"
go fmt ./...
go vet ./...

rm -rf "${STAGE}"
mkdir -p "${OUT_DIR}" \
  "${ROOTFS}/DEBIAN" \
  "${ROOTFS}/usr/bin" \
  "${ROOTFS}/etc/xdg/autostart"

export CGO_ENABLED=0
export GOOS=linux
export GOARCH=amd64

go build -trimpath -ldflags="-s -w" -o "${ROOTFS}/usr/bin/officenotifications" "${ROOT}/cmd/officenotifications"

cp -f "${ROOT}/packaging/officenotifications.desktop" "${ROOTFS}/etc/xdg/autostart/officenotifications.desktop"
cp -f "${ROOT}/packaging/postinst" "${ROOTFS}/DEBIAN/postinst"
cp -f "${ROOT}/packaging/prerm" "${ROOTFS}/DEBIAN/prerm"

chmod 0755 \
  "${ROOTFS}/usr/bin/officenotifications" \
  "${ROOTFS}/DEBIAN/postinst" \
  "${ROOTFS}/DEBIAN/prerm"
chmod 0644 "${ROOTFS}/etc/xdg/autostart/officenotifications.desktop"

SIZE_KB="$(du -sk "${ROOTFS}" | awk '{print $1}')"

cat > "${ROOTFS}/DEBIAN/control" <<EOF
Package: ${PKG_NAME}
Version: ${PKG_VERSION}
Section: utils
Priority: optional
Architecture: ${PKG_ARCH}
Maintainer: Office Notifications <officenotifications@local>
Installed-Size: ${SIZE_KB}
Description: Агент desktop-уведомлений (Office Notifications)
 Демон в сессии пользователя принимает webhook от Office Notifications API
 и показывает уведомления (заголовок, текст, опционально изображение).
EOF

if ! command -v dpkg-deb >/dev/null 2>&1; then
  echo "Нужен dpkg-deb (пакет dpkg / dpkg-dev). Соберите на Linux/Astra." >&2
  exit 1
fi

dpkg-deb --build --root-owner-group "${ROOTFS}" "${OUT_DIR}/${DEB_NAME}"
rm -rf "${STAGE}"

echo "Готово: ${OUT_DIR}/${DEB_NAME}"
echo "Установка: sudo dpkg -i ${OUT_DIR}/${DEB_NAME}"
