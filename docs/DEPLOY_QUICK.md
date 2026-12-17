# Deploy rápido — Subir cambios a producción

> Servidor: **Debian 13** · Usuario: **`app`**
>
> **2 servidores (una estación cada uno). No se mezclan.**
>
> | Estación | REMOTE (Tailscale) | LOCAL (LAN de la estación) | Vía vigente |
> |---|---|---|---|
> | **NEOGUAYAS PAUTE** | `100.97.47.123` | `192.168.1.25` | **`./scripts/estacion.sh paute`** (desde 2026-12-15) |
> | **NEOGUAYAS NARANJAL** | `100.100.51.22` | `192.168.0.25` | **`./scripts/estacion.sh naranjal`** |
>
> **2026-12-15**: ambas estaciones tienen `app` con `sudo` sin contraseña y el mismo `powerfin-gas`,
> así que **`estacion.sh` sirve igual en las dos**; `deploy-to-server.sh` queda como legado (los
> ejemplos de abajo que lo usan siguen funcionando).
>
> El resto de este documento usa las IPs de PAUTE. Para Naranjal cambian **solo el script y la
> IP**; el flujo de 2 etapas y los targets son idénticos:
>
> ```bash
> ./scripts/estacion.sh naranjal deploy           # los 4 componentes
> ./scripts/estacion.sh naranjal deploy backend   # solo uno
> ./scripts/estacion.sh naranjal all              # config del servidor + deploy
> ```
>
> 📘 **Antes de subir una versión a una estación en producción**: `docs/ACTUALIZACION.md`
> (checklist genérico + los pendientes concretos de cada estación).
>
> **`scripts/estacion.sh` es la vía vigente** (ver «Configurar una estación» en
> `docs/estaciones/README.md`): la configuración sale de
> `docs/estaciones/<estacion>/ESTACION.env`, no de editar el servidor ni de clonar scripts.
> `deploy-to-naranjal.sh` quedó como envoltorio deprecado.
>
> **SSH (desde 2026-12-16)** — cada estación tiene su propia llave con nombre descriptivo en la
> máquina de desarrollo (ya configurada en `~/.ssh/config`):
>
> | Estación | Alias SSH | Llave privada | Host Tailscale |
> |---|---|---|---|
> | PAUTE | `ssh neoguayas-paute` | `~/.ssh/NEOGUAYAS_PAUTE` | `100.97.47.123` |
> | NARANJAL | `ssh neoguayas-naranjal` | `~/.ssh/NEOGUAYAS_NARANJAL` | `100.100.51.22` |
>
> `ssh app@<IP>` sigue funcionando (el `Host <IP>` de `~/.ssh/config` aplica la llave). Si el
> servidor rechaza la llave (`Permission denied (publickey,password)`), reinstalar la pública con
> `ssh-copy-id -i ~/.ssh/<LLAVE>.pub app@<IP>` y verificar con `BatchMode=yes`. No usar
> `~/.ssh/id_rsa` (está corrupto).

## ¿Qué componentes se suben y quién compila?

| Componente | Qué se sube | ¿Compilar en desarrollo? | Dónde se compila |
|---|---|---|---|
| **POS Backend** (Python) | `pos_backend/app/` + `alembic/` + `alembic.ini` + `requirements.txt` | **No** | nada que compilar: Python se ejecuta tal cual |
| **POS Frontend** (SvelteKit) | `pos/src/` | **No** | **en el servidor**: `deploy-frontend` corre `npm run build` |
| **Admin** (SvelteKit) | `admin/src/` + `package.json` y configs | **No** | **en el servidor**: `deploy-admin` corre `npm run build` |
| **FusionBridge** (Java) | `fusion-bridge/target/quarkus-app/` | **SÍ** (lo hace el script) | `deploy-fusion` corre `./mvnw package -DskipTests` **en tu máquina** y sube el JAR |

→ **Lo único que se compila en desarrollo es el FusionBridge** (necesita Java 21 + Maven). Si no
cambió nada de Java, no lo subes: `deploy-all` lo salta cuando el pre-deploy de `fusion/` está vacío.

⚠️ **El deploy NO instala dependencias.** Si cambiaste `package.json` (frontend/Admin) o
`requirements.txt` (backend), después de desplegar hay que instalarlas a mano en el servidor:

```bash
sudo -u app bash -lc 'cd /opt/powerfin/pos/pos && npm install'
sudo -u app bash -lc 'cd /opt/powerfin/pos/admin && npm install'
sudo -u app bash -lc 'cd /opt/powerfin/pos/backend && source venv/bin/activate && pip install -r requirements.txt'
```

## ⚠️ Regla de oro

**Producción solo recibe archivos y los ejecuta.** La única compilación que ocurre en desarrollo es
la del **FusionBridge** (el servidor no tiene JDK ni Maven). Los frontends se compilan **en el
servidor** (`npm run build`) porque ahí viven los `node_modules`. El backend es Python: no se compila.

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
# Desde fuera de la oficina (Tailscale; el alias ya trae User + llave)
ssh neoguayas-paute            # PAUTE
ssh neoguayas-naranjal         # NARANJAL

# En la estación, si Tailscale está caído (LAN directa)
ssh app@192.168.1.25           # PAUTE
ssh app@192.168.0.25           # NARANJAL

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

⚠️ **`/opt/powerfin/pos` NO es un repositorio git**: el deploy copia archivos, no clona. El
`git checkout` que figuraba acá antes no funcionaba. El rollback real es **volver a desplegar el tag
anterior desde la máquina de desarrollo**:

```bash
# 1. (opcional) respaldo de la BD si el cambio tocó datos o migraciones
ssh app@<IP> 'sudo powerfin-gas backup-db'

# 2. En desarrollo: pararse en el tag bueno y volver a desplegar el componente
cd ~/grisbiapps/powerfin_pos_gas
git checkout v0.46.6                      # el último tag que funcionaba
./scripts/estacion.sh naranjal deploy backend frontend --host remote --yes
# PAUTE: ./scripts/estacion.sh paute deploy backend frontend --host remote --yes

# 3. Volver a main
git checkout main
```

Como el backend es Python puro (sin compilar) y el deploy solo copia archivos, volver atrás cuesta
lo mismo que desplegar: segundos. El pre-deploy (`/home/app/powerfin-deploy/`) siempre tiene la
última versión subida, así que si algo falló **después** de aplicar, hay que re-subir el tag viejo.

---

## Tiempos reales medidos (Naranjal, 2026-12-08)

| Paso | Tiempo |
|---|---|
| `rsync` de `pos_backend/app/` (1,4 MB) por Tailscale | < 1 s (solo diferencias) |
| Copia en el servidor + `alembic upgrade head` (sin migraciones) | ~1 s |
| **Corte del servicio** (`systemctl restart pos-backend`) | **~1 s** (shutdown 09:31:56 → startup 09:31:57) |
| **Deploy completo de backend** | **~5 s** |

El tiempo “de ventana” no lo pone el deploy sino la **verificación**: mirar las siguientes ventas.

---

## Trampas conocidas (leer antes de desplegar)

| Trapa | Síntoma | Qué hacer |
|---|---|---|
| **`alembic` como root deja `__pycache__` de root** | El servicio **no arranca**: `ExecStartPre=... status=1/FAILURE` y `rm: cannot remove ... Permission denied`. La BD queda migrada pero la app caída (nos pasó en PAUTE el 2026-12-08). | Desde **v0.46.8** el script hace `chown -R app:app` + limpia `__pycache__` después de migrar. Reparación manual: `sudo chown -R app:app /opt/powerfin/pos/backend && sudo find /opt/powerfin/pos/backend -name '__pycache__' -type d -prune -exec rm -rf {} + && sudo systemctl restart pos-backend` |
| **`npm run build` como root** | El dev server falla con `EACCES` al siguiente arranque. | Desde **v0.46.8** el script hace `chown` de `.svelte-kit`, `build` y `node_modules/.vite` **después** del build. |
| **`Permission denied (publickey,password)` / `id_rsa: error in libcrypto`** | El SSH intenta la llave corrupta o falta la pública en el servidor. | Cada estación tiene su llave: `~/.ssh/NEOGUAYAS_PAUTE` y `~/.ssh/NEOGUAYAS_NARANJAL` (alias `neoguayas-paute` / `neoguayas-naranjal`). Reinstalar la pública: `ssh-copy-id -i ~/.ssh/NEOGUAYAS_PAUTE.pub app@100.97.47.123` (o `..._NARANJAL.pub app@100.100.51.22`). Verificar con `ssh -o BatchMode=yes <alias> true`. |
| **`sudo` pide contraseña** | `sudo powerfin-gas …` no corre en un SSH no interactivo. | Desde **2026-12-15** ambas estaciones tienen `app ALL=(ALL:ALL) NOPASSWD: ALL` (`/etc/sudoers.d/powerfin`, 0440) y `app` fuera del grupo `sudo`. Si vuelve a pedirla: crear el drop-in, validar con `sudo visudo -c` y verificar con `ssh app@<IP> 'sudo -n true'`. |
| **CLI desactualizado en el servidor** | `deploy-*` no conoce los fixes nuevos. | `scp scripts/powerfin-gas app@<IP>:/usr/local/bin/` (Naranjal: el binario es symlink a `/home/app/bin/powerfin-gas`). |
| **El POS corre `npm run dev`** (ambas estaciones) | — | El `npm run build` del deploy es inocuo y el restart es de segundos. |
Con el fix de logging (v0.46.7) los loops de fondo escriben en el journal, así que se verifica en
segundos en lugar de esperar ventas.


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
