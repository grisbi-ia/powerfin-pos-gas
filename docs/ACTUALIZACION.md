# Actualizar una estación a una versión nueva

> Runbook para subir cambios a un servidor que **ya está en producción**.
> Se escribe **una vez por versión**: lo genérico va acá, lo específico de cada
> estación va en su ficha (`docs/estaciones/<est>/ESTACION.env`) y en su `BITACORA.md`.
>
> Última actualización: **2026-12-02** (v0.44.1)

---

## Regla que evita sorpresas

| Componente | Se compila… | Por eso… |
|---|---|---|
| Backend (Python) | nada | se copia y se reinicia |
| Frontend / Admin | **en el servidor** (`npm run build`) | los `node_modules` viven allá |
| FusionBridge (Java) | **en desarrollo** (JDK 21) | el servidor no tiene JDK ni Maven |

Si el commit no tocó `fusion-bridge/src`, **no se recompila ni se reinicia el bridge**.
Si no hay archivos nuevos en `pos_backend/alembic/versions/`, **no hay migración de esquema**.

Ambas cosas se verifican en un comando:

```bash
git diff --stat <tag-viejo>..<tag-nuevo> -- pos_backend/app pos_backend/alembic pos/src admin/src fusion-bridge/src
```

---

## Checklist genérico (sirve para cualquier versión)

| # | Paso | Comando |
|---|---|---|
| 0 | Tests en verde **antes** de etiquetar | `cd pos_backend && pytest` · `cd pos && npm run test && npm run check` |
| 1 | Leer qué cambia y si toca esquema o Java | el `git diff --stat` de arriba |
| 2 | Conectividad al servidor | `ssh -o BatchMode=yes app@<IP> 'hostname'` |
| 3 | Respaldo de la BD | en el servidor: `sudo powerfin-gas backup-db` |
| 4 | Subir al pre-deploy | `./scripts/estacion.sh <est> deploy [componentes]` |
| 5 | Aplicar y reiniciar | el mismo comando hace `powerfin-gas deploy-<comp>` |
| 6 | Verificar | `powerfin-gas status` + una operación real (ver abajo) |
| 7 | Anotar en la bitácora de la estación | qué versión, qué se verificó, qué quedó pendiente |

**Ventana**: hacerlo fuera de horario de operación. El backend se reinicia unos segundos; el
bridge solo si se desplegó Java, y al reiniciar pierde la conexión TCP con el Synergy (se
reconecta solo en ~10 s).

---

# PAUTE — ventana de actualización `v0.40.10` → `v0.44.1`

> **Estado del servidor**: `v0.40.10` (commit `2585ad1`, 2026-11-21). Esquema en
> `a1b2c3d4e5f6`. Este runbook está escrito contra ese estado exacto.
>
> **Alcance del salto**: backend + frontend del POS. **No** se recompila ni se reinicia el
> FusionBridge (no cambió ni una línea de `fusion-bridge/src`) y el Admin **no** necesita deploy
> (su único cambio es `vite.config.ts`, y la lista por defecto ya incluye el dominio de PAUTE).

## Qué recibe PAUTE

| Cambio | Componente | Riesgo |
|---|---|---|
| DATAGO parametrizado (`datago_*` en `system_config`, `X-API-Key`) | backend | **Medio**: sin las filas, la consulta de identidad queda **deshabilitada** (el POS pide los datos a mano). No rompe la venta ni da error. |
| Cédula/RUC igual; **tipos nuevos `PAS` (06) y `EXT` (08)**; se eliminó el *fallback* silencioso a cédula en Key49 | backend | **Bajo en PAUTE**: el 100 % de los clientes son `CED`/`RUC` (8.448 + 2.964) y **0 de 22.022** despachos cobrados en 90 días usan otro tipo. |
| Decimales negativos serializados como número (`money()`) | backend + POS | **Bajo**, pero es el más visible: sin él, un turno con saldo cero/negativo rompe el “Resumen de Turno”. |
| `receipt-data` de un turno abierto → **409** (antes 500) | backend | Ninguno (la UI solo reimprime turnos `CLOSED`). |
| Colores por producto (Eco verde / Diésel naranja / Súper beige) + pestañas CED·RUC·PAS·EXT | frontend | **Bajo**: solo UI. Requiere recargar la PWA. |
| **Migración `b7c8d9e0f1a2`**: `persons.id_number` 13 → **20** | alembic | **Bajo**: ampliar un `varchar` en PostgreSQL es cambio de catálogo (no reescribe la tabla). Pide un `ACCESS EXCLUSIVE` momentáneo. |

**Sin cambios**: `fusion-bridge/**`, `admin/src/**`, esquema de cualquier otra tabla.

## Paso 0 — acceso desde la máquina de desarrollo (**bloqueante**)

Verificado el 2026-12-02: PAUTE **no acepta la llave** de la máquina de desarrollo.

```bash
ssh -o BatchMode=yes app@100.97.47.123 'hostname'
# → app@100.97.47.123: Permission denied (publickey,password)
```

Sin esto no hay `rsync`/`scp` automático. Arreglarlo **una vez** (pide la contraseña de `app`):

```bash
ssh-copy-id -i ~/.ssh/id_ed25519.pub app@100.97.47.123
ssh -o BatchMode=yes app@100.97.47.123 'hostname'      # debe responder
```

> Si no se puede agregar la llave en esta ventana: hacer el `rsync` a mano (pide contraseña) o
> correr los pasos desde una terminal con sesión SSH abierta al servidor.

## Paso 1 — preflight en el servidor (5 minutos, todo lectura)

```bash
ssh app@100.97.47.123

# 1.1 versión del esquema: debe decir a1b2c3d4e5f6 (una sola migración pendiente)
cd /opt/powerfin/pos/backend && venv/bin/alembic current

# 1.2 ¿psycopg2 instalado? Alembic lo necesita (driver sync)
venv/bin/python -c "import psycopg2; print('psycopg2', psycopg2.__version__)"
#   → si falla:  venv/bin/pip install -r requirements.txt

# 1.3 ¿el .env tiene las credenciales que lee el CLI nuevo?
grep -cE '^DATABASE_(USER|PASSWORD)=' .env       # debe imprimir 2

# 1.4 servicios y espacio
powerfin-gas status
df -h /opt /home | tail -2

# 1.5 ¿el POS que usan los despachadores sale de ESTE servidor?
#     La ficha documenta terminales en 192.168.1.10; confirmar que apuntan al
#     host que se va a actualizar (si el frontend vive en otra máquina, esa
#     también necesita el deploy o quedará con la UI vieja).
ss -ltnp | grep -E ':5173|:5174'
```

Si **1.2** falla, resolvelo **antes** del deploy: `deploy-backend` corre `alembic upgrade head`
automáticamente y, si la migración falla, **el backend no se reinicia** (queda con el código viejo
en memoria y el deploy se aborta a mitad de camino). Reintentarlo después de instalar el paquete es
seguro: copiar archivos y migrar son idempotentes.

## Paso 2 — confirmar la API key de DATAGO desde PAUTE

```bash
curl -s -m 10 -H "X-API-Key: $DATAGO_API_KEY" \
  "http://131.161.221.131:2356/v1/info/BASIC/sri/1790010937001" | head -c 200
```

| Respuesta | Qué hacer |
|---|---|
| `"successful":true` | seguir |
| `401` / `403` | la key no sirve → rotarla antes de desplegar |
| timeout | PAUTE no sale a `131.161.221.131:2356` → revisar firewall del servidor |

## Paso 3 — sincronizar el CLI `powerfin-gas` del servidor

El CLI instalado es anterior a estos cambios: con él, `deploy-frontend` mete los archivos de
configuración del POS **dentro de `src/`** y no actualiza `vite.config.ts`. El nuevo lee las
credenciales de la BD desde el `.env` (verificado en 1.3), soporta servidores sin `sudo` y avisa
con un mensaje claro si falta `psycopg2` en el venv.

```bash
# desde desarrollo
scp scripts/powerfin-gas app@100.97.47.123:bin/powerfin-gas
ssh app@100.97.47.123 'chmod +x bin/powerfin-gas && powerfin-gas help | head -3'
```

## Paso 4 — insertar las filas de configuración (antes del deploy)

El código **viejo** las ignora; el **nuevo** sin ellas deja la consulta de identidad deshabilitada.
Por eso el orden es: config primero, deploy después.

```sql
INSERT INTO system_config (key, value) VALUES
  ('datago_enabled',          'true'),
  ('datago_api_key',          'dgo_...'),
  ('datago_base_url',         'http://131.161.221.131:2356'),
  ('datago_endpoint_profile', 'BASIC'),
  ('datago_timeout_seconds',  '5')
ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value;

SELECT key, left(value, 10) FROM system_config WHERE key LIKE 'datago%' ORDER BY key;
```

> `ON CONFLICT (key)` hace que sea seguro repetirlo: actualiza el valor y no duplica filas.

## Paso 5 — respaldo de la base

```bash
sudo powerfin-gas backup-db          # queda en /home/app/backups/
ls -lh /home/app/backups | tail -3
```

## Paso 6 — desplegar backend + frontend

> Fuera de horario de operación. El backend se reinicia unos segundos y el POS se recompila
> (~1 min). El bridge **no** se toca.

```bash
# en desarrollo
./scripts/estacion.sh paute deploy backend frontend
```

Qué hace, en orden: `rsync` al pre-deploy (`/home/app/powerfin-deploy/`) → `sudo powerfin-gas
deploy-backend` (copia `app/`, `alembic/`, `alembic.ini`, **corre `alembic upgrade head`** y
reinicia `pos-backend`) → `deploy-frontend` (copia `src/` + `vite.config.ts`, `npm run build`,
reinicia `pos-frontend`).

Equivalente manual (si no hay llave SSH): `./scripts/deploy-to-server.sh backend` y
`./scripts/deploy-to-server.sh frontend` desde una terminal con contraseña, y luego en el servidor
`sudo powerfin-gas deploy-backend` / `sudo powerfin-gas deploy-frontend`.

> ⚠️ **No** usar `deploy` sin argumentos: despliega los cuatro componentes y **reinicia el
> FusionBridge** sin necesidad.

## Paso 7 — verificar (todo debe pasar antes de cerrar la ventana)

```bash
# 7.1 servicios + health
powerfin-gas status                      # 4 🟢 y :8080/:8090/:5173/:5174 → 200

# 7.2 el esquema quedó al día
cd /opt/powerfin/pos/backend && venv/bin/alembic current     # b7c8d9e0f1a2 (head)
# la columna debe medir 20:
#   SELECT character_maximum_length FROM information_schema.columns
#   WHERE table_name='persons' AND column_name='id_number';

# 7.3 sin errores en el arranque
sudo journalctl -u pos-backend --since "-10 min" | grep -icE "traceback|ProgrammingError"   # 0

# 7.4 el bridge quedó como estaba (no se reinició)
systemctl show -p ActiveEnterTimestamp --value fusion-bridge   # fecha anterior a la ventana
```

Pruebas funcionales, en este orden:

1. **Consulta de identidad**: cédula **nueva** → trae nombre y dirección (`source:"identity_api"`);
   una **ya registrada** → `source:"database"`; una **inexistente** → 422 “no existe en el registro”.
2. **Una venta real completa** (autorizar → despachar → cobrar → ticket). Es lo único que prueba el
   camino que factura.
3. **Resumen de Turno con saldo ≤ 0** (el bug de `-0.0`): abrir turno, registrar un depósito mayor a
   las ventas y entrar a *Resumen de Turno*. Debe abrir y mostrar el saldo negativo formateado.
4. **Reimprimir el cierre de un turno `CLOSED`** desde Historial (no debe dar error).
5. Recargar la **PWA** en los terminales de despacho (el frontend cambió). Si el POS se sirve desde
   otra máquina distinta del servidor, actualizarla también: `deploy frontend` solo toca el host
   donde corre `powerfin-gas`.

## Paso 8 — rollback

```bash
# en desarrollo: volver a la versión anterior de los dos componentes desplegados
git checkout v0.40.10
./scripts/estacion.sh paute deploy backend frontend
git checkout main
```

- **El esquema NO se revierte.** `persons.id_number` en `varchar(20)` es compatible con el código
  viejo: no hace falta `alembic downgrade` (y no conviene hacerlo en producción).
- Las filas `datago_*` **se quedan**: el código viejo las ignora.
- Si después se vuelve a subir a `v0.44.1`, `alembic upgrade head` no hace nada (idempotente).

## Pendientes de PAUTE que **no** bloquean esta actualización

| Tema | Por qué importa | Qué hacer |
|---|---|---|
| **CORS del bridge** | Hoy funciona porque el POS se abre en `http://192.168.1.10:5173`, origen que está en la lista hardcodeada. El día que se sirva por **HTTPS/dominio** aparece el mismo *“Authorization failed”* que tuvo Naranjal. | Agregar `Environment="QUARKUS_HTTP_CORS_ORIGINS=..."` al unit de `fusion-bridge` (ver `INSTALL.md` §7.4) y reiniciar el bridge. |
| **Ficha incompleta** | `docs/estaciones/neoguayas-paute/ESTACION.env` tiene `NGINX_MANAGED=false`, `SUPPORT_IPS` vacío y `SYS_CONFIG` vacío. | Relevar el vhost real y las IPs de soporte, completar la ficha y correr `./scripts/estacion.sh paute check`. Recién entonces `estacion.sh paute nginx` / `db` son seguros. |
| **`pgcrypto`** | Ya instalado (`1.3`). | Nada. |

---

## Plantilla para la próxima versión

```markdown
## vX.Y.Z — qué recibe <estación>

| Cambio | Componente | ¿Migración? | ¿Java? | Riesgo |
|---|---|---|---|---|

### Prerrequisitos
- [ ] ...

### Pasos
1. [ ] ...

### Verificación
- [ ] ...

### Rollback
- [ ] volver a <tag-anterior>
```
