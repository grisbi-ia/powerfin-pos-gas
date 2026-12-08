#!/usr/bin/env bash
#
# estacion.sh — Configuración e instalación de UNA estación, desde su ficha.
#
# PROBLEMA QUE RESUELVE
#   Antes, cada estación obligaba a editar a mano el unit de systemd, el vhost de
#   nginx, las reglas de ufw, las filas de system_config y a clonar el script de
#   deploy. Cinco lugares, cuatro de ellos fuera de la base de datos.
#   Ahora hay UN archivo por estación: docs/estaciones/<est>/ESTACION.env.
#
# USO (desde la máquina de desarrollo)
#   ./scripts/estacion.sh <estacion> check           # valida la ficha y la conexión
#   ./scripts/estacion.sh <estacion> firewall        # ufw (perímetro = LAN)
#   ./scripts/estacion.sh <estacion> bridge          # env del FusionBridge + restart
#   ./scripts/estacion.sh <estacion> nginx           # vhost generado desde la ficha
#   ./scripts/estacion.sh <estacion> db              # filas NO secretas de system_config
#   ./scripts/estacion.sh <estacion> hosts           # dominios permitidos por los dev servers
#   ./scripts/estacion.sh <estacion> deploy [comp..]  # backend|fusion|frontend|admin
#   ./scripts/estacion.sh <estacion> all             # todo lo anterior, en orden
#
# OPCIONES
#   --host lan|remote   fuerza la ruta (por defecto SSH_PREFER de la ficha)
#   --dry-run           muestra qué haría; no escribe nada
#   --yes               no pregunta (uso en automatización)
#
# GARANTÍAS
#   · Idempotente: correrlo N veces deja el servidor igual.
#   · No toca nada destructivo: los archivos se respaldan antes de reemplazarse
#     y `nginx -t` falla ⇒ restaura el respaldo automáticamente.
#   · Nunca inventa valores: si la ficha tiene PENDIENTE, aborta y dice cuál.
#   · Los secretos NO viven en la ficha: se leen del entorno (DATAGO_API_KEY,
#     KEY49_API_KEY) y nunca se imprimen.
#
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FICHAS_DIR="$REPO_ROOT/docs/estaciones"

ACTION=""
STATION_ARG=""
HOST_OVERRIDE=""
DRY_RUN=0
ASSUME_YES=0
# Components to deploy. Either positional (`… deploy backend frontend`) or the
# TARGETS env var — the `${TARGETS:-}` default used to be a bare `TARGETS=""`,
# which silently discarded the env var and redeployed all four components
# (including a needless FusionBridge restart during a Naranjal deploy).
TARGETS="${TARGETS:-}"

# ── Salida ─────────────────────────────────────────────────────────────
GREEN='\033[0;32m'; YELLOW='\033[1;33m'; CYAN='\033[0;36m'; RED='\033[0;31m'; NC='\033[0m'
ok()    { echo -e "${GREEN}✔ $*${NC}"; }
info()  { echo -e "${CYAN}→ $*${NC}"; }
warn()  { echo -e "${YELLOW}⚠  $*${NC}"; }
die()   { echo -e "${RED}✖ $*${NC}" >&2; exit 1; }

usage() {
    sed -n '3,29p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
    exit "${1:-0}"
}

# ── Argumentos ─────────────────────────────────────────────────────────
while [[ $# -gt 0 ]]; do
    case "$1" in
        --host)    HOST_OVERRIDE="${2:-}"; shift 2 ;;
        --dry-run) DRY_RUN=1; shift ;;
        --yes|-y)  ASSUME_YES=1; shift ;;
        -h|--help) usage 0 ;;
        -*)        usage 2 ;;
        *)
            if [[ -z "$STATION_ARG" ]]; then STATION_ARG="$1"
            elif [[ -z "$ACTION" ]];     then ACTION="$1"
            else TARGETS="$TARGETS $1"
            fi
            shift ;;
    esac
done

[[ -n "$STATION_ARG" && -n "$ACTION" ]] || usage 2

# ── Resolver la ficha ──────────────────────────────────────────────────
resolve_ficha() {
    local want="$1" dir
    for dir in "$FICHAS_DIR/neoguayas-$want" "$FICHAS_DIR/$want"; do
        [[ -f "$dir/ESTACION.env" ]] && { echo "$dir/ESTACION.env"; return; }
    done
    for dir in "$FICHAS_DIR"/*-"$want"; do
        [[ -f "$dir/ESTACION.env" ]] && { echo "$dir/ESTACION.env"; return; }
    done
    die "No existe la ficha de '$want'. Opciones: $(ls -d "$FICHAS_DIR"/*/ 2>/dev/null | xargs -n1 basename | tr '\n' ' ')"
}

FICHA="$(resolve_ficha "$STATION_ARG")"
# shellcheck disable=SC1090
set -a; source "$FICHA"; set +a

# ── Validación ─────────────────────────────────────────────────────────
missing=()

need() {  # need VAR
    local name="$1" value="${!1:-}"
    if [[ -z "$value" || "$value" == "PENDIENTE" ]]; then missing+=("$name"); fi
}

need STATION_NAME
need LAN
need SERVER_LAN
need SSH_USER

case "$ACTION" in
    firewall) need UI_PORTS ;;
    bridge)   need FUSION_IP; need FUSION_PORT ;;
    nginx)    need SERVER_LAN; need ADMIN_PORT ;;
    db)       need DB_NAME ;;
    deploy|hosts) ;;
    check|all) ;;
    *) die "Acción desconocida: $ACTION (usar --help)" ;;
esac

if [[ ${#missing[@]} -gt 0 ]]; then
    die "La ficha $FICHA tiene valores sin completar: ${missing[*]}. Completalos antes de tocar el servidor."
fi

[[ "${NGINX_MANAGED:-false}" == "true" || "$ACTION" != "nginx" ]] \
    || die "NGINX_MANAGED=false en $FICHA: el vhost de esta estación no se gestiona desde acá."

# ── Destino SSH ────────────────────────────────────────────────────────
HOST_SEL="${HOST_OVERRIDE:-${SSH_PREFER:-lan}}"
case "$HOST_SEL" in
    lan)    SSH_TARGET="$SSH_USER@$SERVER_LAN" ;;
    remote) SSH_TARGET="$SSH_USER@${SERVER_TS:?falta SERVER_TS en la ficha}" ;;
    *)      die "--host debe ser lan o remote (recibí '$HOST_SEL')" ;;
esac

ssh_ok() {
    ssh -o BatchMode=yes -o ConnectTimeout=8 "$SSH_TARGET" true 2>/dev/null
}

require_ssh() {
    ssh_ok || die "No puedo entrar a $SSH_TARGET (¿VPN/Tailscale? ¿llave?). Probá --host $([[ "$HOST_SEL" == lan ]] && echo remote || echo lan)."
}

# ── Helpers de aplicación de archivos ──────────────────────────────────
# Compara con el archivo vivo, muestra el diff y solo escribe si cambió.
apply_file() {  # apply_file <ruta-remota> <etiqueta> ; contenido por stdin
    local path="$1" label="$2" content live
    content="$(cat)"

    if ! live="$(ssh "$SSH_TARGET" "sudo cat '$path'" 2>/dev/null)"; then
        info "$label: no existe todavía en el servidor → se crea"
    elif [[ "$live" == "$content" ]]; then
        ok "$label sin cambios"
        return 0
    else
        info "$label: difiere de lo que hay en el servidor"
        diff -u <(printf '%s\n' "$live") <(printf '%s\n' "$content") | sed 's/^/    /' || true
    fi

    if [[ $DRY_RUN -eq 1 ]]; then
        warn "[dry-run] no se escribe $path"
        return 0
    fi

    if [[ -n "${live:-}" ]]; then
        ssh "$SSH_TARGET" "sudo cp -a '$path' '$path.bak.\$(date +%Y%m%d-%H%M%S)'"
    fi
    printf '%s\n' "$content" | ssh "$SSH_TARGET" "sudo tee '$path' >/dev/null" \
        || die "no se pudo escribir $path (¿falta el directorio? usar sudo mkdir -p)"
    ok "$label aplicado"
}

# ── Generadores de contenido ───────────────────────────────────────────
cors_origins() {
    # El navegador manda Origin en TODO POST: si el origen no está acá, el bridge
    # responde 403 "CORS Rejected" y el POS dice "Authorization failed".
    local origins="https://$SERVER_LAN,http://$SERVER_LAN,http://$SERVER_LAN:5173,http://$SERVER_LAN:5174,http://127.0.0.1:5173"
    [[ -n "${PUBLIC_HOST:-}" && "$PUBLIC_HOST" != "PENDIENTE" ]] && origins="https://$PUBLIC_HOST,$origins"
    echo "${origins}${CORS_EXTRA:+,$CORS_EXTRA}"
}

render_unit() {
    cat <<EOF
[Unit]
Description=Powerfin FusionBridge — Wayne Synergy TCP Bridge
After=network.target

[Service]
Type=simple
User=$SSH_USER
WorkingDirectory=/opt/powerfin/pos/fusion-bridge

ExecStart=/usr/bin/java \\
    -Xms64m -Xmx256m \\
    -jar quarkus-run.jar

Restart=always
RestartSec=10

# Límite de memoria del cgroup. Vive en el SERVIDOR, no viaja en el JAR:
# sin esto, una fuga de memoria se come el host.
MemoryMax=1200M

Environment="FUSION_IP=$FUSION_IP"
Environment="FUSION_PORT=$FUSION_PORT"
Environment="POWERFIN_URL=$POWERFIN_URL"
Environment="PRINTER_POLICY=$PRINTER_POLICY"
Environment="QUARKUS_HTTP_CORS_ORIGINS=$(cors_origins)"

StandardOutput=journal
StandardError=journal
SyslogIdentifier=fusion-bridge

[Install]
WantedBy=multi-user.target
EOF
}

render_nginx() {
    local names="$SERVER_LAN"
    [[ -n "${PUBLIC_HOST:-}" && "$PUBLIC_HOST" != "PENDIENTE" ]] && names="$names $PUBLIC_HOST"

    cat <<EOF
# Powerfin POS — HTTPS para POS, Admin, API y Bridge
# GENERADO por scripts/estacion.sh desde $FICHA
# NO editar a mano: se sobrescribe. Cambiar la ficha y volver a correrlo.
# Certificado autofirmado con SAN (los navegadores modernos ignoran el CN solo)

server {
    listen 443 ssl;
    server_name $names;

    ssl_certificate     /etc/nginx/ssl/pos-cert.pem;
    ssl_certificate_key /etc/nginx/ssl/pos-key.pem;
    ssl_protocols       TLSv1.2 TLSv1.3;

    allow $LAN;
    deny all;

    # Login: límite por IP contra fuerza bruta de PIN/contraseña.
    # La zona se define en /etc/nginx/conf.d/powerfin-auth-ratelimit.conf
    # (limit_req_zone solo es válido en el contexto http).
    location = /api/pos/auth/login {
        limit_req zone=powerfin_auth burst=5 nodelay;
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
    }

    location = /api/admin/auth/login {
        limit_req zone=powerfin_auth burst=5 nodelay;
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
    }

    # POS (vite dev: HMR + SSE)
    location / {
        proxy_pass http://127.0.0.1:5173;
        proxy_http_version 1.1;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_read_timeout 3600s;
    }

    # POS Backend API
    location /api/ {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_read_timeout 60s;
    }

    # FusionBridge (REST + SSE): sin buffer o el SSE no llega
    location /bridge/ {
        proxy_pass http://127.0.0.1:8090/;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header Connection '';
        proxy_buffering off;
        proxy_cache off;
        proxy_read_timeout 3600s;
        chunked_transfer_encoding on;
    }
}

# Admin en su propio puerto (no tiene paths.base, no se puede publicar en /admin)
server {
    listen $ADMIN_PORT ssl;
    server_name $names;

    ssl_certificate     /etc/nginx/ssl/pos-cert.pem;
    ssl_certificate_key /etc/nginx/ssl/pos-key.pem;

    allow $LAN;
    deny all;

    # El Admin pide su login por /api/* (proxy de Vite hacia :8080).
    location = /api/admin/auth/login {
        limit_req zone=powerfin_auth burst=5 nodelay;
        proxy_pass http://127.0.0.1:5174;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
    }

    location / {
        proxy_pass http://127.0.0.1:5174;
        proxy_http_version 1.1;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
    }
}
EOF

    [[ "${NGINX_HTTP_REDIRECT:-false}" == "true" ]] \
        && echo "include /etc/nginx/snippets/powerfin-pos-http-redirect.conf;"
}

# Zona de rate limiting para los logins (POS y Admin).
# `limit_req_zone` solo es válido en el contexto `http`, por eso vive en
# /etc/nginx/conf.d/ y no dentro del vhost. Ajustable por ficha con
# LOGIN_RATE_RPM (default 15 rpm por IP, con burst 5).
render_auth_ratelimit() {
    local rpm="${LOGIN_RATE_RPM:-15}"
    cat <<EOF
# GENERADO por scripts/estacion.sh desde $FICHA — NO editar a mano.
# Limita los intentos de login por IP: sin esto un PIN de 4 dígitos se puede
# recorrer por fuerza bruta desde internet (PAUTE tiene el Admin publicado).
limit_req_zone \$binary_remote_addr zone=powerfin_auth:10m rate=${rpm}r/m;
limit_req_status 429;
EOF
}

render_http_redirect() {
    local names="$SERVER_LAN"
    [[ -n "${PUBLIC_HOST:-}" && "$PUBLIC_HOST" != "PENDIENTE" ]] && names="$names $PUBLIC_HOST"

    cat <<EOF
# GENERADO por scripts/estacion.sh desde $FICHA — NO editar a mano.
# HTTP → HTTPS. Una IP pelada en la barra del celular entra por http:// (puerto
# 80) y sin esto falla con "no se puede acceder al sitio".
server {
    listen 80 default_server;
    server_name $names _;

    allow $LAN;
    deny all;

    return 301 https://\$host\$request_uri;
}
EOF
}

# ── Acciones ───────────────────────────────────────────────────────────
action_check() {
    info "Ficha: $FICHA"
    printf '    %-18s %s\n' "Estación" "$STATION_NAME" "LAN" "$LAN" "Servidor (LAN)" "$SERVER_LAN" "Servidor (Tailscale)" "${SERVER_TS:-—}" "Synergy" "$FUSION_IP:$FUSION_PORT" "Dominio" "${PUBLIC_HOST:-—}" "UI abierta a la LAN" "$UI_PORTS" "Debug (solo soporte)" "${SUPPORT_IPS:-ninguno} → $DEBUG_PORTS" "nginx gestionado" "$NGINX_MANAGED"
    echo
    if ssh_ok; then
        ok "SSH OK a $SSH_TARGET"
        ssh "$SSH_TARGET" 'curl -s -m 4 -o /dev/null -w "    health backend  :8080 → %{http_code}\n" http://127.0.0.1:8080/health; curl -s -m 4 -o /dev/null -w "    health bridge   :8090 → %{http_code}\n" http://127.0.0.1:8090/health' || true
    else
        warn "No puedo entrar a $SSH_TARGET (probá: --host $([[ "$HOST_SEL" == lan ]] && echo remote || echo lan))"
    fi
}

action_firewall() {
    require_ssh
    info "Firewall: UI [$UI_PORTS] abierta a $LAN; debug [$DEBUG_PORTS] solo a [${SUPPORT_IPS:-nadie}]"
    [[ $DRY_RUN -eq 1 ]] && { warn "[dry-run] no se modifica ufw"; return 0; }

    ssh "$SSH_TARGET" 'sudo bash -s' <<EOF
set -e
for p in $UI_PORTS; do ufw allow from "$LAN" to any port "\$p" proto tcp >/dev/null; done
$(for ip in ${SUPPORT_IPS:-}; do for p in $DEBUG_PORTS; do echo "ufw allow from $ip to any port $p proto tcp >/dev/null"; done; done)

# Convergencia: nada de reglas por IP en los puertos de la UI (las cubre la LAN)
# ni reglas declaradas sin proto tcp.
SNAP="\$(ufw status numbered)"
STALE="\$({ echo "\$SNAP" | grep -E '^\[ *[0-9]+\] ($(echo $UI_PORTS | tr ' ' '|')) ' | sed -n 's/^\[ *\([0-9]*\)\].*/\1/p'
         for p in $UI_PORTS; do echo "\$SNAP" | grep -E "^\[ *[0-9]+\] \$p/tcp " | grep -E '192\.168\.[0-9]+\.[0-9]+ ' | sed -n 's/^\[ *\([0-9]*\)\].*/\1/p'; done
       } | sort -rnu || true)"
for n in \$STALE; do ufw --force delete "\$n" >/dev/null; done
echo "  reglas finales:"
ufw status | sed -n '3,40p' | sed 's/^/    /'
EOF
    ok "Firewall configurado"
}

action_bridge() {
    require_ssh
    info "FusionBridge: FUSION_IP=$FUSION_IP · CORS=$(cors_origins)"
    render_unit | apply_file /etc/systemd/system/fusion-bridge.service "unit fusion-bridge"

    [[ $DRY_RUN -eq 1 ]] && return 0
    ssh "$SSH_TARGET" "sudo systemctl daemon-reload && sudo systemctl restart fusion-bridge"
    sleep 10
    if ssh "$SSH_TARGET" 'curl -s -m 5 http://127.0.0.1:8090/health | grep -q fusionConnected'; then
        ok "bridge arriba: $(ssh "$SSH_TARGET" 'curl -s -m 5 http://127.0.0.1:8090/health')"
    else
        warn "el bridge no responde /health todavía — revisar: journalctl -u fusion-bridge"
    fi
}

action_nginx() {
    require_ssh
    info "nginx: vhost generado desde la ficha"

    if [[ "${NGINX_HTTP_REDIRECT:-false}" == "true" ]]; then
        render_http_redirect | apply_file /etc/nginx/snippets/powerfin-pos-http-redirect.conf "snippet http→https"
    fi
    # La zona debe existir ANTES del vhost que la referencia, o `nginx -t` falla.
    render_auth_ratelimit | apply_file /etc/nginx/conf.d/powerfin-auth-ratelimit.conf "rate limit de login"
    render_nginx | apply_file /etc/nginx/sites-available/powerfin-pos "vhost powerfin-pos"

    [[ $DRY_RUN -eq 1 ]] && return 0

    # Si la config queda inválida, se restaura el último respaldo: nunca se deja
    # nginx sin poder recargar.
    if ssh "$SSH_TARGET" 'sudo nginx -t 2>&1' >/dev/null; then
        ssh "$SSH_TARGET" 'sudo systemctl reload nginx'
        ok "nginx recargado"
    else
        warn "nginx -t FALLÓ → restaurando respaldos"
        ssh "$SSH_TARGET" 'for f in /etc/nginx/sites-available/powerfin-pos /etc/nginx/snippets/powerfin-pos-http-redirect.conf /etc/nginx/conf.d/powerfin-auth-ratelimit.conf; do b=$(ls -1t $f.bak.* 2>/dev/null | head -1); [ -n "$b" ] && sudo cp -a "$b" "$f"; done; sudo nginx -t && sudo systemctl reload nginx'
        die "config generada inválida; se restauró la anterior (revisar el diff de arriba)"
    fi
}

action_db() {
    require_ssh
    if [[ -z "${SYS_CONFIG:-}" ]]; then
        warn "SYS_CONFIG vacío en la ficha: no se escribe nada en la base de datos"
        return 0
    fi

    local sql="" pair k v secret_note=""
    for pair in $SYS_CONFIG; do
        k="${pair%%=*}"; v="${pair#*=}"
        sql+="INSERT INTO system_config (key, value) VALUES ('$k', '$v') ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = now();"$'\n'
    done

    # Secretos: del entorno, nunca de la ficha ni del repo.
    if [[ -n "${DATAGO_API_KEY:-}" ]]; then
        sql+="INSERT INTO system_config (key, value) VALUES ('datago_api_key', '$DATAGO_API_KEY') ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = now();"$'\n'
        secret_note+=" datago_api_key"
    fi
    if [[ -n "${KEY49_API_KEY:-}" ]]; then
        sql+="INSERT INTO system_config (key, value) VALUES ('key49_api_key', '$KEY49_API_KEY') ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = now();"$'\n'
        secret_note+=" key49_api_key"
    fi

    info "system_config no secreto: $(echo "$SYS_CONFIG" | grep -o '[a-z_]*=' | tr -d '=' | tr '\n' ' ')"
    [[ -n "$secret_note" ]] && info "secretos desde el entorno:$secret_note" || warn "sin secretos en el entorno (DATAGO_API_KEY / KEY49_API_KEY): no se tocan"

    [[ $DRY_RUN -eq 1 ]] && { warn "[dry-run] no se escribe en la BD"; return 0; }

    printf '%s' "$sql" | ssh "$SSH_TARGET" "sudo -u postgres psql -d $DB_NAME -v ON_ERROR_STOP=1 -q" \
        && ok "system_config actualizado en $DB_NAME"
}

# ── Hosts permitidos por los dev servers (POS/Admin) ───────────────────
# Vite (>=5.4.12 / 6.x) rechaza peticiones cuyo Host no esté declarado, para
# evitar DNS rebinding. El navegador muestra:
#   "Blocked request. This host (<dominio>) is not allowed."
# El POS y el Admin corren como dev server detrás de nginx en cada estación, así
# que el dominio de la sucursal tiene que estar declarado. Se escribe como
# drop-in de systemd (el unit original no se toca) y sale de la ficha.
action_hosts() {
    require_ssh
    local hosts="${PUBLIC_HOST:-},$SERVER_LAN,localhost,127.0.0.1"
    hosts="$(echo "$hosts" | tr -d ' ')"
    info "hosts permitidos por Vite: $hosts"

    local unit
    for unit in pos-frontend admin-frontend; do
        local file="/etc/systemd/system/$unit.service.d/allowed-hosts.conf"
        local desired="Environment=\"VITE_ALLOWED_HOSTS=$hosts\""

        if ssh "$SSH_TARGET" "sudo test -f '$file' && sudo grep -qxF '$desired' '$file'"; then
            ok "$unit: hosts ya configurados"
            continue
        fi

        # El drop-in vive en un directorio que puede no existir todavía.
        ssh "$SSH_TARGET" "sudo mkdir -p '/etc/systemd/system/$unit.service.d'" \
            || die "no se pudo crear el directorio del drop-in de $unit"

        local content
        content=$(printf '%s\n%s\n%s\n%s\n' \
            '# Generado por scripts/estacion.sh <estacion> hosts — no editar a mano.' \
            '# Vite bloquea hosts desconocidos ("Blocked request. This host ... is not allowed").' \
            '[Service]' \
            "$desired")

        printf '%s\n' "$content" | apply_file "$file" "$unit → allowed-hosts.conf" || return 1

        if [[ $DRY_RUN -eq 1 ]]; then
            warn "[dry-run] no se reinicia $unit"
            continue
        fi
        ssh "$SSH_TARGET" "sudo systemctl daemon-reload && sudo systemctl restart '$unit'" \
            || die "no se pudo reiniciar $unit"
        ok "$unit reiniciado"
    done

    [[ $DRY_RUN -eq 1 ]] && return 0

    sleep 4
    ssh "$SSH_TARGET" 'for p in 5173 5174; do printf "    :%s → " $p; curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:$p/ || true; done'
    ok "hosts aplicados (POS + Admin)"
}

action_deploy() {
    require_ssh
    local targets="${TARGETS:-backend fusion frontend admin}"
    targets="$(echo "$targets" | xargs)"   # normalizar espacios
    info "Deploy de [$targets] a $SSH_TARGET"

    # Los frontends se compilan en el servidor; el bridge, acá (no hay JDK allá).
    local pre="/home/app/powerfin-deploy"

    if [[ $DRY_RUN -eq 1 ]]; then
        for t in $targets; do
            case "$t" in
                backend)  echo "    [dry-run] rsync pos_backend/app + alembic → $pre/backend/" ;;
                frontend) echo "    [dry-run] rsync pos/src → $pre/frontend/ (compila el servidor)" ;;
                admin)    echo "    [dry-run] rsync admin/src + configs → $pre/admin/" ;;
                fusion)   echo "    [dry-run] ./mvnw package → scp quarkus-app → $pre/fusion/" ;;
                *) die "componente desconocido: $t (backend|frontend|admin|fusion)" ;;
            esac
        done
        warn "[dry-run] no se sube ni se aplica nada"
        return 0
    fi

    ssh "$SSH_TARGET" "mkdir -p $pre/frontend $pre/admin $pre/backend $pre/fusion"

    for t in $targets; do
        case "$t" in
            backend)
                info "backend → app/ + alembic/"
                rsync -a --delete --exclude='__pycache__/' --exclude='*.pyc' --exclude='.pytest_cache/' \
                    --exclude='venv/' --exclude='.env' --exclude='*.log' \
                    "$REPO_ROOT/pos_backend/app/" "$SSH_TARGET:$pre/backend/"
                rsync -a --exclude='__pycache__/' --exclude='*.pyc' \
                    "$REPO_ROOT/pos_backend/alembic/" "$SSH_TARGET:$pre/backend/alembic/"
                rsync -a "$REPO_ROOT/pos_backend/alembic.ini" "$REPO_ROOT/pos_backend/requirements.txt" \
                    "$SSH_TARGET:$pre/backend/"
                ;;
            frontend)
                info "frontend → pos/src/ (compila el servidor)"
                rsync -a --delete --exclude='node_modules/' --exclude='.svelte-kit/' --exclude='build/' \
                    --exclude='.env' "$REPO_ROOT/pos/src/" "$SSH_TARGET:$pre/frontend/"
                # Config del dev server (allowedHosts por estación). No se copia
                # package.json: instalar dependencias es un paso manual.
                rsync -a "$REPO_ROOT/pos/vite.config.ts" "$REPO_ROOT/pos/svelte.config.js" \
                    "$SSH_TARGET:$pre/frontend/" 2>/dev/null || true
                ;;
            admin)
                info "admin → admin/src/ + configs (compila el servidor)"
                rsync -a --delete --exclude='node_modules/' --exclude='.svelte-kit/' --exclude='build/' \
                    --exclude='.env' "$REPO_ROOT/admin/src" "$SSH_TARGET:$pre/admin/"
                rsync -a "$REPO_ROOT/admin/package.json" "$REPO_ROOT/admin/package-lock.json" \
                    "$REPO_ROOT/admin/svelte.config.js" "$REPO_ROOT/admin/vite.config.ts" \
                    "$REPO_ROOT/admin/tsconfig.json" "$REPO_ROOT/admin/postcss.config.js" \
                    "$REPO_ROOT/admin/tailwind.config.js" "$SSH_TARGET:$pre/admin/" 2>/dev/null || true
                ;;
            fusion)
                info "fusion → compilando JAR (JDK 21)"
                local java_home="${JAVA_HOME:-}"
                [[ -z "$java_home" && -d /usr/lib/jvm/java-21-openjdk-amd64 ]] && java_home=/usr/lib/jvm/java-21-openjdk-amd64
                ( cd "$REPO_ROOT/fusion-bridge" && JAVA_HOME="$java_home" ./mvnw package -DskipTests -q ) \
                    || die "falló la compilación del FusionBridge"
                scp -q -r "$REPO_ROOT/fusion-bridge/target/quarkus-app/"* "$SSH_TARGET:$pre/fusion/"
                ;;
            *) die "componente desconocido: $t (backend|frontend|admin|fusion)" ;;
        esac
    done
    ok "subido al pre-deploy"

    for t in $targets; do
        info "aplicando $t en el servidor"
        ssh "$SSH_TARGET" "sudo powerfin-gas deploy-$t" >/dev/null || die "falló deploy-$t"
        ok "$t desplegado"
    done
    ssh "$SSH_TARGET" 'powerfin-gas status' 2>/dev/null | tail -12 || true
}

# ── Main ───────────────────────────────────────────────────────────────
case "$ACTION" in
    check)    action_check ;;
    firewall) action_firewall ;;
    bridge)   action_bridge ;;
    nginx)    action_nginx ;;
    hosts)    action_hosts ;;
    db)       action_db ;;
    deploy)   action_deploy ;;
    all)
        action_check
        echo
        action_firewall
        echo
        action_bridge
        echo
        action_nginx
        echo
        action_hosts
        echo
        action_db
        echo
        action_deploy
        ;;
esac

echo
ok "$STATION_NAME — $ACTION terminado$( [[ $DRY_RUN -eq 1 ]] && echo ' (dry-run)')"
