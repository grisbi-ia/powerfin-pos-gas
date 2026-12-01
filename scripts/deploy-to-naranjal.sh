#!/usr/bin/env bash
#
# deploy-to-naranjal.sh — DEPRECADO. Se mantiene solo por compatibilidad.
#
# El deploy ya no se clona por estación: la configuración sale de la ficha
# docs/estaciones/neoguayas-naranjal/ESTACION.env y el motor es estacion.sh.
#
#   ./scripts/estacion.sh naranjal deploy            # los 4 componentes
#   ./scripts/estacion.sh naranjal deploy backend    # solo uno
#   ./scripts/estacion.sh naranjal all               # server + deploy
#
set -euo pipefail
mapfile -t args < <(printf '%s\n' "$@" | grep -v -E '^(local|remote)$' || true)
echo "⚠  deploy-to-naranjal.sh está deprecado → usando scripts/estacion.sh" >&2
exec "$(dirname "${BASH_SOURCE[0]}")/estacion.sh" naranjal deploy "${args[@]}"
