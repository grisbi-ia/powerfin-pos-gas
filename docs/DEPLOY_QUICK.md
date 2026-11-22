# Deploy rápido — Subir cambios a producción

> Servidor: **Debian 13** · Usuario: **`app`**
>
> **2 rutas de acceso al servidor:**
>
> | Ruta | IP | Cuándo usarla |
> |---|---|---|
> | **REMOTE** (Tailscale) | `100.97.47.123` | Desde cualquier lugar (por defecto) |
> | **LOCAL** (LAN oficina) | `192.168.1.25` | En la oficina y Tailscale está caído |

## ⚠️ Regla de oro

**Toda compilación se hace en desarrollo.** Producción solo recibe archivos y los ejecuta.

Nunca subas:
- `__pycache__/`, `*.pyc`, `.pytest_cache/` — caché Python
- `node_modules/`, `.svelte-kit/`, `build/` — dependencias y build de Node
- `.env`, `.git/` — configuración y repositorio
- `venv/`, `target/` (fuente) — entornos virtuales y compilación Java

---

## Flujo de deploy (2 etapas)

```
┌─────────────────────┐       ┌──────────────────────────────┐
│  Máquina desarrollo  │  rsync │  Servidor producción          │
│                       │ ─────→ │  /home/app/powerfin-deploy/   │  ← pre-deploy
│  deploy-to-server.sh │       │                              │
└─────────────────────┘       │  powerfin-gas deploy-all     │
                               │  (copia a /opt/powerfin/pos/) │
                               └──────────────────────────────┘
```

### Etapa 1 — Desde desarrollo (subir al pre-deploy)

> El script usa **Tailscale (`100.97.47.123`) por defecto**. Si estás en la
> oficina y Tailscale está caído, agrega `local` al final para usar la IP de
> la LAN (`192.168.1.25`). El script verifica la conexión antes de subir y te
> avisa si falla.

```bash
# Subir solo lo que cambió (por Tailscale)
./scripts/deploy-to-server.sh frontend
./scripts/deploy-to-server.sh admin
./scripts/deploy-to-server.sh backend
./scripts/deploy-to-server.sh fusion      # compila + sube JAR

# O todo junto
./scripts/deploy-to-server.sh all

# ── Tailscale caído: misma salida por IP local de la oficina ──
./scripts/deploy-to-server.sh frontend local
./scripts/deploy-to-server.sh all local
# (o con variable de entorno: DEPLOY_HOST=local ./scripts/deploy-to-server.sh frontend)
```

### Etapa 2 — Desde el servidor (aplicar cambios)

```bash
# Desde fuera de la oficina (Tailscale)
ssh app@100.97.47.123

# En la oficina, si Tailscale está caído (LAN directa)
ssh app@192.168.1.25

powerfin-gas pending       # ver qué archivos llegaron
powerfin-gas deploy-all    # copiar a /opt/powerfin/pos/ y reiniciar
powerfin-gas status        # verificar health checks
```

---

## Comandos disponibles en el servidor

```bash
# Deploy
powerfin-gas deploy-frontend    powerfin-gas deploy-admin
powerfin-gas deploy-backend     powerfin-gas deploy-fusion
powerfin-gas deploy-all

# Control de servicios
powerfin-gas start-frontend     powerfin-gas stop-frontend      powerfin-gas restart-frontend
powerfin-gas start-admin        powerfin-gas stop-admin         powerfin-gas restart-admin
powerfin-gas start-backend      powerfin-gas stop-backend       powerfin-gas restart-backend
powerfin-gas start-fusion       powerfin-gas stop-fusion         powerfin-gas restart-fusion
powerfin-gas start-all          powerfin-gas stop-all            powerfin-gas restart-all

# Monitoreo
powerfin-gas status             powerfin-gas logs
powerfin-gas logs-tail 100      powerfin-gas pending
powerfin-gas clean all          powerfin-gas help
```

---

## Instalación inicial (primera vez en el servidor)

```bash
# Copiar el binario al servidor (LAN oficina o Tailscale, lo que esté disponible)
scp scripts/powerfin-gas app@192.168.1.25:/tmp/       # en la oficina
scp scripts/powerfin-gas app@100.97.47.123:/tmp/      # por Tailscale
ssh app@192.168.1.25  # o app@100.97.47.123
sudo mv /tmp/powerfin-gas /usr/local/bin/powerfin-gas
sudo chmod +x /usr/local/bin/powerfin-gas

# Crear carpeta de pre-deploy
mkdir -p /home/app/powerfin-deploy/{frontend,admin,backend,fusion}
```

---

## Watchdog del FusionBridge (solo la primera vez en un servidor)

`Restart=always` no reinicia un JVM colgado (el proceso no muere). El servidor de producción
ya tiene instalado el watchdog de salud; si se reinstala el servidor o se agrega otro:

```bash
# desde el repo, en el servidor
sudo install -m 755 scripts/fusion-bridge-watchdog.sh /opt/powerfin/bin/
sudo cp scripts/systemd/fusion-bridge-watchdog.* /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now fusion-bridge-watchdog.timer

# y en /etc/systemd/system/fusion-bridge.service:
#   [Unit]    StartLimitIntervalSec=0
#   [Service] MemoryMax=1200M
sudo systemctl daemon-reload
```

Referencia: `docs/FUSION_BRIDGE.md` → *«Operación: watchdog y techo de memoria»*.

---

## Rollback rápido

Si algo sale mal y necesitás revertir:

```bash
# Restaurar código desde git
cd /opt/powerfin/pos && git checkout <tag-anterior>
# ... repetir rsync de cada componente
```

---

## Estructura en producción

```
/home/app/powerfin-deploy/    ← pre-deploy (buffer antes de aplicar)
├── frontend/
├── admin/
├── backend/
└── fusion/

/opt/powerfin/pos/             ← aplicación en ejecución
├── backend/
│   ├── venv/                  ← NO TOCAR
│   ├── .env                   ← NO TOCAR
│   └── app/                   ← código Python
├── fusion-bridge/
│   └── quarkus-app/           ← JAR compilado
├── pos/
│   ├── node_modules/          ← NO TOCAR
│   ├── .env                   ← NO TOCAR
│   └── src/                   ← código SvelteKit (POS)
└── admin/
    ├── node_modules/          ← NO TOCAR
    ├── .env                   ← NO TOCAR
    └── src/                   ← código SvelteKit (Admin)
```
