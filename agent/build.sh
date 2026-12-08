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
PKG_CONFIG_LOCAL="${ROOT}/.build/pkgconfig"

cd "${ROOT}"

# WebKit-окно: нужен CGO, pkg-config, GTK3 и WebKitGTK на машине сборки (Astra/Linux).
export CGO_ENABLED=1
export GOOS=linux
export GOARCH=amd64

if ! command -v pkg-config >/dev/null 2>&1; then
  echo "Не найден pkg-config в PATH." >&2
  echo "Установите пакеты сборки, например:" >&2
  echo "  sudo apt-get install -y pkg-config libgtk-3-dev libwebkit2gtk-4.0-dev build-essential" >&2
  exit 1
fi
if ! pkg-config --exists gtk+-3.0; then
  echo "pkg-config не видит gtk+-3.0." >&2
  echo "Установите: sudo apt-get install -y libgtk-3-dev" >&2
  exit 1
fi

WEBKIT_PC=""
if pkg-config --exists webkit2gtk-4.0; then
  WEBKIT_PC="webkit2gtk-4.0"
elif pkg-config --exists webkit2gtk-4.1; then
  WEBKIT_PC="webkit2gtk-4.1"
  mkdir -p "${PKG_CONFIG_LOCAL}"
  # cgo ищет webkit2gtk-4.0 — подставляем флаги от 4.1.
  {
    echo "Name: webkit2gtk-4.0"
    echo "Description: Shim to ${WEBKIT_PC} for Office Notifications build"
    echo "Version: 4.1"
    echo "Cflags: $(pkg-config --cflags ${WEBKIT_PC})"
    echo "Libs: $(pkg-config --libs ${WEBKIT_PC})"
  } > "${PKG_CONFIG_LOCAL}/webkit2gtk-4.0.pc"
  export PKG_CONFIG_PATH="${PKG_CONFIG_LOCAL}:${PKG_CONFIG_PATH:-}"
else
  echo "pkg-config не видит webkit2gtk-4.0 / webkit2gtk-4.1." >&2
  echo "Установите: sudo apt-get install -y libwebkit2gtk-4.0-dev   # или libwebkit2gtk-4.1-dev" >&2
  exit 1
fi

go fmt ./...
go vet ./...

rm -rf "${STAGE}"
mkdir -p "${OUT_DIR}" \
  "${ROOTFS}/DEBIAN" \
  "${ROOTFS}/usr/bin" \
  "${ROOTFS}/usr/share/officenotifications/fonts" \
  "${ROOTFS}/etc/xdg/autostart"

if [[ ! -f "${ROOT}/packaging/fonts/HeliosCond-Regular.ttf" || ! -f "${ROOT}/packaging/fonts/HeliosCond-Bold.ttf" ]]; then
  echo "Нет TTF HeliosCond в packaging/fonts/ (нужны Regular и Bold)." >&2
  exit 1
fi
if [[ ! -f "${ROOT}/packaging/toast-ui.html" ]]; then
  echo "Нет packaging/toast-ui.html (разметка тоста)." >&2
  exit 1
fi

go build -trimpath -ldflags="-s -w" -o "${ROOTFS}/usr/bin/officenotifications" "${ROOT}/cmd/officenotifications"

cp -f "${ROOT}/packaging/officenotifications.desktop" "${ROOTFS}/etc/xdg/autostart/officenotifications.desktop"
cp -f "${ROOT}/packaging/toast-ui.html" "${ROOTFS}/usr/share/officenotifications/toast-ui.html"
cp -f "${ROOT}/packaging/fonts/HeliosCond-Regular.ttf" "${ROOTFS}/usr/share/officenotifications/fonts/"
cp -f "${ROOT}/packaging/fonts/HeliosCond-Bold.ttf" "${ROOTFS}/usr/share/officenotifications/fonts/"
cp -f "${ROOT}/packaging/postinst" "${ROOTFS}/DEBIAN/postinst"
cp -f "${ROOT}/packaging/prerm" "${ROOTFS}/DEBIAN/prerm"

chmod 0755 \
  "${ROOTFS}/usr/bin/officenotifications" \
  "${ROOTFS}/DEBIAN/postinst" \
  "${ROOTFS}/DEBIAN/prerm"
chmod 0644 \
  "${ROOTFS}/etc/xdg/autostart/officenotifications.desktop" \
  "${ROOTFS}/usr/share/officenotifications/toast-ui.html" \
  "${ROOTFS}/usr/share/officenotifications/fonts/"*.ttf

SIZE_KB="$(du -sk "${ROOTFS}" | awk '{print $1}')"

# runtime: libwebkit2gtk-4.0-37 или libwebkit2gtk-4.1-0 — ставим оба как альтернативу через |
WEBKIT_RUNTIME="libwebkit2gtk-4.0-37 | libwebkit2gtk-4.1-0"
if [[ "${WEBKIT_PC}" == "webkit2gtk-4.1" ]]; then
  WEBKIT_RUNTIME="libwebkit2gtk-4.1-0 | libwebkit2gtk-4.0-37"
fi
# libgtk-3-0t64 — Ubuntu 24.04+ (time_t); на Astra обычно libgtk-3-0.
GTK_RUNTIME="libgtk-3-0 | libgtk-3-0t64"

cat > "${ROOTFS}/DEBIAN/control" <<EOF
Package: ${PKG_NAME}
Version: ${PKG_VERSION}
Section: utils
Priority: optional
Architecture: ${PKG_ARCH}
Maintainer: Сервис уведомлений <officenotifications@local>
Installed-Size: ${SIZE_KB}
Depends: ${GTK_RUNTIME}, ${WEBKIT_RUNTIME}
Description: Агент desktop-уведомлений (Сервис уведомлений)
 Демон в сессии пользователя принимает webhook от API
 и показывает окно уведомления через WebKitGTK (макет как в preview).
EOF

if ! command -v dpkg-deb >/dev/null 2>&1; then
  echo "Нужен dpkg-deb (пакет dpkg / dpkg-dev). Соберите на Linux/Astra." >&2
  exit 1
fi

dpkg-deb --build --root-owner-group "${ROOTFS}" "${OUT_DIR}/${DEB_NAME}"
rm -rf "${STAGE}"

echo "Готово: ${OUT_DIR}/${DEB_NAME}"
echo "Установка (apt подтянет Depends из control):"
echo "  cd ${ROOT} && sudo apt-get install -y ./packages/${DEB_NAME}"
