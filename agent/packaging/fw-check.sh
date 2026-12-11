#!/bin/sh
# Диагностика агента и локального фаервола на АРМе.
# Запуск: sudo sh fw-check.sh

set -u

PORT=9876

ok() { printf '[OK]   %s\n' "$1"; }
warn() { printf '[WARN] %s\n' "$1"; }
bad() { printf '[BAD]  %s\n' "$1"; }
info() { printf '[INFO] %s\n' "$1"; }

SS_LINE=$(ss -lntp 2>/dev/null | grep ":${PORT}" || true)
LISTEN_USERS=$(printf '%s\n' "$SS_LINE" | sed -n 's/.*users:(\(.*\))$/\1/p' | head -1)
HEALTH=$(curl -sS -m2 "http://127.0.0.1:${PORT}/health" 2>/dev/null || true)
AGENT_PS=$(pgrep -a officenotifications 2>/dev/null || true)

LISTEN_ALL=0
LISTEN_LOCAL=0
if printf '%s\n' "$SS_LINE" | grep -Eq "0\\.0\\.0\\.0:${PORT}|\\*:${PORT}|\\[::\\]:${PORT}|:::${PORT}"; then
  LISTEN_ALL=1
elif printf '%s\n' "$SS_LINE" | grep -Eq "127\\.0\\.0\\.1:${PORT}"; then
  LISTEN_LOCAL=1
fi

AGENT_OK=0
if [ "$LISTEN_ALL" -eq 1 ] && [ "$HEALTH" = "ok" ]; then
  AGENT_OK=1
fi

# --- firewalld: что именно режет порт ---
FWD_ON=0
FWD_PORT_OPEN=""
FWD_BLOCK_REASON=""
FWD_ZONE_DUMP=""
if command -v firewall-cmd >/dev/null 2>&1; then
  FWD_STATE=$(firewall-cmd --state 2>/dev/null || echo "not running")
  case "$FWD_STATE" in
    running)
      FWD_ON=1
      if firewall-cmd --query-port="${PORT}/tcp" >/dev/null 2>&1; then
        FWD_PORT_OPEN=yes
      else
        FWD_PORT_OPEN=no
      fi

      ZONES=$(firewall-cmd --get-active-zones 2>/dev/null | awk 'NR%2==1 {print $1}')
      [ -n "$ZONES" ] || ZONES=$(firewall-cmd --get-default-zone 2>/dev/null)

      for z in $ZONES; do
        # docker/libvirt — чужие мосты, не путь с сервера API.
        case "$z" in
          docker|libvirt|podman) continue ;;
        esac
        case "$z" in
          libvirt*) continue ;;
        esac

        zinfo=$(firewall-cmd --zone="$z" --list-all 2>/dev/null || true)
        FWD_ZONE_DUMP="${FWD_ZONE_DUMP}
zone ${z}:
${zinfo}
"

        # Порт уже разрешён глобально — причину блокировки не ищем.
        [ "$FWD_PORT_OPEN" = "yes" ] && continue

        target=$(printf '%s\n' "$zinfo" | sed -n 's/^[[:space:]]*target:[[:space:]]*//p' | head -1)
        ports=$(printf '%s\n' "$zinfo" | sed -n 's/^[[:space:]]*ports:[[:space:]]*//p' | head -1)
        services=$(printf '%s\n' "$zinfo" | sed -n 's/^[[:space:]]*services:[[:space:]]*//p' | head -1)
        rich=$(printf '%s\n' "$zinfo" | awk '/^[[:space:]]*rich rules:/{p=1;next} p{print}')

        port_in_zone=0
        printf '%s\n' "$ports" | grep -Eq "(^|[[:space:]])${PORT}/tcp([[:space:]]|$)" && port_in_zone=1
        printf '%s\n' "$rich" | grep -Eq "port=\"?${PORT}\"?" && port_in_zone=1

        rich_deny=$(printf '%s\n' "$rich" | grep -Ei 'reject|drop' || true)
        if [ -n "$rich_deny" ] && [ "$port_in_zone" -eq 0 ]; then
          FWD_BLOCK_REASON="${FWD_BLOCK_REASON}
zone ${z}: rich rules reject/drop:
${rich_deny}"
        fi

        if [ "$port_in_zone" -eq 0 ]; then
          case "$target" in
            DROP|REJECT|%%REJECT%%|default|"")
              FWD_BLOCK_REASON="${FWD_BLOCK_REASON}
zone ${z}: target=${target:-default}; ports=${ports:-(пусто)}; services=${services:-(пусто)}; порт ${PORT}/tcp не разрешён"
              ;;
          esac
        fi
      done

      if [ "$FWD_PORT_OPEN" = "yes" ]; then
        FWD_BLOCK_REASON=""
      elif [ -z "$FWD_BLOCK_REASON" ]; then
        FWD_BLOCK_REASON="firewalld --query-port=${PORT}/tcp = no"
      fi
      ;;
  esac
fi

# --- ufw ---
UFW_ON=0
UFW_BLOCK=""
if command -v ufw >/dev/null 2>&1; then
  UFW_STATUS=$(ufw status verbose 2>/dev/null || true)
  if printf '%s\n' "$UFW_STATUS" | grep -qi 'Status: active'; then
    UFW_ON=1
    if ! printf '%s\n' "$UFW_STATUS" | grep -Eq "${PORT}/tcp.*ALLOW|ALLOW.*${PORT}/tcp"; then
      UFW_BLOCK="ufw активен и нет ALLOW на ${PORT}/tcp"
      deny_lines=$(printf '%s\n' "$UFW_STATUS" | grep -Ei "${PORT}|DENY|REJECT" | head -10 || true)
      [ -n "$deny_lines" ] && UFW_BLOCK="${UFW_BLOCK}
${deny_lines}"
    fi
  fi
fi

# --- iptables (без Docker) ---
IPT_POLICY="нет"
IPT_PORT_HINT=""
IPT_INPUT_DROP=""
IPT_SZI=""
if command -v iptables >/dev/null 2>&1; then
  IPT_POLICY=$(iptables -L INPUT -n 2>/dev/null | sed -n '1s/.*(policy \([A-Za-z]*\)).*/\1/p' | head -1)
  [ -n "$IPT_POLICY" ] || IPT_POLICY="не определена"
  IPT_FULL=$(iptables-save 2>/dev/null || true)
  IPT_PORT_HINT=$(printf '%s\n' "$IPT_FULL" | grep -E -- "--dport ${PORT}|dport ${PORT}" | grep -vi DOCKER || true)
  IPT_SZI=$(printf '%s\n' "$IPT_FULL" | grep -Ei '^:(kesl|kav|kaspersky|drweb|secret|vipnet|continent)' | head -10 || true)
  IPT_INPUT_DROP=$(printf '%s\n' "$IPT_FULL" | grep -E '^-A (INPUT|INPUT_|kesl|KESL|kav|KAV)' | grep -E ' -(j|g) (DROP|REJECT)' | grep -vi DOCKER || true)
fi

NFT_PORT_DROP=""
if command -v nft >/dev/null 2>&1; then
  NFT_RS=$(nft list ruleset 2>/dev/null || true)
  NFT_PORT_DROP=$(printf '%s\n' "$NFT_RS" | grep -E "${PORT}" | grep -Ei 'drop|reject' | grep -vi docker || true)
fi

KESL=0
[ -n "$IPT_SZI" ] && KESL=1
dpkg -l 2>/dev/null | grep -Eqi 'kesl|kaspersky' && KESL=1
pgrep -a kesl >/dev/null 2>&1 && KESL=1

HOST_FW_BAD=0
BLOCK_WHAT=""

if [ "$FWD_ON" -eq 1 ] && [ "$FWD_PORT_OPEN" = "no" ]; then
  HOST_FW_BAD=1
  BLOCK_WHAT="${FWD_BLOCK_REASON:-firewalld: порт ${PORT}/tcp не разрешён}"
fi
if [ "$UFW_ON" -eq 1 ] && [ -n "$UFW_BLOCK" ]; then
  HOST_FW_BAD=1
  BLOCK_WHAT="${BLOCK_WHAT:+$BLOCK_WHAT
}$UFW_BLOCK"
fi
if [ "$IPT_POLICY" = "DROP" ] || [ "$IPT_POLICY" = "REJECT" ]; then
  HOST_FW_BAD=1
  BLOCK_WHAT="${BLOCK_WHAT:+$BLOCK_WHAT
}iptables INPUT policy = ${IPT_POLICY}"
fi
if printf '%s\n' "$IPT_PORT_HINT" | grep -Eq 'DROP|REJECT'; then
  HOST_FW_BAD=1
  BLOCK_WHAT="${BLOCK_WHAT:+$BLOCK_WHAT
}iptables правило на ${PORT}:
$(printf '%s\n' "$IPT_PORT_HINT" | grep -E 'DROP|REJECT' | head -5)"
fi
if [ -n "$IPT_INPUT_DROP" ] && [ "$FWD_ON" -eq 0 ]; then
  # при активном firewalld его DROP в цепочках нормальны и уже разобраны выше
  HOST_FW_BAD=1
  BLOCK_WHAT="${BLOCK_WHAT:+$BLOCK_WHAT
}iptables DROP/REJECT:
$(printf '%s\n' "$IPT_INPUT_DROP" | head -5)"
fi
if [ -n "$NFT_PORT_DROP" ]; then
  HOST_FW_BAD=1
  BLOCK_WHAT="${BLOCK_WHAT:+$BLOCK_WHAT
}nft:
$(printf '%s\n' "$NFT_PORT_DROP" | head -5)"
fi

printf '\n========== ИТОГ ==========\n'
printf 'Хост: %s\n\n' "$(hostname)"

if [ "$LISTEN_ALL" -eq 1 ]; then
  ok "Порт ${PORT} слушается снаружи"
elif [ "$LISTEN_LOCAL" -eq 1 ]; then
  bad "Порт ${PORT} только на localhost"
else
  bad "Порт ${PORT} не слушается"
fi

if [ "$HEALTH" = "ok" ]; then
  ok "Локальный /health = ok"
else
  bad "Локальный /health не отвечает"
fi

if [ -n "$LISTEN_USERS" ]; then
  info "Слушает: ${LISTEN_USERS}"
elif [ -n "$AGENT_PS" ]; then
  info "Процесс: ${AGENT_PS}"
fi

case "$IPT_POLICY" in
  ACCEPT) ok "iptables INPUT policy = ACCEPT" ;;
  DROP|REJECT) bad "iptables INPUT policy = ${IPT_POLICY}" ;;
  *) info "iptables INPUT policy = ${IPT_POLICY}" ;;
esac

if [ "$FWD_ON" -eq 1 ]; then
  if [ "$FWD_PORT_OPEN" = "yes" ]; then
    ok "firewalld: порт ${PORT}/tcp разрешён"
  else
    bad "firewalld: порт ${PORT}/tcp НЕ разрешён"
    if [ -n "$FWD_BLOCK_REASON" ]; then
      bad "Что режет:"
      printf '%s\n' "$FWD_BLOCK_REASON" | sed '/^$/d' | sed 's/^/       /'
    fi
  fi
  if [ -n "$FWD_ZONE_DUMP" ]; then
    info "Зоны (без docker/libvirt):"
    printf '%s\n' "$FWD_ZONE_DUMP" | sed '/^$/d' | sed 's/^/       /'
  fi
else
  info "firewalld не активен"
fi

if [ "$UFW_ON" -eq 1 ]; then
  if [ -n "$UFW_BLOCK" ]; then
    bad "$UFW_BLOCK"
  else
    ok "ufw активен, ${PORT}/tcp похоже разрешён"
  fi
fi

[ "$KESL" -eq 1 ] && info "KESL/Касперский установлен"

printf '\n========== ВЕРДИКТ ==========\n'
if [ "$AGENT_OK" -ne 1 ]; then
  bad "Агент локально не готов (listen/health)"
elif [ "$HOST_FW_BAD" -eq 1 ]; then
  bad "Виноват локальный фаервол"
  printf '%s\n' "$BLOCK_WHAT" | sed '/^$/d' | sed 's/^/       /'
else
  ok "Агент жив; локальный фаервол порт ${PORT} не режет"
fi
