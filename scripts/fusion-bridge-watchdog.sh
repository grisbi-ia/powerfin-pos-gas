#!/bin/bash
# Powerfin FusionBridge watchdog
# Restart the bridge when /health stops answering (hung JVM after OOM,
# dead event loop holding the listening socket). systemd Restart=always
# does NOT cover this case because the process never exits.
set -u
URL="http://127.0.0.1:8090/health"
STATE="/run/fusion-bridge-watchdog.fail"

# 200 = bridge OK y conectado al Fusion
# 503 = bridge VIVO pero sin conexión al Synergy (DEGRADED) -> NO es un cuelgue
# 000 = el JVM no responde (puerto abierto pero event loop muerto) -> sí es cuelgue
code=$(curl -s -m 10 -o /dev/null -w '%{http_code}' "$URL" 2>/dev/null || true)
case "$code" in
    200|503)
        rm -f "$STATE"
        exit 0
        ;;
esac

n=$(cat "$STATE" 2>/dev/null || echo 0)
n=$((n + 1))
echo "$n" > "$STATE"
logger -t fusion-bridge-watchdog "health check FAILED ($n/2)"

if [ "$n" -ge 2 ]; then
    logger -t fusion-bridge-watchdog "bridge unresponsive -> systemctl restart fusion-bridge"
    systemctl restart fusion-bridge
    rm -f "$STATE"
fi
