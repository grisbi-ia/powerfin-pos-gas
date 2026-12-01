#!/usr/bin/env bash
#
# ufw-naranjal.sh — Firewall del servidor NEOGUAYAS NARANJAL (192.168.0.25)
#
# Modelo (decidido 2026-12-01): el perímetro es la LAN de la sucursal.
#   · 80 (redirige a HTTPS) · 443 · 8443        → toda la LAN 192.168.0.0/24
#   · 22 (SSH)                                  → como esté configurado hoy, no se toca
#   · 5173 / 5174 / 8090 (debug, sin token)     → solo equipos de soporte, por IP
#
# El 80 existe solo para redirigir: un celular que escribe la IP pelada entra por
# http:// y antes fallaba con "no se puede acceder al sitio".
#
# Por qué: las reglas por IP para 443/8443 se rompían cada vez que el DHCP
# cambiaba la IP de un equipo (pasó el 2026-12-01 con la laptop de desarrollo,
# .130 → .138). nginx ya restringe a `allow 192.168.0.0/24`, así que ufw solo
# decide "quién llega a nginx" y nginx decide el resto. Una decisión por capa.
#
# USO (en el servidor):
#   ./ufw-naranjal.sh              → aplica el estado deseado (idempotente)
#   ./ufw-naranjal.sh --status     → solo muestra el estado actual
#   ./ufw-naranjal.sh --dry-run    → muestra qué haría, sin cambiar nada
#
# Es idempotente: si una regla ya existe, ufw responde "Skipping adding
# existing rule" y no se duplica. También converge: borra las reglas viejas
# por IP en 443/8443, que quedan cubiertas por la regla de LAN.
#
set -euo pipefail

LAN="192.168.0.0/24"
UI_PORTS=(80 443 8443)

# Puertos de debug: solo equipos de soporte. Formato "host:puerto,puerto"
SUPPORT_MATRIX=(
  "192.168.0.138:5173,5174,8090"   # laptop de desarrollo
  "192.168.0.143:5173,5174,8090"   # PC de isla / tablet de soporte
  "192.168.0.130:5173,8090"        # equipo anterior de soporte
)

MODE="apply"
for arg in "$@"; do
  case "$arg" in
    --status)  MODE="status" ;;
    --dry-run) MODE="dry-run" ;;
    -h|--help) sed -n '2,30p' "$0"; exit 0 ;;
    *) echo "Opción desconocida: $arg (usar --status | --dry-run | --help)" >&2; exit 2 ;;
  esac
done

if [[ $EUID -ne 0 ]]; then
  echo "ERROR: correr con sudo (necesita ufw)." >&2
  exit 1
fi

if [[ "$MODE" == "status" ]]; then
  ufw status numbered
  exit 0
fi

DRY_RUN=0
[[ "$MODE" == "dry-run" ]] && DRY_RUN=1

run() {
  if [[ $DRY_RUN -eq 1 ]]; then
    echo "  [dry-run] $*"
  else
    "$@"
  fi
}

echo "== Reglas de LAN para la UI de producción (${UI_PORTS[*]}) =="
for p in "${UI_PORTS[@]}"; do
  run ufw allow from "$LAN" to any port "$p" proto tcp
done

echo
echo "== Reglas por IP para puertos de debug =="
for entry in "${SUPPORT_MATRIX[@]}"; do
  host="${entry%%:*}"
  ports="${entry#*:}"
  IFS=',' read -r -a list <<< "$ports"
  for p in "${list[@]}"; do
    run ufw allow from "$host" to any port "$p" proto tcp
  done
done

echo
echo "== Convergencia: dejar una sola forma por regla (proto tcp) =="
# Two things are redundant once the block above has run:
#   1. legacy rules declared without `proto tcp` (e.g. `443` instead of `443/tcp`)
#      — this script always declares proto tcp, so the bare form is residue;
#   2. per-IP rules on 80/443/8443 — the LAN rule already covers every host.
# Both are collected from a single status snapshot and deleted in descending
# order so the rule numbers stay valid while deleting.
MANAGED_RE='80|443|8443|5173|5174|8090'
# Snapshot once, then parse it twice; `|| true` because "no matches" is the
# desired end state, not a failure (and `set -o pipefail` would abort on it).
SNAPSHOT=$(ufw status numbered)
STALE=$({ echo "$SNAPSHOT" \
  | grep -E "^\[ *[0-9]+\] ($MANAGED_RE) " \
  | sed -n 's/^\[ *\([0-9]*\)\].*/\1/p' \
  ; echo "$SNAPSHOT" \
  | grep -E "^\[ *[0-9]+\] (80|443|8443)/tcp " \
  | grep -E '192\.168\.[0-9]+\.[0-9]+ ' \
  | sed -n 's/^\[ *\([0-9]*\)\].*/\1/p' \
  ; } | sort -rnu || true)
if [[ -z "$STALE" ]]; then
  echo "  nada que borrar"
else
  for n in $STALE; do
    echo "  borrando regla [$n]"
    run ufw --force delete "$n"
  done
fi

echo
echo "== Estado final =="
ufw status numbered
