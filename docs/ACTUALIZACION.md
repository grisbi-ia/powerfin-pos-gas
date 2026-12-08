# Actualizar una estación a una versión nueva

> Runbook para subir cambios a un servidor que **ya está en producción**.
> Se escribe **una vez por versión**: lo genérico va acá, lo específico de cada
> estación va en su ficha (`docs/estaciones/<est>/ESTACION.env`) y en su `BITACORA.md`.
>
> Última actualización: **2026-12-07** (v0.46.3)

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
| 3b | **Datos que bloquean la facturación** (`tax_type_id` = IVA 15 % y productos por contrato) | ver **Paso 4b** |
| 4 | Subir al pre-deploy | `./scripts/estacion.sh <est> deploy [componentes]` |
| 5 | Aplicar y reiniciar | el mismo comando hace `powerfin-gas deploy-<comp>` |
| 6 | Verificar | `powerfin-gas status` + una operación real (ver abajo) |
| 7 | Anotar en la bitácora de la estación | qué versión, qué se verificó, qué quedó pendiente |

**Ventana**: hacerlo fuera de horario de operación. El backend se reinicia unos segundos; el
bridge solo si se desplegó Java, y al reiniciar pierde la conexión TCP con el Synergy (se
reconecta solo en ~10 s).

---

# PAUTE — ventana de actualización `v0.40.10` → `v0.46.3`

> **Estado del servidor**: `v0.40.10` (commit `2585ad1`, 2026-11-21). Esquema en
> `a1b2c3d4e5f6`. Este runbook está escrito contra ese estado exacto, **verificado el
> 2026-12-07** contra la BD de PAUTE (`alembic_version`, `persons.id_number` = 13,
> `payment_methods` sin las dos columnas nuevas, `CREDITPU`/`CREDITPR` inactivos).
>
> **Alcance del salto**: backend + **FusionBridge** + frontend del POS. El Admin **no**
> necesita deploy (no cambió una línea de `admin/src`).
>
> **`v0.46.3` = `v0.46.2` + los fixes del 2026-12-07.** Si el tag final sale con otro
> número, cambiarlo acá y en el Paso 8 (es el único lugar donde aparece).
>
> ⚠️ **Sí se despliega el FusionBridge en esta ventana**, por dos motivos:
> 1. **Ticket**: entre `v0.40.10` y `v0.46.3` cambiaron `ReceiptBuilder.java` y
>    `TemplateRenderer.java` (interlineado `ESC 2`, separadores, `[FEED n]`, línea
>    `DESPACHO` en el ticket, `CAJERO` en reimpresiones).
> 2. **Bug de reconexión (v0.46.2)**: el backoff hacía `(long) Math.pow(2, attempts) * 5_000`,
>    que **desborda un `long`** en el intento ~55 → delay **negativo** → `vertx.setTimer()` lanza
>    y **el bucle de reconexión muere para siempre**. Un bridge así queda `DEGRADED` con el
>    Synergy encendido y **no reintenta nunca**; `Restart=always` no lo salva porque el proceso
>    sigue vivo.
>
> El JAR se compila en desarrollo y se copia; al reiniciar, el bridge pierde la conexión TCP
> con el Synergy y se reconecta solo en ~10 s. **No hacerlo con un despacho en curso.**

## Qué recibe PAUTE

| Cambio | Componente | Riesgo |
|---|---|---|
| DATAGO parametrizado (`datago_*` en `system_config`, `X-API-Key`) | backend | **Medio**: sin las filas, la consulta de identidad queda **deshabilitada** (el POS pide los datos a mano). No rompe la venta ni da error. |
| Cédula/RUC igual; **tipos nuevos `PAS` (06) y `EXT` (08)**; se eliminó el *fallback* silencioso a cédula en Key49 | backend | **Bajo en PAUTE**: el 100 % de los clientes son `CED`/`RUC` (8.448 + 2.964) y **0 de 22.022** despachos cobrados en 90 días usan otro tipo. |
| Decimales negativos serializados como número (`money()`) | backend + POS | **Bajo**, pero es el más visible: sin él, un turno con saldo cero/negativo rompe el “Resumen de Turno”. |
| `receipt-data` de un turno abierto → **409** (antes 500) | backend | Ninguno (la UI solo reimprime turnos `CLOSED`). |
| Colores por producto (Eco verde / Diésel naranja / Súper beige) + pestañas CED·RUC·PAS·EXT | frontend | **Bajo**: solo UI. Requiere recargar la PWA. |
| **Migración `b7c8d9e0f1a2`**: `persons.id_number` 13 → **20** | alembic | **Bajo**: ampliar un `varchar` en PostgreSQL es cambio de catálogo (no reescribe la tabla). Pide un `ACCESS EXCLUSIVE` momentáneo. |
| Crédito público resuelto **por código** (`CREDITPU`), no por nombre; `DESPACHO: {{order_id}}` en el ticket | frontend + **bridge** | **Medio, y es el punto delicado de PAUTE**: hoy `CREDITPU` está inactivo y el POS viejo resuelve el crédito por nombre → cae en *TARJETA CREDITO/DEBITO*. Ver §“Formas de pago” más abajo: **hay que activar los dos métodos de crédito o el cobro a crédito se rompe.** |
| Interlineado `ESC 2`, separadores compactos, `[FEED n]` para la firma, `CAJERO` en reimpresiones | **bridge** + backend | **Bajo**, visual. Cambia el aspecto del ticket: conviene reimprimir uno de prueba. |
| **Migración `c9d0e1f2a3b4`**: `payment_methods.is_counter_payment` + `credit_contract_type` | alembic | **Bajo** (dos columnas + CHECK + dos `UPDATE` de seed). Pero **cambia el comportamiento del cobro**: los métodos de crédito dejan de ser botones. |
| **Cuadre de caja: transferencia recibida se contaba dos veces** (INGRESOS + TRANSFERENCIAS RECIBIDAS) y el **TOTAL EFECTIVO del ticket salía inflado** | backend + frontend | **Bajo, y es una corrección visible**: el total impreso cambia (a bien) en turnos con transferencias recibidas. El POS dejó de recalcular el total: usa `total_cash` del backend. Verificar con un cierre que tenga transferencia. |
| **v0.46.2 — reconexión del bridge**: saturación del backoff (exponente ≤ 20, tope 60 s, mínimo 1 ms) | **bridge** | **Bajo**, pero **corrige una falla silenciosa**: sin el fix, el bridge deja de reintentar y el POS muestra *“Sin conexión con Fusion Bridge”* para siempre. Ver §7.6 |
| **`text` no importado** en `api/dispatches.py` (import local dentro de otra función) | backend | **Bajo**, pero estaba **roto en producción**: `POST /api/pos/dispatches/complete-by-pump` devolvía **500** (`NameError`), así que el fallback “celular apagado / PAY_IN sin `orderId`” nunca funcionaba |
| **Fallback silencioso de tarifa en Key49**: `rate = 15.0 if not det.tax_rate` + `RATE_CODE_BY_PERCENT.get(pct, "2")` | backend | **Bajo en PAUTE** (tiene `tax_type_id = 1` en los 3 productos), **crítico si un producto quedara en IVA 0 %**: mandaba `rate_code 0` con `rate 15` y **el SRI rechazaba todas las facturas** (fue el incidente del 2026-12-07 en Naranjal). Ahora falla explícito en vez de inventar la tarifa |
| **`is_active` en el login** (`authenticate_user`) | backend | **Cambio de comportamiento**: un usuario desactivado **deja de poder entrar** al POS y al Admin. En PAUTE hay **2 usuarios inactivos** (`fcalle`, `aaraujo`) que **hoy sí pueden entrar** — avisar antes del deploy |
| **Rate limiting de login** por IP (`limit_req_zone`, 15 rpm + burst 5) | nginx | **Medio, y en PAUTE es manual**: su vhost **no** lo gestiona `estacion.sh` (`NGINX_MANAGED=false`). Ver **Paso 6c**. El Admin de PAUTE está **publicado en internet** |
| **v0.46.4 — el Admin se identifica por estación**: título de la pestaña y badge de color a partir de `company_info.city` | frontend (Admin) | **Bajo, y es el deploy que hay que hacer**: el Admin de PAUTE mostrará `Powerfin GAS · PAUTE — Admin` con badge azul. Requiere `company_info.city = 'PAUTE'` (hoy está bien). No toca el ticket ni la factura |
| **v0.46.5 — nombre de la estación en la apertura de turno**: `UserResponse.location_name` ya no es el literal `"NEOGAS"`; el login manda `commercial_name · city` | backend + frontend (POS) | **Bajo y visible**: en PAUTE la pantalla de apertura de turno pasa a decir `NEOGUAYAS · PAUTE` en vez de `NEOGAS`. Requiere `company_info.city` bien cargado. Si no hay fila de empresa, el POS muestra `—` (no inventa un nombre) |

**Sin cambios**: `admin/src/**`.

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

## Paso 4b — verificar los datos que **bloquean la facturación** (antes del deploy)

Estos dos chequeos no son del código: son datos que, si están mal, **el sistema no falla al
guardar pero el SRI rechaza las facturas** o la venta a crédito se bloquea. El 2026-12-07 en
Naranjal costaron **35 facturas rechazadas** (~$245) y varios despachos que hubo que corregir a
mano. Ambas queries deberían pasar **antes** de considerar la ventana cerrada.

```bash
sudo -u postgres psql -d powerfin_gas -P pager=off
```

```sql
-- 4b.1 Todos los productos deben tener IVA 15 % (tax_type_id = 1).
--      Si alguno está en 2 (IVA 0 %) el payload sale incoherente
--      (rate_code "0" con rate 15) y el SRI rechaza TODAS las facturas.
SELECT p.product_id, p.code, p.tax_type_id, t.code AS impuesto, t.rate
FROM products p LEFT JOIN tax_types t USING (tax_type_id)
ORDER BY p.product_id;
-- Esperado: tax_type_id = 1 (IVA_15, 0.1500) en todos los combustibles.

-- 4b.2 Todo contrato activo debe tener sus productos asignados.
--      Sin estas filas, validate_credit_dispatch lanza
--      "El producto no está asignado al contrato de crédito" y la venta
--      a crédito NO se puede autorizar.
SELECT c.contract_id, c.contract_code, c.contract_type, count(ccp.contract_product_id) AS productos
FROM credit_contracts c
LEFT JOIN credit_contract_products ccp USING (contract_id)
WHERE c.is_active
GROUP BY 1,2,3 ORDER BY 1;
-- Esperado: 3 productos por contrato activo.
```

Si 4b.1 sale con IVA 0 %, **corregirlo con las ventas del día cerradas** y recalcular los
detalles del día:

```sql
UPDATE products SET tax_type_id = 1 WHERE tax_type_id <> 1;

UPDATE dispatch_details d
SET tax_rate   = 0.15,
    subtotal   = round((d.quantity * d.unit_price) / 1.15, 2),
    tax_amount = round(d.quantity * d.unit_price, 2)
                 - round((d.quantity * d.unit_price) / 1.15, 2)
WHERE d.quantity > 0 AND (d.tax_rate IS NULL OR d.tax_rate = 0);

UPDATE dispatches dd SET subtotal = x.sub, tax_amount = x.tax
FROM (SELECT dispatch_id, sum(subtotal) AS sub, sum(tax_amount) AS tax
      FROM dispatch_details GROUP BY dispatch_id) x
WHERE dd.dispatch_id = x.dispatch_id AND dd.status IN ('COLLECTED','COMPLETED');
```

Después, reemitir las rechazadas: `sri_status='PENDING'`, `key49_invoice_id=NULL`,
`key49_access_key=NULL`, `access_key=NULL` sobre las `REJECTED` de ventas `COLLECTED`, y el loop de
retry las reenvía (Key49 **recicla** el documento rechazado con el mismo secuencial: no se pierden
números). Detalle completo en `docs/FORMAS_DE_PAGO.md` y en `NEXT_SESSION.md`.

## Paso 5 — respaldo de la base

```bash
sudo powerfin-gas backup-db          # queda en /home/app/backups/
ls -lh /home/app/backups | tail -3
```

## Paso 6 — desplegar backend + FusionBridge + frontend

> Fuera de horario de operación y **sin despachos en curso** (el bridge se reinicia). El backend
> tarda unos segundos, el POS se recompila (~1 min) y el bridge pierde el TCP con el Synergy por
> ~10 s.

```bash
# en desarrollo
./scripts/estacion.sh paute deploy backend fusion frontend
```

Qué hace, en orden: `rsync` al pre-deploy (`/home/app/powerfin-deploy/`) → `sudo powerfin-gas
 deploy-backend` (copia `app/`, `alembic/`, `alembic.ini`, **corre `alembic upgrade head`** y
reinicia `pos-backend`) → `deploy-fusion` (el JAR ya compilado acá) → `deploy-frontend` (copia
`src/` + `vite.config.ts`, `npm run build`, reinicia `pos-frontend`).

Equivalente manual (si no hay llave SSH): `./scripts/deploy-to-server.sh backend`, `... bridge` y
`... frontend` desde una terminal con contraseña, y luego en el servidor `sudo powerfin-gas
deploy-backend` / `deploy-fusion` / `deploy-frontend`.

> ⚠️ **No** usar `deploy` sin argumentos: despliega también el Admin, que no cambió.

## Paso 6b — formas de pago (**después del deploy, obligatorio**)

La migración `c9d0e1f2a3b4` ya dejó `is_counter_payment = false` y el `credit_contract_type`
correcto en los dos métodos de crédito, pero **en PAUTE ambos están `is_active = false`**.
Consecuencia si se deja así: el POS nuevo resuelve el método de crédito **solo** por los métodos
activos → no encuentra ninguno → **bloquea el despacho a crédito** con un mensaje visible.

```bash
sudo -u postgres psql -d powerfin_gas <<'SQL'
UPDATE payment_methods
   SET is_active = true, is_counter_payment = false,
       credit_contract_type = 'NO_INDEFINIDO'
 WHERE code = 'CREDITPU';

UPDATE payment_methods
   SET is_active = true, is_counter_payment = false,
       credit_contract_type = 'INDEFINIDO'
 WHERE code = 'CREDITPR';

SELECT payment_method_id, code, name, is_active, is_counter_payment, credit_contract_type
FROM payment_methods ORDER BY payment_method_id;
SQL
```

Resultado esperado: `CREDITPU` y `CREDITPR` **activos** con `is_counter_payment = f`; los demás
sin `credit_contract_type`. Detalle del modelo en **`docs/FORMAS_DE_PAGO.md`**.

> Orden importa: **primero** el deploy (que migra) y **después** este `UPDATE`. Si se activan
> antes, el POS viejo (v0.40.10) volvería a mostrar el botón manual y a grabar el crédito como
> tarjeta, que es justo lo que se está corrigiendo.

## Paso 6c — rate limiting del login (**manual en PAUTE**)

`scripts/estacion.sh paute nginx` **no** aplica esto: la ficha de PAUTE tiene
`NGINX_MANAGED=false` y su vhost no se genera desde el script. Hay que hacerlo a mano. Sin esto,
`/api/admin/auth/login` acepta intentos **sin límite** desde internet (el Admin está publicado en
`neoguayas-paute.apx5.com`), y un PIN de 4 dígitos se puede recorrer por fuerza bruta.

```bash
# 1) La zona vive en el contexto `http` (conf.d), no dentro del vhost.
sudo tee /etc/nginx/conf.d/powerfin-auth-ratelimit.conf >/dev/null <<'CONF'
# 15 intentos por minuto por IP, con ráfaga de 5. Ajustar si hay mucha gente
# detrás del mismo NAT.
limit_req_zone $binary_remote_addr zone=powerfin_auth:10m rate=15r/m;
limit_req_status 429;
CONF

# 2) En CADA server block que exponga el login (443 del POS y el puerto del Admin,
#    que en PAUTE es el mismo 443 porque el Admin se publica en la raíz del dominio):
#      location = /api/admin/auth/login { limit_req zone=powerfin_auth burst=5 nodelay; ... }
#      location = /api/pos/auth/login   { limit_req zone=powerfin_auth burst=5 nodelay; ... }
#    El `location =` (match exacto) tiene prioridad sobre `location /api/`.

sudo nginx -t && sudo systemctl reload nginx
```

> **Mejor aún**: restringir el Admin a la LAN + Tailscale como en Naranjal
> (`allow 192.168.0.0/24; deny all;`) y sacarlo del túnel público. Con 4 cuentas `ADMIN`
> (role 1) expuestas, la contraseña es la única defensa.

Resultado esperado: el intento 16 en un minuto devuelve **429**; el login legítimo sigue entrando
(el POS abre turno una vez por cajero).

## Paso 7 — verificar (todo debe pasar antes de cerrar la ventana)

```bash
# 7.1 servicios + health
powerfin-gas status                      # 4 🟢 y :8080/:8090/:5173/:5174 → 200

# 7.2 el esquema quedó al día (deben estar las DOS migraciones)
cd /opt/powerfin/pos/backend && venv/bin/alembic current     # c9d0e1f2a3b4 (head)
#   SELECT character_maximum_length FROM information_schema.columns
#   WHERE table_name='persons' AND column_name='id_number';      -- 20
#   SELECT column_name FROM information_schema.columns
#   WHERE table_name='payment_methods' AND column_name IN
#         ('is_counter_payment','credit_contract_type');         -- 2 filas

# 7.3 sin errores en el arranque
sudo journalctl -u pos-backend --since "-10 min" | grep -icE "traceback|ProgrammingError"   # 0

# 7.4 el bridge SÍ se reinició en esta ventana y quedó sano
systemctl show -p ActiveEnterTimestamp --value fusion-bridge   # dentro de la ventana
curl -s -m 5 http://127.0.0.1:8090/health | head -c 120

# 7.5 formas de pago
sudo -u postgres psql -d powerfin_gas -c "SELECT code, is_active, is_counter_payment, credit_contract_type FROM payment_methods ORDER BY payment_method_id;"

# 7.6 el fix de reconexión del bridge quedó (v0.46.2)
#     El síntoma viejo era: /health DEGRADED, el Synergy responde al TCP y en el log
#     NO hay intentos nuevos de conexión. Con el fix, el backoff satura en 60 s y
#     nunca genera un delay negativo.
sudo journalctl -u fusion-bridge --since "-10 min" | grep -c "Cannot schedule a timer"   # 0
curl -s -m 5 http://127.0.0.1:8090/health    # status UP + fusionConnected true

# 7.7 el rate limiting quedó activo (Paso 6c)
for i in $(seq 1 20); do curl -s -o /dev/null -w "%{http_code} " -X POST \
  https://neoguayas-paute.apx5.com/api/admin/auth/login \
  -H 'Content-Type: application/json' -d '{"username":"__x__","password":"x"}'; done; echo
# Esperado: varios 401 y al final 429. Si todos son 401, el limite NO esta aplicado.
```

**7.8 usuarios desactivados**: con el fix de `is_active`, `fcalle` y `aaraujo` **ya no pueden
entrar**. Si alguno debe volver a operar, reactivarlo en Admin → Usuarios (no alcanza con
revertir el deploy: el fix es de código).

Pruebas funcionales, en este orden:

1. **Consulta de identidad**: cédula **nueva** → trae nombre y dirección (`source:"identity_api"`);
   una **ya registrada** → `source:"database"`; una **inexistente** → 422 “no existe en el registro”.
2. **Pantalla de cobro**: al cobrar una venta normal **no** debe aparecer *CRÉDITO SERCOP* ni
   *CRÉDITO DIRECTO* entre los botones. Deben estar efectivo, tarjeta y los demás activos.
3. **Venta a crédito** (contrato `NO_INDEFINIDO`): buscar la placa → el POS pide aceptar el crédito
   → la pantalla dice *“Despacho Sector Público”* → cobrar. En la BD el pago debe quedar con
   `payment_method_id` de `CREDITPU`, y `credit_status = PENDING_BULK_INVOICE`.
4. **Venta a crédito directo** (contrato `INDEFINIDO`, si aplica): la pantalla debe decir
   *“Despacho a Crédito Directo”* y grabar `CREDITPR`.
5. **Una venta real completa** en efectivo (autorizar → despachar → cobrar → ticket). Es lo único
   que prueba el camino que factura y la caja.
6. **Exactitud fiscal**: cobrar en efectivo y verificar que entra al **Resumen de Turno**
   (el incidente que se cierra aquí era una venta en efectivo grabada como crédito → caja corta).
7. **Resumen de Turno con saldo ≤ 0** (el bug de `-0.0`): debe abrir y formatear el saldo negativo.
8. **Reimprimir el cierre de un turno `CLOSED`** desde Historial (no debe dar error) y **reimprimir
   un ticket de combustible**: debe salir con el interlineado nuevo (`ESC 2`), la línea
   `DESPACHO:` y el `CAJERO:` completo.
9. Recargar la **PWA** en los terminales de despacho (el frontend cambió). Si el POS se sirve desde
   otra máquina distinta del servidor, actualizarla también: `deploy frontend` solo toca el host
   donde corre `powerfin-gas`.
10. **Apertura de turno (v0.46.5)**: entrar al POS con un usuario y abrir turno → la fila
    **Estación** debe decir **`NEOGUAYAS · PAUTE`**. Si sigue diciendo `NEOGAS`, el backend viejo
    sigue en memoria (`systemctl restart pos-backend`) o la app no recargó.
11. **Admin (v0.46.4)**: abrir el panel → la pestaña debe decir **`Powerfin GAS · PAUTE — Admin`** y
    el logo debe llevar el badge **azul cielo** con `PAUTE`. Recargar forzado (`Ctrl+Shift+R`).

## Paso 8 — rollback

```bash
# en desarrollo: volver a la versión anterior de los componentes desplegados
# (v0.40.10 trae back a los tres: backend, POS y bridge)
git checkout v0.40.10
./scripts/estacion.sh paute deploy backend fusion frontend
git checkout main
```

- **El esquema NO se revierte.** Los dos cambios son compatibles con el código viejo:
  `persons.id_number` en `varchar(20)` y las dos columnas nuevas de `payment_methods` (el código
  de `v0.40.10` las ignora, simplemente no las lee). No hacer `alembic downgrade` en producción.
- Las filas `datago_*` **se quedan**: el código viejo las ignora.
- **Si se vuelve a `v0.40.10`, desactivar los métodos de crédito** para restaurar el
  comportamiento anterior (el POS viejo no conoce `is_counter_payment`, así que volverían a
  aparecer como botón manual):

```sql
UPDATE payment_methods SET is_active = false WHERE code IN ('CREDITPU', 'CREDITPR');
```

- Si después se vuelve a subir a `v0.46.3`: `alembic upgrade head` no hace nada (idempotente) y
  hay que repetir el `UPDATE` de activación del Paso 6b.

## Pendientes de PAUTE que **no** bloquean esta actualización

| Tema | Por qué importa | Qué hacer |
|---|---|---|
| **CORS del bridge** | Hoy funciona porque el POS se abre en `http://192.168.1.10:5173`, origen que está en la lista hardcodeada. El día que se sirva por **HTTPS/dominio** aparece el mismo *“Authorization failed”* que tuvo Naranjal. | Agregar `Environment="QUARKUS_HTTP_CORS_ORIGINS=..."` al unit de `fusion-bridge` (ver `INSTALL.md` §7.4) y reiniciar el bridge. |
| **Ficha incompleta** | `docs/estaciones/neoguayas-paute/ESTACION.env` tiene `NGINX_MANAGED=false`, `SUPPORT_IPS` vacío y `SYS_CONFIG` vacío. Mientras siga así, **el rate limiting del login hay que aplicarlo a mano** (Paso 6c). | Relevar el vhost real y las IPs de soporte, completar la ficha y correr `./scripts/estacion.sh paute check`. Recién entonces `estacion.sh paute nginx` / `db` son seguros. |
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
