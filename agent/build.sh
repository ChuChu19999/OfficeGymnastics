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
# Потолок ABI: пакет должен запускаться на Astra 1.7 (glibc 2.28) и на 1.8.
MAX_GLIBC="2.28"
MIN_WEBKIT="2.40"
MIN_GO="1.22"

cd "${ROOT}"

# WebKit-окно: нужен CGO, pkg-config, GTK3 и WebKitGTK 4.0 на машине сборки.
export CGO_ENABLED=1
export GOOS=linux
export GOARCH=amd64

version_gt() {
  local left="$1"
  local right="$2"
  [[ "${left}" != "${right}" && "$(printf '%s\n%s\n' "${left}" "${right}" | sort -V | tail -n 1)" == "${left}" ]]
}

if ! command -v go >/dev/null 2>&1; then
  echo "Не найден go в PATH. Нужен Go ${MIN_GO} или новее." >&2
  exit 1
fi
GO_VERSION="$(go env GOVERSION | sed 's/^go//')"
if version_gt "${MIN_GO}" "${GO_VERSION}"; then
  echo "Нужен Go ${MIN_GO}+, сейчас ${GO_VERSION}." >&2
  exit 1
fi

if ! command -v pkg-config >/dev/null 2>&1; then
  echo "Не найден pkg-config в PATH." >&2
  echo "Установите пакеты сборки, например:" >&2
  echo "  sudo apt-get install -y pkg-config libgtk-3-dev libwebkit2gtk-4.0-dev build-essential binutils" >&2
  exit 1
fi
if ! pkg-config --exists gtk+-3.0; then
  echo "pkg-config не видит gtk+-3.0." >&2
  echo "Установите: sudo apt-get install -y libgtk-3-dev" >&2
  exit 1
fi
# Только 4.0: этот soname есть и на Astra 1.7, и на 1.8. Сборка против 4.1 даёт пакет только для 1.8.
if ! pkg-config --exists webkit2gtk-4.0; then
  echo "pkg-config не видит webkit2gtk-4.0." >&2
  echo "Для пакета на Astra 1.7 и 1.8 нужен libwebkit2gtk-4.0-dev, не 4.1." >&2
  echo "Установите: sudo apt-get install -y libwebkit2gtk-4.0-dev" >&2
  exit 1
fi
WEBKIT_VERSION="$(pkg-config --modversion webkit2gtk-4.0)"
if version_gt "${MIN_WEBKIT}" "${WEBKIT_VERSION}"; then
  echo "Нужен WebKitGTK ${MIN_WEBKIT}+ (есть evaluate_javascript), сейчас ${WEBKIT_VERSION}." >&2
  exit 1
fi
if ! command -v objdump >/dev/null 2>&1; then
  echo "Не найден objdump. Установите: sudo apt-get install -y binutils" >&2
  exit 1
fi

go fmt ./...
go vet ./...

rm -rf "${STAGE}"
mkdir -p "${OUT_DIR}" \
  "${ROOTFS}/DEBIAN" \
  "${ROOTFS}/usr/bin" \
  "${ROOTFS}/usr/share/officenotifications/fonts" \
  "${ROOTFS}/usr/share/fonts/truetype/officenotifications" \
  "${ROOTFS}/etc/xdg/autostart"

if [[ ! -f "${ROOT}/packaging/fonts/HeliosCond-Regular.ttf" || ! -f "${ROOT}/packaging/fonts/HeliosCond-Bold.ttf" ]]; then
  echo "Нет TTF HeliosCond в packaging/fonts/ (нужны Regular и Bold)." >&2
  exit 1
fi
if [[ ! -f "${ROOT}/packaging/toast-ui.html" ]]; then
  echo "Нет packaging/toast-ui.html (разметка тоста)." >&2
  exit 1
fi
if [[ ! -f "${ROOT}/packaging/preinst" || ! -f "${ROOT}/packaging/postinst" || ! -f "${ROOT}/packaging/prerm" || ! -f "${ROOT}/packaging/postrm" ]]; then
  echo "Нет maintainer-скриптов в packaging/ (preinst, postinst, prerm, postrm)." >&2
  exit 1
fi

go build -trimpath -ldflags="-s -w" -o "${ROOTFS}/usr/bin/officenotifications" "${ROOT}/cmd/officenotifications"

BIN="${ROOTFS}/usr/bin/officenotifications"
if ! objdump -p "${BIN}" | grep -q 'NEEDED.*libwebkit2gtk-4.0.so.37'; then
  echo "Бинарник не слинкован с libwebkit2gtk-4.0.so.37 — такой пакет не встанет на Astra 1.7." >&2
  objdump -p "${BIN}" | grep NEEDED >&2 || true
  exit 1
fi
MAX_FOUND_GLIBC="$(objdump -T "${BIN}" | grep -oE 'GLIBC_[0-9]+(\.[0-9]+)*' | sed 's/^GLIBC_//' | sort -V | tail -n 1 || true)"
if [[ -z "${MAX_FOUND_GLIBC}" ]]; then
  echo "Не удалось прочитать символы GLIBC у бинарника." >&2
  exit 1
fi
if version_gt "${MAX_FOUND_GLIBC}" "${MAX_GLIBC}"; then
  echo "Бинарник требует GLIBC_${MAX_FOUND_GLIBC}, для Astra 1.7 допустимо не выше ${MAX_GLIBC}." >&2
  echo "Соберите пакет на Astra Linux 1.7: сборка на 1.8 даёт ABI, который на 1.7 не запустится." >&2
  exit 1
fi

cp -f "${ROOT}/packaging/officenotifications.desktop" "${ROOTFS}/etc/xdg/autostart/officenotifications.desktop"
cp -f "${ROOT}/packaging/toast-ui.html" "${ROOTFS}/usr/share/officenotifications/toast-ui.html"
cp -f "${ROOT}/packaging/fonts/HeliosCond-Regular.ttf" "${ROOTFS}/usr/share/officenotifications/fonts/"
cp -f "${ROOT}/packaging/fonts/HeliosCond-Bold.ttf" "${ROOTFS}/usr/share/officenotifications/fonts/"
cp -f "${ROOT}/packaging/fonts/HeliosCond-Regular.ttf" "${ROOTFS}/usr/share/fonts/truetype/officenotifications/"
cp -f "${ROOT}/packaging/fonts/HeliosCond-Bold.ttf" "${ROOTFS}/usr/share/fonts/truetype/officenotifications/"
cp -f "${ROOT}/packaging/preinst" "${ROOTFS}/DEBIAN/preinst"
cp -f "${ROOT}/packaging/postinst" "${ROOTFS}/DEBIAN/postinst"
cp -f "${ROOT}/packaging/prerm" "${ROOTFS}/DEBIAN/prerm"
cp -f "${ROOT}/packaging/postrm" "${ROOTFS}/DEBIAN/postrm"

chmod 0755 \
  "${ROOTFS}/usr/bin/officenotifications" \
  "${ROOTFS}/DEBIAN/preinst" \
  "${ROOTFS}/DEBIAN/postinst" \
  "${ROOTFS}/DEBIAN/prerm" \
  "${ROOTFS}/DEBIAN/postrm"
chmod 0644 \
  "${ROOTFS}/etc/xdg/autostart/officenotifications.desktop" \
  "${ROOTFS}/usr/share/officenotifications/toast-ui.html" \
  "${ROOTFS}/usr/share/officenotifications/fonts/"*.ttf \
  "${ROOTFS}/usr/share/fonts/truetype/officenotifications/"*.ttf

SIZE_KB="$(du -sk "${ROOTFS}" | awk '{print $1}')"

cat > "${ROOTFS}/DEBIAN/control" <<EOF
Package: ${PKG_NAME}
Version: ${PKG_VERSION}
Section: utils
Priority: optional
Architecture: ${PKG_ARCH}
Maintainer: Сервис уведомлений <officenotifications@local>
Installed-Size: ${SIZE_KB}
Depends: libc6 (>= 2.28), libgtk-3-0, libfontconfig1, libwebkit2gtk-4.0-37 (>= 2.40)
Conflicts: officegymnastics
Replaces: officegymnastics
Description: Агент desktop-уведомлений (Сервис уведомлений)
 Демон в сессии пользователя принимает webhook от API
 и показывает окно уведомления через WebKitGTK (макет как в preview).
 Пакет рассчитан на Astra Linux 1.7 и 1.8.
EOF

if ! command -v dpkg-deb >/dev/null 2>&1; then
  echo "Нужен dpkg-deb (пакет dpkg / dpkg-dev). Соберите на Linux/Astra." >&2
  exit 1
fi

dpkg-deb --build --root-owner-group "${ROOTFS}" "${OUT_DIR}/${DEB_NAME}"
rm -rf "${STAGE}"

echo "Готово: ${OUT_DIR}/${DEB_NAME}"
echo "Сборка: Astra 1.7, WebKitGTK ${WEBKIT_VERSION}, GLIBC_${MAX_FOUND_GLIBC}."
echo "Установка на Astra 1.7 и 1.8:"
echo "  sudo apt-get install -y --reinstall --allow-downgrades ${OUT_DIR}/${DEB_NAME}"
