# Guía de Instalación — Powerfin POS-GAS

> **Debian 13 (Trixie) · instalación directa · sin Docker**
> Servidor administrado como **`root`**; los servicios corren como **`app`**, y `app` tiene
> permiso `sudo` **acotado** para gestionar sus propias unidades (ver §2).
>
> Última revisión: **2026-11-30** · orden verificable de punta a punta.
> Estado por estación: `docs/estaciones/<estacion>/PUESTA_EN_MARCHA.md`.

---

## Cómo usar esta guía

1. **Se recorre de arriba hacia abajo, sin saltos.** Cada paso asume el anterior hecho.
2. Cada componente sigue **siempre el mismo orden**:
   `qué subir → dependencias → configuración → servicio → arrancar → verificar`.
   La configuración **nunca** queda después de arrancar el servicio.
3. Cada sección indica su usuario con `> **Usuario:**`.
4. Los valores entre `<...>` salen de la §0.1. No se copian de otra sucursal.

---

## 0. Antes de empezar

### 0.1 Parámetros de esta instalación

Completar una vez y usar en **todos** los comandos de esta guía:

| Parámetro | Valor de ejemplo | Tu valor |
|---|---|---|
| `<IP-DEL-SERVIDOR>` | `192.168.0.25` | |
| `<IP-DEL-SYNERGY>` | `192.168.0.20` | |
| `<RED-LAN>` | `192.168.0.0/24` | |
| `<DOMINIO>` | `gasolinera.apx5.com` | |
| `<CLAVE-POSTGRES>` | — | |
| `<JWT_SECRET>` | `openssl rand -hex 32` | |

> ⚠️ **Los datos no se copian entre sucursales.** IPs, precios, surtidores, pistolas y grados son
> distintos en cada estación: ver `docs/estaciones/<estacion>/`.

### 0.2 Usuarios

| Usuario | Para qué | Nunca |
|---|---|---|
| **`root`** | paquetes, `systemd`, `nginx`, `ufw`, crear carpetas y `chown`, `su - postgres` | no ejecuta procesos de la aplicación |
| **`app`** | dueño de `/opt/powerfin/pos` y `/var/lib/powerfin/pos`: `venv`, `pip`, `npm`, `.env`, código, `alembic`, seeds | no instala paquetes ni escribe en `/etc` |
| **`postgres`** / **`www-data`** | los impone PostgreSQL y Nginx | no se cambian |

**Cómo se ejecuta cada cosa:**

| Quién | Cuándo |
|---|---|
| `root` | instalación, paquetes, `/etc/systemd`, `nginx`, `ufw`, PostgreSQL |
| `app` | `venv`, `pip`, `npm`, código, `.env`, `alembic`, seeds, y **`powerfin-gas`** |
| `app` vía `sudo` | cualquier comando, sin contraseña (`NOPASSWD: ALL`, regla en §2) |

Para ejecutar como `app` sin cambiar de sesión:

```bash
sudo -u app bash -lc 'cd /opt/powerfin/pos/backend && source venv/bin/activate && <comando>'
```

**Regla de propiedad.** Todo lo que hay dentro de `/opt/powerfin/pos` y `/var/lib/powerfin/pos`
debe pertenecer a `app:app`. Ojo: `sed -i` **reemplaza** el archivo, así que si editás como `root`
un archivo de la app, **cambia de dueño**. Usá `sudo -u app sed -i ...` o corregí después:

```bash
chown -R app:app /opt/powerfin/pos /var/lib/powerfin/pos
```

### 0.3 Orden de instalación

```
1 Servidor base ──► 2 Usuario app + carpetas ──► 3 PostgreSQL ──► 4 Java 21 + Node 22
   │
   ├─► 5 POS Backend (subir → deps → .env → unit → arrancar)
   ├─► 6 Migraciones Alembic + seed
   ├─► 7 FusionBridge (compilar en dev → subir → env → unit → arrancar)
   ├─► 8 POS Frontend (subir → deps → .env → unit → arrancar)
   ├─► 9 Admin Frontend (subir → deps → allowedHosts → unit → arrancar)
   └─► 10 Nginx ─► 11 Firewall ─► 12 Verificación integral
```

### 0.4 Qué se sube y qué NO (regla general)

| Componente | Se sube | NO se sube |
|---|---|---|
| POS Backend | `pos_backend/` completo (código, `alembic/`, `requirements.txt`, seeds, `scripts/`) | `venv/`, `__pycache__/`, `.pytest_cache/`, `.env` |
| FusionBridge | **solo** `target/quarkus-app/` (JAR compilado) | código fuente, `pom.xml`, `mvnw` |
| POS Frontend | `src/`, `static/`, `package.json`, `package-lock.json`, 5 configs | `node_modules/`, `.svelte-kit/`, `build/`, `.env` |
| Admin Frontend | `src/`, `package.json`, `package-lock.json`, 5 configs | `node_modules/`, `.svelte-kit/`, `build/`, `.env` |

**Toda compilación se hace en la máquina de desarrollo.** El servidor no tiene Maven; Node solo
se usa para `npm install` y `vite dev`.

---

## 1. Servidor base

> **Usuario:** `root`

```bash
apt update && apt upgrade -y

timedatectl set-timezone America/Guayaquil

apt install -y curl wget git ufw rsync netcat-openbsd htop ca-certificates
```

Verificar:

```bash
date                       # hora de Ecuador
timedatectl | grep "Time zone"
```

---

## 2. Usuario `app`, carpetas y `sudo`

> **Usuario:** `root`

```bash
id app 2>/dev/null || useradd -r -m -s /bin/bash app

mkdir -p /opt/powerfin/pos/backend \
         /opt/powerfin/pos/fusion-bridge \
         /opt/powerfin/pos/pos \
         /opt/powerfin/pos/admin \
         /var/lib/powerfin/pos

chown -R app:app /opt/powerfin/pos /var/lib/powerfin/pos
```

| Ruta | Para qué |
|---|---|
| `/opt/powerfin/pos/backend` | código + `venv/` + `.env` del backend |
| `/opt/powerfin/pos/fusion-bridge` | JAR (`quarkus-run.jar`, `app/`, `lib/`, `quarkus/`) |
| `/opt/powerfin/pos/pos` | POS en modo dev (`vite dev`) |
| `/opt/powerfin/pos/admin` | Admin en modo dev (`vite dev`) |
| `/var/lib/powerfin/pos` | **datos del bridge**: `pending_sales.json`, `receipt-template.txt` |

> `/var/lib/powerfin/pos` no lo crea ningún paquete: si falta, el bridge falla al imprimir y al
> guardar ventas pendientes.

### 2.1 Instalar `sudo` y dar acceso total a `app`

`powerfin-gas` se ejecuta **como `app`** y necesita gestionar sus 4 unidades. Sin `sudo` falla con
`sudo: command not found`. Aquí `app` recibe **acceso total sin contraseña** (decisión operativa:
es el mismo criterio con el que se opera Paute).

```bash
apt install -y sudo
```

```bash
cat > /etc/sudoers.d/powerfin << 'EOF'
# Powerfin POS — `app` con acceso total sin contraseña.
# Decisión operativa: el usuario de servicio es también el usuario de administración.
# Implicación: cualquier proceso que corra como `app` puede escalar a root sin clave.
app ALL=(ALL:ALL) NOPASSWD: ALL
EOF

chmod 440 /etc/sudoers.d/powerfin
visudo -c -f /etc/sudoers.d/powerfin      # debe decir: parsed OK
```

Verificar:

```bash
su - app -c 'sudo -n whoami'                          # root
su - app -c 'sudo -n systemctl restart pos-backend'   # gestiona servicios
su - app -c 'sudo -n apt list --installed | head -3'  # también paquetes
```

| Comando | `app` puede |
|---|---|
| `systemctl` (cualquier unidad), `journalctl`, `apt`, `chown`, `psql` | ✅ |
| Cualquier cosa que root pueda hacer | ✅ |

> ⚠️ **Postura de seguridad asumida y consciente.** Con `NOPASSWD: ALL`, los procesos de servicio
> (incluidos `vite dev` de los frontends y el backend, que corren como `app`) quedan a un solo paso
> de root. Si en el futuro se quiere reducir: reemplazar esta regla por la versión acotada a
> `systemctl`/`journalctl` de las 4 unidades y correr `powerfin-gas` como `root`.
>
> Complementos que siguen siendo obligatorios, porque `sudo` no los cubre: `ufw` activo, backend
> escuchando solo en `127.0.0.1`, y `:8080`/`:8090` nunca expuestos a internet.

---

## 3. PostgreSQL

> **Usuario:** `root` (los comandos SQL vía `su - postgres`)
>
> Debian 13 instala **PostgreSQL 17**; Debian 12 instalaba 16. Los comandos son idénticos: no se
> fija la versión en el `apt install`, se usa la del repositorio de la distro.

```bash
apt install -y postgresql postgresql-client
psql --version          # Debian 13 → PostgreSQL 17.x

su - postgres -c "psql -c \"ALTER USER postgres PASSWORD '<CLAVE-POSTGRES>';\""

su - postgres -c "createdb powerfin_gas"
su - postgres -c "createdb powerfin_gas_test"

# pgcrypto: lo necesitan los scripts SQL de alta de usuarios del ERP
# (`crypt('pin', gen_salt('bf'))`). Sin esto, crear un usuario falla con
# "function crypt(text, text) does not exist". Se instala en cada base.
for db in powerfin_gas powerfin_gas_test; do
  su - postgres -c "psql -d $db -c 'CREATE EXTENSION IF NOT EXISTS pgcrypto;'"
done

su - postgres -c "psql -c \"ALTER SYSTEM SET timezone = 'America/Guayaquil';\""
systemctl restart postgresql
```

Verificar:

```bash
psql -h localhost -U postgres -d powerfin_gas -c "SHOW timezone;"   # America/Guayaquil
psql -h localhost -U postgres -d powerfin_gas -c \
  "SELECT extname, extversion FROM pg_extension ORDER BY 1;"        # pgcrypto + plpgsql
psql -h localhost -U postgres -d powerfin_gas -c \
  "SELECT crypt('1234', gen_salt('bf'));"                           # debe devolver $2a$06$...
```

> ⚠️ **La extensión NO la crea Alembic** (las migraciones corren con el usuario de la app, que no
es superusuario). Es un paso de instalación, por eso va acá.

> Cada estación tiene **su propia** base. El backend es single-station: no existe tabla `station`.

---

## 4. Runtimes

> **Usuario:** `root`

```bash
# Java 21 — lo exige FusionBridge
apt install -y openjdk-21-jdk-headless
java -version                       # openjdk 21.x

# Python — POS Backend
apt install -y python3 python3-pip python3-venv python3-dev build-essential libpq-dev

# Node 22 — frontends (NodeSource)
curl -fsSL https://deb.nodesource.com/setup_22.x | bash -
apt install -y nodejs
node -v                             # v22.x
```

---

## 5. POS Backend (`:8080`)

### 5.1 Qué subir — desde la máquina de desarrollo

```bash
cd ~/grisbiapps/powerfin_pos_gas

rsync -av \
  --exclude='venv/' \
  --exclude='__pycache__/' \
  --exclude='*.pyc' \
  --exclude='.pytest_cache/' \
  --exclude='.env' \
  --exclude='.env.bak-*' \
  pos_backend/ app@<IP-DEL-SERVIDOR>:/opt/powerfin/pos/backend/
```

Debe quedar en el servidor: `app/`, `alembic/`, `alembic.ini`, `requirements.txt`, `seed_data.py`,
`seed_<estacion>.py`, `scripts/`, `tests/`, `pyproject.toml`.

```bash
# root, para normalizar propiedad
chown -R app:app /opt/powerfin/pos/backend
```

### 5.2 Dependencias

> **Usuario:** `app`

```bash
sudo -u app bash -lc 'cd /opt/powerfin/pos/backend \
  && python3 -m venv venv \
  && source venv/bin/activate \
  && pip install --upgrade pip \
  && pip install -r requirements.txt'
```

`requirements.txt` incluye `psycopg2-binary`, que Alembic necesita (usa el driver sync).

### 5.3 Configuración — `.env` (**antes** del servicio)

> **Usuario:** `root` para crear · dueño final `app`

```bash
cat > /opt/powerfin/pos/backend/.env << 'EOF'
DATABASE_HOST=localhost
DATABASE_PORT=5432
DATABASE_NAME=powerfin_gas
DATABASE_USER=postgres
DATABASE_PASSWORD=<CLAVE-POSTGRES>
JWT_SECRET=<JWT_SECRET>
JWT_EXPIRE_MINUTES=480
DEBUG=false
CORS_ORIGINS=https://<DOMINIO>
EOF

chown app:app /opt/powerfin/pos/backend/.env
chmod 640 /opt/powerfin/pos/backend/.env
```

> El backend lee el `.env` **relativo al directorio de trabajo**, así que siempre se ejecuta desde
> `/opt/powerfin/pos/backend`. Nunca copies el `.env` de desarrollo (apunta a `localhost:5433`).

### 5.4 Servicio

> **Usuario:** `root` · el proceso corre como `app`

```bash
cat > /etc/systemd/system/pos-backend.service << 'EOF'
[Unit]
Description=Powerfin POS Backend — FastAPI
After=network.target postgresql.service
Wants=postgresql.service

[Service]
Type=simple
User=app
WorkingDirectory=/opt/powerfin/pos/backend
ExecStart=/opt/powerfin/pos/backend/venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8080
Restart=always
RestartSec=5

StandardOutput=journal
StandardError=journal
SyslogIdentifier=pos-backend

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now pos-backend
```

> `--host 127.0.0.1`: el backend **nunca** escucha en la red; el acceso pasa por Vite o Nginx.

### 5.5 Verificar

```bash
systemctl show pos-backend -p User                 # User=app
ps -o user,cmd -p $(pgrep -f 'uvicorn app.main:app')
curl -s http://127.0.0.1:8080/health
journalctl -u pos-backend -n 30 --no-pager
```

---

## 6. Base de datos: migraciones y seed

> **Usuario:** `app`

### 6.1 Migraciones (crea las tablas)

```bash
sudo -u app bash -lc 'cd /opt/powerfin/pos/backend && source venv/bin/activate \
  && alembic upgrade head'

# verificar: el head del repo y el de la base deben coincidir
psql -h localhost -U postgres -d powerfin_gas -tAc "select version_num from alembic_version;"
psql -h localhost -U postgres -d powerfin_gas -tAc \
  "select count(*) from information_schema.tables where table_schema='public';"
```

> El número de tablas **no se fija en el doc**: cambia con cada migración (hoy son 30). Lo que importa
> es que `alembic_version` coincida con el head del repo.

### 6.2 Datos de la estación

```bash
sudo -u app bash -lc 'cd /opt/powerfin/pos/backend && source venv/bin/activate \
  && python seed_<estacion>.py'
```

| Situación | Script |
|---|---|
| La estación tiene su seed propio (topología levantada en campo) | `seed_<estacion>.py` ← **usar este** |
| No existe seed propio | `seed_data.py` (genérico, datos de la primera estación) |

> ⚠️ **Nunca los dos.** Los seeds abortan si `company_info` ya tiene filas, para no duplicar.
> Si te equivocaste de seed:

```bash
su - postgres -c "dropdb powerfin_gas && createdb powerfin_gas"
# volver a 6.1 y 6.2
```

### 6.3 Costos de compra (KPI de utilidad)

El dashboard calcula utilidad con el costo **neto sin IVA** de cada producto, con vigencia por
fecha. Sin estos datos, el KPI sale en 0 o "utilidad parcial". Hay tres caminos, en orden:

```bash
# 1) Datos de EJEMPLO (source='EXAMPLE'; nunca pisan filas MANUAL/ERP)
sudo -u app bash -lc 'cd /opt/powerfin/pos/backend && source venv/bin/activate && python scripts/seed_product_costs.py'
sudo -u app bash -lc 'cd /opt/powerfin/pos/backend && source venv/bin/activate && python scripts/seed_product_costs.py --apply'

# 2) Datos REALES desde el CSV del ERP (dry-run por defecto: revisar la salida antes de --apply)
sudo -u app bash -lc 'cd /opt/powerfin/pos/backend && source venv/bin/activate && python scripts/import_product_costs.py --file costos.csv'
sudo -u app bash -lc 'cd /opt/powerfin/pos/backend && source venv/bin/activate && python scripts/import_product_costs.py --file costos.csv --apply --on-duplicate average'

# 3) Congelar el costo en los despachos ya existentes
sudo -u app bash -lc 'cd /opt/powerfin/pos/backend && source venv/bin/activate && python scripts/backfill_dispatch_costs.py'
```

El CSV espera `product_code, valid_from, cost_price, notes` (acepta alias en español:
`codigo_producto`, `fecha_desde`, `costo`, `notas`). `product_code` puede ser también el
`product_id` numérico.

```bash
# verificar
psql -h localhost -U postgres -d powerfin_gas -c "select count(*), min(valid_from), max(valid_from) from product_cost_history;"
```

> Los costos **cambian todos los meses**: se cargan mes a mes, no se asume el valor anterior.

### 6.4 Alta de usuarios (script SQL del ERP)

Si el alta de usuarios se hace desde el ERP con SQL plano, el hash del PIN se calcula con
**`pgcrypto`** (requiere el paso de §3 — si falta, falla con
`function crypt(text, text) does not exist`):

```sql
-- UNA sola sentencia: el PIN nunca queda en claro en la columna, ni por un instante.
INSERT INTO users (username, pin_hash, name, role_id, is_active)
VALUES (
  '&username&',
  crypt('&pin&', gen_salt('bf')),
  '&nombre_empleado&',
  (SELECT role_id FROM roles WHERE code = 'DISPATCHER'),
  true
);
```

> ⚠️ **No lo partas en `INSERT` + `UPDATE`.** Si el `UPDATE` no llega a correr, el usuario queda
> creado con el PIN **en texto plano** en `pin_hash` y el login falla de forma silenciosa. En
> PAUTE quedaron así `fcalle` y `aaraujo` (valores `jgasjgd…`, `hadkjas…`, ambas inactivas).

- `gen_salt('bf')` produce `$2a$06$…` (bcrypt, coste 6). El backend (passlib/bcrypt) lo verifica
  sin problemas, aunque los usuarios creados por el seed usen `$2b$12$`. Ambos conviven: el coste
  va dentro del hash.
- El rol se resuelve por `code` (`ADMIN` · `SUPERVISOR` · `DISPATCHER`), nunca por `role_id` fijo.
- Verificar el alta:

```bash
psql -h localhost -U postgres -d powerfin_gas -c \
  "SELECT user_id, username, left(pin_hash,7) AS prefijo, length(pin_hash) FROM users ORDER BY 1;"
# prefijo esperado: $2a$06$ (pgcrypto) o $2b$12$ (seed de Python); length = 60
```

### 6.5 Verificar

```bash
psql -h localhost -U postgres -d powerfin_gas -c "\dt" | head -5
psql -h localhost -U postgres -d powerfin_gas -c "SELECT code, base_price FROM products ORDER BY product_id;"
psql -h localhost -U postgres -d powerfin_gas -c "SELECT COUNT(*) FROM hoses;"
```

Los precios se cargan con el valor **vigente a la fecha de la carga**, leído de la consola de
**esa** estación.

---

## 7. FusionBridge (`:8090`)

### 7.1 Compilar — en la máquina de desarrollo

```bash
cd ~/grisbiapps/powerfin_pos_gas/fusion-bridge
JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64 ./mvnw package -DskipTests
```

> Compilar con JDK 21. Si el `java` por defecto de tu máquina es otro, `JAVA_HOME` lo resuelve.

### 7.2 Qué subir

```bash
cd ~/grisbiapps/powerfin_pos_gas

rsync -av fusion-bridge/target/quarkus-app/ \
  app@<IP-DEL-SERVIDOR>:/opt/powerfin/pos/fusion-bridge/

# root
chown -R app:app /opt/powerfin/pos/fusion-bridge /var/lib/powerfin/pos
```

En el servidor deben quedar exactamente **5 elementos**: `quarkus-run.jar`, `app/`, `lib/`,
`quarkus/`, `quarkus-app-dependencies.txt`. **No se sube código fuente ni `pom.xml`.**

### 7.3 Configuración (**antes** del servicio)

El bridge **no tiene archivo de configuración en el servidor**: `application.properties` está
compilado dentro del JAR y sus valores se sobrescriben por **variables de entorno** en el unit,
en runtime (sin recompilar).

| Propiedad del JAR | Variable de entorno | Default |
|---|---|---|
| `fusion.ip` | `FUSION_IP` | `localhost` |
| `fusion.port` | `FUSION_PORT` | `3011` |
| `powerfin.url` | `POWERFIN_URL` | `http://localhost:8080` |
| `printer.policy` | `PRINTER_POLICY` | `ASK` |

Las IPs de impresora **no** se configuran acá: vienen de la BD (`dispensers.printer_ip`).

### 7.4 Servicio

> **Usuario:** `root` · el proceso corre como `app`

```bash
cat > /etc/systemd/system/fusion-bridge.service << 'EOF'
[Unit]
Description=Powerfin FusionBridge — Wayne Synergy TCP Bridge
After=network.target pos-backend.service

[Service]
Type=simple
User=app
WorkingDirectory=/opt/powerfin/pos/fusion-bridge

ExecStart=/usr/bin/java -Xms64m -Xmx256m -jar quarkus-run.jar

Restart=always
RestartSec=10
MemoryMax=1200M

Environment="FUSION_IP=<IP-DEL-SYNERGY>"
Environment="FUSION_PORT=3011"
Environment="POWERFIN_URL=http://localhost:8080"
Environment="PRINTER_POLICY=ASK"
# CORS: el navegador manda `Origin` en TODO POST (aunque sea el mismo dominio),
# así que el bridge rechaza con 403 "CORS Rejected" cualquier origen que no
# esté en la lista. Los orígenes de cada estación se declaran ACÁ (no en el
# application.properties del repo, que trae IPs de PAUTE).
Environment="QUARKUS_HTTP_CORS_ORIGINS=https://<IP-DEL-SERVIDOR>,http://<IP-DEL-SERVIDOR>:5173"

StandardOutput=journal
StandardError=journal
SyslogIdentifier=fusion-bridge

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now fusion-bridge
```

> `MemoryMax` es un límite **del cgroup, no del JAR**: no viaja con el artefacto y debe existir en
> cada servidor. Sin él, una fuga de memoria tumba el host completo.
>
> ⚠️ **`QUARKUS_HTTP_CORS_ORIGINS` es obligatorio en cada estación.** Ir por nginx en el mismo
> dominio **no** evita CORS: el navegador envía `Origin` en los POST y Quarkus rechaza con
> `403 CORS Rejected - Invalid origin` (+ cuerpo vacío) si el origen no está listado. Síntoma en
> el POS: *“Authorization failed”* al autorizar el preset, mientras las lecturas (GET) funcionan.
> Verificar:
>
> ```bash
> curl -sk -i -X POST https://<IP>/bridge/api/dispatch/authorize \
>   -H 'Content-Type: application/json' -H 'Origin: https://<IP>' -d '{}' | head -3
> # 403 → falta el origen en la lista · 200/4xx ≠ CORS → OK
> ```

### 7.5 Verificar

```bash
# 1. La consola responde
echo -n "00012|5|2||ECHO||||^" | nc -v <IP-DEL-SYNERGY> 3011

# 2. El bridge está conectado
curl -s http://127.0.0.1:8090/health
# {"status":"OK","fusionConnected":true, ...}
```

⚠️ **`/health` devuelve HTTP 503 mientras no haya conexión con el Synergy**
(`{"status":"DEGRADED","fusionConnected":false}`). Un 503 acá **no** significa bridge caído:
revisá la red hacia `<IP-DEL-SYNERGY>:3011`.

### 7.6 Watchdog del bridge (recomendado)

`systemd Restart=always` **no** cubre un JVM colgado: el proceso sigue vivo, el puerto sigue
abierto y el event loop está muerto. El watchdog lo detecta y reinicia.

El script interpreta los códigos así — **`503` no es un cuelgue**:

| `/health` | Significado | Acción |
|---|---|---|
| `200` | bridge OK y conectado al Fusion | nada |
| `503` | bridge **vivo**, sin conexión al Synergy (`DEGRADED`) | nada |
| `000` | no responde (event loop muerto) | 2 fallos seguidos → `systemctl restart fusion-bridge` |

> ⚠️ Usar la versión del repo que hace esta distinción. Las versiones viejas usaban `curl -f`, que
> falla con 503 → reiniciaban el bridge en bucle durante cada corte del Synergy.

```bash
# root
mkdir -p /opt/powerfin/bin
install -m 755 -o root -g root scripts/fusion-bridge-watchdog.sh /opt/powerfin/bin/fusion-bridge-watchdog.sh
install -m 644 -o root -g root scripts/systemd/fusion-bridge-watchdog.service /etc/systemd/system/
install -m 644 -o root -g root scripts/systemd/fusion-bridge-watchdog.timer   /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now fusion-bridge-watchdog.timer

# verificar: no debe reiniciar el bridge con /health en 200
systemctl list-timers fusion-bridge-watchdog.timer --no-pager
sudo systemctl start fusion-bridge-watchdog.service   # exit 0
systemctl show fusion-bridge -p MainPID               # el mismo PID de antes
```

---

## 8. POS Frontend (`:5173`)

### 8.1 Qué subir — desde la máquina de desarrollo

```bash
cd ~/grisbiapps/powerfin_pos_gas

rsync -av \
  --exclude='node_modules/' \
  --exclude='.svelte-kit/' \
  --exclude='build/' \
  --exclude='.git/' \
  --exclude='.env' \
  pos/ app@<IP-DEL-SERVIDOR>:/opt/powerfin/pos/pos/

# root
chown -R app:app /opt/powerfin/pos/pos
```

Se sube el **código**, no un build: el POS corre `vite dev` en el servidor. `static/` es
obligatorio (iconos + `sw.js` de la PWA); `package-lock.json` también (versiones probadas).

### 8.2 Dependencias

> **Usuario:** `app`

```bash
sudo -u app bash -lc 'cd /opt/powerfin/pos/pos && npm install'
```

### 8.3 Configuración — `.env` (**antes** del servicio)

```bash
sudo -u app bash -lc 'cat > /opt/powerfin/pos/pos/.env << "EOF"
VITE_USE_MOCKS_POWERFIN=false
VITE_USE_MOCKS_BRIDGE=false
EOF'
```

> Con `true` el POS funciona con **datos falsos** y no toca ni el backend ni el bridge.

El POS no necesita configurar IPs: `vite.config.ts` proxya `/api/pos` → `:8080` y `/bridge` →
`:8090` en localhost.

### 8.4 Servicio

> **Usuario:** `root` · el proceso corre como `app`

```bash
cat > /etc/systemd/system/pos-frontend.service << 'EOF'
[Unit]
Description=Powerfin POS Frontend
After=network.target pos-backend.service fusion-bridge.service

[Service]
Type=simple
User=app
WorkingDirectory=/opt/powerfin/pos/pos
ExecStart=/usr/bin/npm run dev -- --host 0.0.0.0 --port 5173
Restart=always
RestartSec=5

StandardOutput=journal
StandardError=journal
SyslogIdentifier=pos-frontend

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now pos-frontend
```

### 8.5 Verificar

```bash
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:5173    # 200

# Prueba del proxy hacia el bridge (503/200 del bridge = proxy OK)
curl -s http://127.0.0.1:5173/bridge/health
```

Y desde la LAN, en el navegador: `http://<IP-DEL-SERVIDOR>:5173`

---

## 9. Admin Frontend (`:5174`)

### 9.1 Qué subir — desde la máquina de desarrollo

```bash
cd ~/grisbiapps/powerfin_pos_gas

rsync -av \
  --exclude='node_modules/' \
  --exclude='.svelte-kit/' \
  --exclude='build/' \
  --exclude='.git/' \
  --exclude='.gitignore' \
  admin/ app@<IP-DEL-SERVIDOR>:/opt/powerfin/pos/admin/

# root
chown -R app:app /opt/powerfin/pos/admin
```

El Admin **no tiene** `static/` ni `.env`: no hay nada más que subir.

### 9.2 Dependencias

> **Usuario:** `app`

```bash
sudo -u app bash -lc 'cd /opt/powerfin/pos/admin && npm install'
```

### 9.3 Hosts permitidos por el dev server (**antes** del servicio)

Vite (≥5.4.12 / 6.x) **rechaza** las peticiones cuyo cabecera `Host` no esté declarada (protección
contra DNS rebinding). Si el dominio o la IP de la estación no están en la lista, el navegador
muestra:

```
Blocked request. This host ("<dominio>") is not allowed.
```

**No se edita `vite.config.ts`**: es el mismo archivo para todas las estaciones y la lista se lee
de la variable de entorno `VITE_ALLOWED_HOSTS` (separada por comas). Desde la máquina de
desarrollo, con la ficha de la estación ya completa:

```bash
./scripts/estacion.sh <estacion> hosts
```

El script escribe un **drop-in de systemd** para `pos-frontend` y `admin-frontend`

```ini
# /etc/systemd/system/<unit>.service.d/allowed-hosts.conf
[Service]
Environment="VITE_ALLOWED_HOSTS=<PUBLIC_HOST>,<SERVER_LAN>,localhost,127.0.0.1"
```

recarga systemd y reinicia ambos servicios. Es **idempotente**: si el drop-in ya tiene el valor,
no toca nada.

> Manual (solo si no podés usar el script): crear el directorio
> `/etc/systemd/system/<unit>.service.d/`, escribir el `.conf` de arriba, `systemctl daemon-reload`
> y `systemctl restart <unit>`. La lista del código mantiene los valores de PAUTE como respaldo,
> así que las estaciones ya instaladas no cambian.

### 9.4 Servicio

> **Usuario:** `root` · el proceso corre como `app`

```bash
cat > /etc/systemd/system/admin-frontend.service << 'EOF'
[Unit]
Description=Powerfin Admin Frontend
After=network.target pos-backend.service

[Service]
Type=simple
User=app
WorkingDirectory=/opt/powerfin/pos/admin
ExecStart=/usr/bin/npm run dev -- --host 0.0.0.0 --port 5174
Restart=always
RestartSec=5

StandardOutput=journal
StandardError=journal
SyslogIdentifier=admin-frontend

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now admin-frontend
```

### 9.5 Verificar

```bash
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:5174    # 200
```

Desde la LAN: `http://<IP-DEL-SERVIDOR>:5174`. Si aparece `Blocked request` → §9.3.

---

## 10. Nginx — HTTPS, un solo puerto y PWA instalable

> **Usuario:** `root`
>
> Opcional para operar (`http://<IP-DEL-SERVIDOR>:5173` funciona sin Nginx). **Obligatorio** si se
> quiere la PWA instalable: los navegadores exigen HTTPS para el service worker.

### 10.1 Certificado

Local sin dominio público → **auto-firmado, con SAN** (los navegadores modernos ignoran el `CN`
solo: sin `subjectAltName` el certificado se rechaza aunque lo agregues como excepción):

```bash
apt install -y nginx
mkdir -p /etc/nginx/ssl

openssl req -x509 -nodes -days 3650 -newkey rsa:2048 \
  -keyout /etc/nginx/ssl/pos-key.pem \
  -out /etc/nginx/ssl/pos-cert.pem \
  -subj "/CN=<IP-DEL-SERVIDOR>" \
  -addext "subjectAltName=IP:<IP-DEL-SERVIDOR>,DNS:<DOMINIO>"

chmod 600 /etc/nginx/ssl/pos-key.pem
chmod 644 /etc/nginx/ssl/pos-cert.pem

# verificar
openssl x509 -in /etc/nginx/ssl/pos-cert.pem -noout -subject -ext subjectAltName -enddate
```

> ⚠️ **La PWA no se instala con un certificado no confiado.** Chrome acepta navegar tras el aviso,
> pero **bloquea el registro del service worker**: no aparece "Instalar Powerfin GAS". Para que
> funcione hay que instalar `pos-cert.pem` como autoridad de confianza en cada PC/tablet, o usar un
> dominio real (Cloudflare con certificado válido).

Con dominio propio y DNS apuntando al servidor: `apt install -y certbot python3-certbot-nginx` y
`certbot --nginx -d <DOMINIO>`.

### 10.2 Proxy inverso

```bash
cat > /etc/nginx/sites-available/powerfin-pos << 'EOF'
server {
    listen 443 ssl;
    ssl_certificate     /etc/nginx/ssl/pos-cert.pem;
    ssl_certificate_key /etc/nginx/ssl/pos-key.pem;

    allow <RED-LAN>/24;
    deny all;

    # POS — dev server (HMR + SSE)
    location / {
        proxy_pass http://127.0.0.1:5173;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_read_timeout 3600s;
    }

    # POS Backend API
    location /api/ {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_read_timeout 30s;
    }

    # FusionBridge — REST + SSE (sin buffer, o el SSE no llega)
    location /bridge/ {
        proxy_pass http://127.0.0.1:8090/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header Connection '';
        proxy_buffering off;
        proxy_cache off;
        proxy_read_timeout 3600s;
        chunked_transfer_encoding on;
    }
}

# Admin — bloque aparte, en su propio puerto.
# NO usar `location /admin`: el proyecto admin/ no define `paths.base`
# (svelte.config.js), así que se sirve en la raíz `/` y quedaría en 404.
# Si se quiere publicar bajo /admin, primero agregar paths.base = '/admin'
# y reconstruir; mientras tanto, este bloque es lo correcto.
server {
    listen 8443 ssl;
    ssl_certificate     /etc/nginx/ssl/pos-cert.pem;
    ssl_certificate_key /etc/nginx/ssl/pos-key.pem;

    allow <RED-LAN>/24;
    deny all;

    location / {
        proxy_pass http://127.0.0.1:5174;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
EOF

ln -sf /etc/nginx/sites-available/powerfin-pos /etc/nginx/sites-enabled/powerfin-pos
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl enable --now nginx && systemctl reload nginx
```

Firewall para HTTPS (reemplaza las reglas de los puertos directos del §11):

```bash
ufw allow from <IP-PC-1> to any port 443
ufw allow from <IP-PC-1> to any port 8443
ufw allow from <IP-PC-2> to any port 443
ufw allow from <IP-PC-2> to any port 8443
```

Verificación (todo contra el propio servidor):

```bash
curl -sk -o /dev/null -w '%{http_code}\n' https://<IP-DEL-SERVIDOR>/                 # 200 POS
curl -sk -o /dev/null -w '%{http_code}\n' https://<IP-DEL-SERVIDOR>/api/pos/config   # 401 = nginx → backend OK
curl -sk -o /dev/null -w '%{http_code}\n' https://<IP-DEL-SERVIDOR>/bridge/health    # 200 bridge
curl -sk -o /dev/null -w '%{http_code}\n' https://<IP-DEL-SERVIDOR>:8443/            # 200 Admin

# SSE atraviesa nginx (debe imprimir event:INIT y event:PING)
timeout 5 curl -sk -N https://<IP-DEL-SERVIDOR>/bridge/api/events | head -c 200
```

Si el SSE no llega, falta `proxy_buffering off` en `location /bridge/`.

Los puertos directos (`5173`, `5174`, `8090`) siguen funcionando: Nginx solo agrega, no reemplaza.

### 10.3 Instalar la PWA

```
1. Abrir https://<IP-DEL-SERVIDOR> en Chrome
2. "Conexión no segura" → Avanzado → Continuar   (solo la primera vez)
3. Banner "Instalar Powerfin GAS"  (o ⋮ → Agregar a pantalla de inicio)
4. Ícono en el home → abre en fullscreen
```

En iPhone/Safari: Compartir → "Agregar a la pantalla de inicio".

**Puertos con Nginx:** POS en `https://<IP-DEL-SERVIDOR>/` y Admin en
`https://<IP-DEL-SERVIDOR>:8443/`. Si se quiere el Admin bajo `/admin`, hay que definir
`paths.base = '/admin'` en `admin/svelte.config.js` — hoy **no** está definido, y publicarlo ahí
sin eso produce 404.

---

## 11. Firewall

> **Usuario:** `root`
>
> `<RED-LAN>` es la subred **de esa estación**. Copiar la de otra sucursal deja el POS inaccesible
> desde su propia LAN.

```bash
apt install -y ufw

ufw default deny incoming
ufw default allow outgoing

# SSH: cualquier origen (Tailscale ya cifra y autentica)
ufw allow 22

# Frontends y APIs: solo LAN
ufw allow from <RED-LAN>/24 to any port 5173
ufw allow from <RED-LAN>/24 to any port 5174
ufw allow from <RED-LAN>/24 to any port 8080
ufw allow from <RED-LAN>/24 to any port 8090

ufw enable
ufw status verbose
```

**Con Nginx activo** (§10) hay dos posturas válidas:

| Postura | Reglas | Cuándo |
|---|---|---|
| **Coexistencia** *(la que se usó en Naranjal)* | dejar `5173`/`5174`/`8090` **y** agregar `443`/`8443` | mientras se valida Nginx: si algo falla, el acceso directo sigue vivo |
| **Solo HTTPS** | borrar los directos y dejar `443`/`8443` | una vez que HTTPS está probado en todos los dispositivos |

```bash
# agregar HTTPS sin quitar los directos
ufw allow from <IP-PC-1> to any port 443
ufw allow from <IP-PC-1> to any port 8443

# más adelante, si se quiere cerrar del todo
ufw delete allow from <IP-PC-1> to any port 5173
ufw delete allow from <IP-PC-1> to any port 8090
ufw delete allow from <IP-PC-2> to any port 5173
ufw delete allow from <IP-PC-2> to any port 8090
ufw delete allow from <IP-PC-2> to any port 5174
```

> ⚠️ **El acotado por IP tiene un costo operativo:** si un PC de despacho cambia de IP (DHCP), el
> POS deja de abrir sin ningún mensaje. **Reservar esas IPs en el DHCP del router.**
>
> ⚠️ **`ufw` no cubre la tailnet.** Tailscale inserta su cadena `ts-input` **antes** de las de
> `ufw`, así que con *shields up* desactivado acepta el tráfico del tailnet sin consultar `ufw`
> (verificar con `iptables -L INPUT -n --line-numbers`: `ts-input` es la regla 1). Para limitar el
> acceso por Tailscale hay que usar **ACLs en la consola de Tailscale**, no reglas del servidor.

Si se quiere restringir a IPs puntuales en vez de toda la subred:

```bash
ufw delete allow from <RED-LAN>/24 to any port 5173
ufw allow from <IP-PC-1> to any port 5173
ufw allow from <IP-PC-2> to any port 5173
```

---

## 12. Verificación integral

> **Usuario:** `root` para `systemctl` / `journalctl` · `app` para los `curl`

```bash
systemctl status pos-backend fusion-bridge pos-frontend admin-frontend --no-pager

curl -s http://127.0.0.1:8080/health          # backend
curl -s http://127.0.0.1:8090/health          # bridge (503 = sin Fusion)
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:5173   # POS
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:5174   # Admin
```

| Servicio | Puerto | Escucha en | Esperado |
|---|---|---|---|
| `pos-backend` | `8080` | `127.0.0.1` | `/health` 200 |
| `fusion-bridge` | `8090` | `0.0.0.0` | 200 + `fusionConnected:true` (503 hasta conectar) |
| `pos-frontend` | `5173` | `0.0.0.0` | 200 |
| `admin-frontend` | `5174` | `0.0.0.0` | 200 |

Prueba de punta a punta (lo que valida todo junto):

1. Login en el POS con un usuario `DISPATCHER`.
2. Abrir turno.
3. Un despacho de prueba por grado → ticket impreso.
4. Cierre de turno con cuadre de caja.
5. Login en el Admin → dashboard con la venta del día.

Checklist completo por estación: `docs/estaciones/<estacion>/PUESTA_EN_MARCHA.md`.

---

## 13. Actualizaciones (deploy)

> **Usuario:** desde la **máquina de desarrollo** (`app@<IP-DEL-SERVIDOR>`) · en el servidor, `root`

Dos caminos. Elegí uno, no los mezcles.

### 13.1 Script de deploy (recomendado, tiene pre-deploy y CLI)

```bash
./scripts/deploy-to-<estacion>.sh backend    # o frontend | admin | fusion | all
```

En el servidor:

```bash
powerfin-gas pending       # ver qué llegó
powerfin-gas deploy-all    # aplicar + reiniciar (corre alembic)
powerfin-gas status        # health checks
```

### 13.2 Manual (una pieza)

```bash
# Backend
rsync -av --exclude='venv/' --exclude='__pycache__/' --exclude='.env' \
  pos_backend/ app@<IP-DEL-SERVIDOR>:/opt/powerfin/pos/backend/
ssh root@<IP-DEL-SERVIDOR> 'chown -R app:app /opt/powerfin/pos/backend && systemctl restart pos-backend'

# FusionBridge
rsync -av fusion-bridge/target/quarkus-app/ app@<IP-DEL-SERVIDOR>:/opt/powerfin/pos/fusion-bridge/
ssh root@<IP-DEL-SERVIDOR> 'chown -R app:app /opt/powerfin/pos/fusion-bridge && systemctl restart fusion-bridge'

# POS / Admin (código + configs)
rsync -av --exclude='node_modules/' --exclude='.svelte-kit/' --exclude='build/' --exclude='.env' \
  pos/ app@<IP-DEL-SERVIDOR>:/opt/powerfin/pos/pos/
ssh root@<IP-DEL-SERVIDOR> 'chown -R app:app /opt/powerfin/pos/pos && systemctl restart pos-frontend'
```

### 13.3 Lo que hay que recordar

| Cambio hecho en dev | ¿Qué hacer en el servidor? |
|---|---|
| Solo `.svelte` / `.ts` de POS o Admin | `rsync` + `systemctl restart` |
| **Nueva dependencia** en `package.json` | subir `package.json` + `package-lock.json` + `npm install` + restart |
| Código Python | `rsync` + restart (`uvicorn` sin `--reload`) |
| Migración nueva (`alembic/versions/`) | subir + `alembic upgrade head` |
| Código Java | compilar en dev → subir `quarkus-app/` → restart |
| Default de `application.properties` | recompilar el JAR (los valores por estación van por env) |

> ⚠️ Los scripts `deploy-to-*.sh frontend/admin` suben **solo `src/`**. No sirven para la primera
> instalación ni para cambios de dependencias.

---

## 14. Estructura de directorios

```
/opt/powerfin/pos/
├── backend/                  # Python FastAPI
│   ├── venv/                 # deps (app)
│   ├── .env                  # config (app, 640)
│   ├── app/                  # código
│   └── alembic/ + alembic.ini
├── fusion-bridge/            # Java Quarkus (solo artefactos)
│   ├── quarkus-run.jar
│   ├── app/ · lib/ · quarkus/
│   └── quarkus-app-dependencies.txt
├── pos/                      # SvelteKit POS (modo dev)
│   ├── node_modules/         # deps (app)
│   ├── .env                  # VITE_USE_MOCKS_* = false
│   ├── static/               # iconos + sw.js
│   └── src/ + configs
└── admin/                    # SvelteKit Admin (modo dev)
    ├── node_modules/
    ├── src/ + configs
    └── vite.config.ts        # allowedHosts por estación

/var/lib/powerfin/pos/        # datos del bridge (app:app)
├── pending_sales.json        # ventas no enviadas al backend
└── receipt-template.txt      # plantilla del ticket (editable vía API)

/etc/systemd/system/
├── pos-backend.service
├── fusion-bridge.service
├── pos-frontend.service
└── admin-frontend.service
```

---

## 15. Problemas conocidos

> Todos estos aparecieron instalando una estación real.

| Síntoma | Causa | Solución |
|---|---|---|
| `ModuleNotFoundError: No module named 'psycopg2'` al migrar | Alembic usa el driver sync | `pip install psycopg2-binary` (ya está en `requirements.txt`) |
| `Blocked request. This host is not allowed.` en Admin | `allowedHosts` sin la IP/dominio de la estación | §9.3 |
| `/health` del bridge devuelve **503** | El bridge está arriba pero **sin conexión al Synergy** | `nc -v <IP-DEL-SYNERGY> 3011`; no es un fallo del bridge |
| El bridge se reinicia cada 2 minutos | Watchdog habilitado con `/health` en 503 | Deshabilitarlo hasta ver 200 |
| `powerfin-gas stop-all` → `sudo: command not found` | `sudo` no instalado, o `app` sin regla en `/etc/sudoers.d/powerfin` | §2.1 |
| `EACCES` al imprimir / guardar / migrar | Archivos root-owned dentro de `/opt/powerfin/pos` | `chown -R app:app /opt/powerfin/pos` |
| POS muestra datos que no son de la estación | `VITE_USE_MOCKS_*=true` | §8.3 con ambos `false` |
| El POS no abre desde otro dispositivo de la LAN | Vite escuchando solo en localhost | `--host 0.0.0.0` en el unit |
| El seed dice «La base ya tiene company_info» | Ya se corrió un seed | Es la guardia anti-duplicado; para rehacer: §6.2 |
| Facturas con `sri_status = PENDING` sin llegar a Key49 | El reenvío es **manual** | `docs/SOP_REENVIO_SRI_KEY49.md` |
| Surtidor en `PAUSED` | Requiere comando explícito | `docs/SOP_DESTRABAR_SURTIDOR_PAUSED.md` |
| Surtidor en `CALLING` | No es bloqueo: es el switch de pistola | `docs/SOP_DESTRABAR_SURTIDOR_CALLING.md` |

---

## Apéndice — Referencias

| Tema | Documento |
|---|---|
| Estado y datos de cada estación | `docs/estaciones/<estacion>/` |
| Deploy y actualizaciones | `docs/DEPLOY_QUICK.md` |
| Protocolo Fusion / Synergy | `docs/FUSION_PROTOCOL.md` · `docs/CONFIGURACION_WAYNE.md` |
| Arquitectura del bridge | `docs/FUSION_BRIDGE.md` |
| Backend (schema, APIs, reglas) | `docs/POS_BACKEND.md` |
| Reenvío de facturas Key49 | `docs/SOP_REENVIO_SRI_KEY49.md` |
| Credenciales de soporte | `docs/estaciones/<estacion>/CREDENCIALES.md` (no versionado) |
