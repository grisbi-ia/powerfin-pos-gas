# NEOGUAYAS NARANJAL — bitácora

Registro cronológico de lo ejecutado en campo. Lo más reciente arriba.
Cada entrada dice **qué se hizo**, **cómo se verificó** y **qué quedó pendiente**.

---

## 2026-12-16 — deploy `v0.46.13` (solo fusion-bridge) + llave SSH `NEOGUAYAS_NARANJAL`

- **Llave SSH**: se creó `~/.ssh/NEOGUAYAS_NARANJAL` (`powerfin-neoguayas-naranjal-deploy`) +
  alias `neoguayas-naranjal` en `~/.ssh/config`; instalada con `ssh-copy-id`. Verificado con
  `BatchMode=yes` y `estacion.sh naranjal check --host remote`.
- **Pre-chequeo**: 0 despachos en curso (`AUTHORIZED`/`COMPLETED`), 6 surtidores `IDLE`,
  `fusionConnected:true`, último despacho 19:21:12 (COLLECTED), turno #55 abierto. Sin archivo
  `/var/lib/powerfin/pos/receipt-template.txt` (usaba plantilla embebida).
- **Deploy**: archivos subidos a `/home/app/powerfin-deploy/fusion` y aplicados con
  `sudo powerfin-gas deploy-fusion` a las 22:05:58 (solo fusion-bridge; backend/frontend/admin sin
  cambios). Arranque en 0,535 s; reconexión TCP al Synergy `192.168.0.20:3011` OK.
- **Verificación**: `fusion-bridge` y `pos-backend` activos · `/health` UP con
  `fusionConnected:true` · 6 surtidores `IDLE` · `GET /api/print/template` con **0** ocurrencias de
  `BOLD` · `journalctl` sin errores (`Using default receipt template`) · `md5sum` de
  `quarkus-run.jar` y `app/fusion-bridge-0.1.0-SNAPSHOT.jar` idéntico servidor == local.
- **Efecto**: todos los tickets (despacho, caja, cierre de turno y prueba) se imprimen en peso
  normal, sin `ESC E 1` ni `ESC !` con negrita; `===` ya no activa negrita. Ambas estaciones
  (PAUTE y NARANJAL) quedan en `v0.46.13`.

---

## 2026-12-15 — Deploy v0.46.10 → v0.46.11 (fix del ticket de cierre)

**Qué se desplegó** (backend + frontend; `admin` y `fusion` **no** se tocaron, así que el bridge no
se reinició y el TCP con el Wayne siguió vivo):

| Versión | Cambio |
|---|---|
| v0.46.11 | Ticket de cierre de turno: imprime **USUARIO** (`CloseShiftResponse.cashier_name` nuevo), **APERTURA** y **CIERRE** desde `opened_at`/`closed_at` (antes `USUARIO:` y `APERTURA:` salían vacíos y `FECHA`/`HORA` era el momento de imprimir). Horas en `America/Guayaquil`. Cierre y reimpresión arman el payload con **un solo builder** (`shift-close-ticket.ts`); se va el ISO crudo y el `SOBRANTE: $ 0` de la reimpresión. |

**Comando**: `./scripts/estacion.sh naranjal deploy backend frontend --host remote --yes` → **33 s**
(corte ~1 s backend + ~3 s POS). Alembic no-op (head `c9d0e1f2a3b4` = BD).

**Verificación**: `systemctl is-active` OK · `/health` ok · `openapi.json` y bundle del POS con
`cashier_name` · `journalctl -u pos-backend` 0 tracebacks + los 3 loops · `md5sum` servidor == local
en los 5 archivos del fix · proxy del POS → backend responde (401 sin token).

**Pendiente**: `git push` (hecho el 2026-12-15 en el mismo día: `d37af10` + tags `v0.46.10`/`v0.46.11`).

---

## 2026-12-11 — Forma de pago corregida: factura 002-201-000000133 ($178,00)

**Qué se hizo**: el cliente pagó por **transferencia** (ref. `63554178`) y el despachador cobró como
EFECTIVO. Despacho `#2149` (`OV-20261211171519-514`, turno **33**, abierto) → `dispatch_payments
#2116`: `payment_method_id 1 → 10` (`47505445 TRANSFERENCIA`, SRI 20) y `reference_code =
63554178`. Herramienta: `scripts/fix_payment_method.py` (antes `corregir_forma_pago.py`).
Respaldo: `~/.powerfin_backups/forma_pago_dispatch2149_20261211_183454.csv`.

**Efecto verificado**: transferencias del turno 33 **$325 → $503** (225 + 100 + 178) y efectivo
esperado **$461,99 → $283,99** (evitó un faltante de $178 al cierre). El turno seguía `OPEN`.

**Nota**: la primera ejecución fue solo dry-run y el cambio quedó sin aplicar hasta que el usuario
reclamó por el total de transferencias — de ahí sale `scripts/fix_payment_method.py`.

**Desfase fiscal aceptado**: la factura ya estaba `AUTHORIZED` en el SRI con `<formaPago>01</formaPago>`;
no se reemite ni se abre NC (mismo criterio del 2026-12-10 con `002-201-000000078` y `...081`).

---

## 2026-12-02 — Deploy v0.43.0 → v0.45.5 y ajustes de impresión

**Qué se desplegó** (backend + frontend + fusion, cada uno verificado con `powerfin-gas status` y
`/health`, bridge reconectado a `192.168.0.20`):

| Versión | Cambio |
|---|---|
| v0.43.0 | Clientes del exterior `PAS` (SRI 06) / `EXT` (SRI 08) — sin validación ni consulta externa. Migración `persons.id_number` 13→20 (head `b7c8d9e0f1a2`). |
| v0.44.0 | Colores fijos por producto en las tarjetas del POS. |
| v0.44.1 | Admin accesible por dominio (hosts de Vite por estación). |
| v0.45.0 | Crédito público: forma de pago por **código** (`CREDITPU`) y `DESPACHO: <order_id>` en el ticket. |
| v0.45.1 | Ticket de crédito público: “SE FACTURA EN EL CONSOLIDADO DEL CONTRATO” en vez de las líneas del SRI. |
| v0.45.2–v0.45.3 | Interlineado legible: `ESC 3 n` **lo ignora** esta impresora; se usa `ESC 2` (default del equipo). |
| v0.45.4 | Sin línea en blanco antes de las separadoras ni puntos de relleno en el bloque de firma. |
| v0.45.5 | `CAJERO` en reimpresiones + 3 líneas de espacio para la firma (`[FEED 3]` = `ESC d 3`). |

**Datos ajustados en la base**

- `payment_methods`: se **activó `CREDITPU`** (CREDITO SERCOP). `CREDITPR` (CREDITO DIRECTO) sigue
  inactivo. Sin esto el POS no veía ningún método de crédito y grababa/imprimía “TARJETA
  CREDITO/DEBITO” en las ventas a contrato público.
- `users`: se activaron `admin` (1), `desp1` (2) y `desp2` (3) para pruebas.
- Los despachos de prueba de la placa `ABC123` (ids 14, 16, 18) se eliminan por decisión del usuario.

**Cómo se diagnosticó el interlineado** (reutilizable): hoja de calibración de **bytes crudos** al
puerto 9100 con 5 bloques etiquetados (`ESC 3 0`, `ESC 3 24`, `ESC 3 30`, `ESC 2`, Font A). Resultado:
la RPT004 **ignora `ESC 3 n`** (los tres bloques salieron idénticos) y **obedece `ESC 2`**.

**Verificación de despliegues sin gastar papel**: `POST /api/print` con `"preview": true` devuelve el
texto renderizado (con los bytes de control) y **no requiere `printerIp`**.

---

## 2026-12-02 — Admin bloqueado por Vite: `Blocked request. This host is not allowed`

**Síntoma**: `https://neoguayas-naranjal.apx5.com:8443` (Admin) devolvía el texto de Vite
*Blocked request. This host ("neoguayas-naranjal.apx5.com") is not allowed. To allow this host, add
it to `server.allowedHosts` in vite.config.js.* El POS sí abría porque se usa por **IP**
(`https://192.168.0.25`), y Vite siempre permite localhost e IPs.

**Causa**: `admin/vite.config.ts` tenía la lista **hardcodeada con los hosts de PAUTE**
(`neoguayas-paute.apx5.com`, `192.168.1.25`, …). El dominio de Naranjal no estaba. Vite ≥5.4.12
aplica esa lista para evitar DNS rebinding.

**Arreglo (v0.44.1, en el repo)**: la lista se arma con los valores de PAUTE como respaldo **+
`VITE_ALLOWED_HOSTS`** (coma-separada). El POS hace lo mismo. Nueva acción
`scripts/estacion.sh <estacion> hosts` que escribe el drop-in
`/etc/systemd/system/{pos,admin}-frontend.service.d/allowed-hosts.conf` a partir de la ficha
(`PUBLIC_HOST` + `SERVER_LAN`), recarga systemd y reinicia ambos servicios. Ya no se edita un
archivo del repo en el servidor.

**Deploy**: `deploy admin frontend` + `estacion.sh neoguayas-naranjal hosts`. El script de deploy
ahora copia `vite.config.ts` / `svelte.config.js` del POS a la **raíz** del proyecto (antes no los
enviaba).

**Verificado** (desde un equipo de la LAN):
`https://neoguayas-naranjal.apx5.com:8443` → **200** (`<title>Powerfin GAS - Admin</title>`),
`https://neoguayas-naranjal.apx5.com` → **200**, sin “Blocked request”. Por IP sigue funcionando.

**Bug de paso**: `apply_file` del script no verificaba el `tee`; al no existir el directorio del
drop-in, `tee` fallaba y el script igual decía “aplicado”. Ahora aborta con mensaje, y `action_hosts`
hace `mkdir -p` antes de escribir.

**Nota para el túnel**: el vhost tiene `allow 192.168.0.0/24; deny all;`. Cuando se publique por
Cloudflare Tunnel, las peticiones de `cloudflared` llegan desde `127.0.0.1` y serían **403**: habrá
que agregar `allow 127.0.0.1;` (o el rango del túnel) a ese vhost.

---

## 2026-12-01 — “Resumen de Turno” roto con saldo CERO (`-0.0` como string)

**Síntoma**: `mrobles` entregó todo su efectivo a un compañero y quedó en cero; al abrir el
**Resumen del Turno** la pantalla se rompía y no dejaba avanzar. El ticket de cierre (impreso tras
recargar) salía con **`-0.00`**.

**Causa (una sola, para los dos síntomas)**: el resumen se calcula con **floats**; cuando el saldo
real es 0 la resta deja `-2.7e-17` y `round(..., 2)` lo convierte en **`-0.0`**. Pydantic serializa
el Decimal como texto, y el middleware que convierte esos textos a números **no aceptaba el signo
menos** (`r'"(?:0|[1-9]\d*)(?:\.\d+)"'`). Resultado:

```
"current_balance": "-0.0"      ← STRING
```

El POS hace `v.toFixed(2)` sobre ese valor → `TypeError` → Svelte rompe la vista. Y como un número
en JS nunca imprime `-0.00` (`(-0.0).toFixed(2)` = `"0.00"`, `JSON.stringify(-0.0)` = `0`), el
`-0.00` del ticket solo podía venir de ese **string**.

**Corregido** (3 capas)

| Capa | Cambio |
|---|---|
| `app/main.py` | regex → `r'"-?(?:0|[1-9]\d*)(?:\.\d+)"'` (los negativos también se convierten) |
| `app/api/cash.py` | nuevo `app/services/money.py`: redondea a centavos y **normaliza `-0.0` → `0.0`** (mismo redondeo que antes, solo quita el signo del cero) |
| POS `cash/summary` | `fmt()` con `Number(...)` defensivo: un string nunca más rompe la página |

**Verificado**

- Antes: `"current_balance": "-0.0"` (string) · Después en el servidor: `0.0` (float), **cero strings numéricos** en el JSON.
- 3 tests nuevos de API; se comprobó que **fallan** con el código anterior (`'-25.50'` llegaba como string) y pasan con el arreglo. También se corrigió de paso `running_balance` de los movimientos de caja, que tenía el mismo defecto.
- Subconjunto afectado: **102 tests** en verde · `svelte-check` 0 errores.

> **PAUTE**: recibe este mismo arreglo con el próximo deploy del backend (ver `docs/ACTUALIZACION.md`).
> No se tocó el flujo de cierre de turno (`shifts.py`): no había evidencia de que estuviera mal y
> no se arriesga ese camino sin necesidad.

---

## 2026-12-01 — Configuración de estación centralizada: `ESTACION.env` + `scripts/estacion.sh`

**Problema**: configurar una estación obligaba a editar a mano **cinco** sitios: el unit de
systemd (IP del Fusion y CORS), el vhost de nginx, las reglas de `ufw`, las filas de
`system_config` y **clonar `deploy-to-server.sh`** en un script nuevo. Los dos scripts de deploy
diferían en ~50 líneas una vez normalizadas IPs y nombres: duplicación pura.

**Solución aplicada (v0.42.0)**

- **`docs/estaciones/<est>/ESTACION.env`** → única fuente de verdad técnica de la estación
  (LAN, IPs, Synergy, dominio, puertos, IPs de soporte, `system_config` no secreto).
  Secretos **nunca** ahí: se pasan por entorno (`DATAGO_API_KEY`, `KEY49_API_KEY`).
- **`scripts/estacion.sh <est> <accion>`** con `check · firewall · bridge · nginx · db · deploy · all`,
  idempotente, con `--dry-run`, `--host lan|remote` y `diff` antes de escribir.
  Si `nginx -t` falla, **restaura el respaldo automáticamente**.
  Si la ficha tiene `PENDIENTE`, **aborta y dice qué falta**.
- `deploy-to-naranjal.sh` → envoltorio deprecado (una línea) que llama a `estacion.sh`.

**Corrido en Naranjal** (todo verificado, segunda corrida = “sin cambios”)

| Acción | Resultado |
|---|---|
| `check` | SSH OK · backend 200 · bridge 200 |
| `firewall` | mismas reglas (+ `5174` para `.130`, ahora derivado de la ficha) |
| `bridge` | unit regenerado · `fusionConnected: true` |
| `nginx` | vhost regenerado desde la ficha · `nginx -t` OK · POS/Admin 200 |
| `deploy backend` | desplegado y `health 200` |
| CORS | `POST authorize` con `Origin` del POS → **200** |

**Lo que queda para la próxima estación**: copiar `_PLANTILLA`, completar `ESTACION.env` con datos
medidos y correr `./scripts/estacion.sh <est> all`. Ni un archivo de código.

---

## 2026-12-01 — “Authorization failed” al vender: CORS del bridge sin el origen de Naranjal

**Síntoma**: la búsqueda de clientes ya funcionaba, pero **autorizar la venta** fallaba con
*“Authorization failed”*. En el backend no había ni un error.

**Dónde estaba** (nginx `access.log`):

```
192.168.0.125 POST /bridge/api/dispatch/authorize → 403 (0 bytes)
```

Y al reproducirlo con el `Origin` del navegador:

```
HTTP/1.1 403 CORS Rejected - Invalid origin
```

**Causa**: `fusion-bridge/src/main/resources/application.properties` tiene los orígenes CORS
**hardcodeados** y solo lista los de PAUTE (`http://192.168.1.10:5173`, `.100:5173`, localhost…).
`https://192.168.0.25` **no estaba**.

Por qué se comporta así:
- Los **GET** funcionan (el navegador no manda `Origin` en peticiones del mismo origen).
- Los **POST sí** mandan `Origin` siempre → Quarkus los rechaza con 403 y **cuerpo vacío**.
- Ir por nginx en el mismo dominio **no evita CORS** (el comentario de `bridge.ts` que decía lo
  contrario era falso).
- En PAUTE no se nota porque allí el POS se abre directo en `http://192.168.1.10:5173`, origen que
  **sí** está en la lista.

**Corregido en el servidor** (sin recompilar el JAR), agregando al unit:

```
Environment="QUARKUS_HTTP_CORS_ORIGINS=https://192.168.0.25,https://neoguayas-naranjal.apx5.com,http://192.168.0.25,http://192.168.0.25:5173,http://192.168.0.25:5174,http://127.0.0.1:5173"
```

Respaldo del unit: `/root/fusion-bridge.service.bak.*`.

**Verificado**

| Origen enviado | Resultado |
|---|---|
| `https://192.168.0.25` (el del POS) | **200** (antes 403) |
| `https://neoguayas-naranjal.apx5.com` | **200** (listo para el túnel) |
| `https://sitio-ajeno.example` | **403** (sigue protegido) |

**Documentado**: `docs/INSTALL.md` §7.4 — `QUARKUS_HTTP_CORS_ORIGINS` pasa a ser **obligatorio por
estación** en el unit, con el `curl` de verificación. El `application.properties` del repo conserva
la lista vieja (no se tocó para no recompilar el JAR de PAUTE).

---

## 2026-12-01 — `pgcrypto` faltaba: el script de alta de usuarios del ERP no podía correr

**Síntoma**: el mismo script de alta de usuarios que se usa en PAUTE falla en Naranjal con
`function crypt(text, text) does not exist`.

**Causa (medida)**: en `powerfin_gas` de esta estación solo estaba `plpgsql`; **`pgcrypto` nunca se
creó**. En PAUTE sí está (`pgcrypto 1.3`) — por eso allá (`crypt('pin', gen_salt('bf'))`) funciona
desde el primer día. Los archivos de la extensión **sí** estaban el servidor
(`/usr/share/postgresql/17/extension/pgcrypto.control`), solo faltaba crearla.

```
powerfin_gas  (antes)  →  pgcrypto  ausente
powerfin_gas_test (antes) →  pgcrypto  ausente
PAUTE powerfin_gas     →  pgcrypto 1.3 ✔
```

**Corregido** en `powerfin_gas` **y** `powerfin_gas_test`:

```sql
CREATE EXTENSION IF NOT EXISTS pgcrypto;
```

**Verificado de punta a punta** (no solo que la función exista): se creó un usuario con el script
tal cual se usa en PAUTE, entró por `/api/pos/auth/login` con **HTTP 200** y token válido, y el
usuario de prueba se borró después.

| Prueba | Resultado |
|---|---|
| `SELECT crypt('1234', gen_salt('bf'))` | `$2a$06$…` (bcrypt, 60 caracteres) |
| Login del usuario creado por SQL | **200** — passlib/bcrypt acepta `$2a$` igual que `$2b$` |

**Mejora al script (recomendada)**: una sola sentencia, sin el `INSERT` con PIN en claro seguido del
`UPDATE`. Si el `UPDATE` no corre, el usuario queda con el PIN **en texto plano** y el login falla
en silencio; en PAUTE quedaron así `fcalle` y `aaraujo` (ambas inactivas). Forma correcta en
`docs/INSTALL.md` §6.4.

> Nota: la extensión **no** la crea Alembic (las migraciones corren como el usuario de la app, que
> no es superusuario). Queda documentada como paso de instalación (§3 de `INSTALL.md`).

---

## 2026-12-01 — Celulares de facturación: apuntaban al puerto `5173` (dev), no a HTTPS

**Síntoma**: desde los celulares de facturación “no carga” la página.

**Causa (medida en el servidor, no supuesta)**: los equipos tienen guardado el marcador viejo
**`http://192.168.0.25:5173`** — el puerto del *dev server* de vite, que nunca se abrió a la LAN.

```
dmesg → UFW BLOCK:
  33 × 192.168.0.112 → DPT 5173     (celular, MAC aleatoria 7e:29:…)
   1 × 192.168.0.157 → DPT 5173
```

`access.log` de nginx **no tiene ni una petición** de `.112` ni de `.157`: no llegaban a nginx, el
paquete moría en `ufw`. No era la app ni el backend.

**Cambio aplicado**

- `80/tcp` desde `192.168.0.0/24` + bloque nginx **HTTP → HTTPS**
  (`/etc/nginx/snippets/powerfin-pos-http-redirect.conf`, incluido desde `powerfin-pos`):
  escribir la IP pelada en la barra del celular (que entra por `http://`) ahora redirige a HTTPS
  en vez de fallar. Respaldo previo del vhost: `/root/powerfin-pos.nginx.bak.*`.
- `scripts/ufw-naranjal.sh` ahora gestiona también el `80` (y su convergencia).
- **`5173` sigue cerrado a la LAN a propósito**: es el dev server en **HTTP plano** — el PIN viaja
  sin cifrar y además no es contexto seguro (sin service worker, sin PWA instalable).

**URL correcta para los equipos de la estación**: **`https://192.168.0.25`**

⚠️ El certificado es **autofirmado** (SAN `IP 192.168.0.25` + `neoguayas-naranjal.apx5.com`,
TLS 1.2/1.3, válido hasta 2036). En el celular hay que aceptarlo **una vez**:
*“Avanzado” → “Continuar a 192.168.0.25 (no seguro)”*. Consecuencia: **Chrome no ofrecerá instalar
la PWA**. Para que no haya advertencia (y la PWA sí se pueda instalar) hay dos caminos, pendientes:
**Cloudflare Tunnel + dominio** (como PAUTE) o una **CA local** instalada en cada celular.

---

## 2026-12-01 — Frontend inaccesible: era `ufw`, y el perímetro pasó a la LAN

**Síntoma**: servidor recién encendido, servicios arriba, pero el POS y el Admin **no abrían**
desde la laptop de desarrollo.

**Causa (medida)**: `ufw` permitía `443`/`8443` **solo** desde `.130` y `.143`; la laptop amaneció
con **`192.168.0.138`** (lease DHCP) → paquetes descartados antes de llegar a nginx. El `ping` y el
`22` sí pasaban, que es lo que hacía parecer que el problema era el servidor.

| Prueba desde `.138` | Antes | Después |
|---|---|---|
| `ping 192.168.0.25` | OK | OK |
| `443` · `8443` · `5173` · `5174` · `8090` | filtrados | abiertos |
| `https://192.168.0.25/` | sin conexión | **200** |
| `https://192.168.0.25:8443/` | sin conexión | **200** |
| login POS `desp1` | — | **200** (token, `DISPATCHER`, `NEOGAS`) |

**El servidor estaba sano**: `pos-backend` `/health` 200, `fusion-bridge` 200 con
`fusionConnected: true` → `192.168.0.20`, POS/Admin 200 desde el propio servidor, `postgresql@17-main`
activo (0 despachos, 0 turnos), watchdog habilitado.

**Cambio aplicado — el perímetro es la LAN, no la IP**

- `443` y `8443` → `192.168.0.0/24` (UI de producción vía nginx). Se **borraron** las 6 reglas por
  IP (`.130`, `.143`, `.138`) de esos dos puertos: eran la causa del fallo y quedaban redundantes.
- `5173` · `5174` · `8090` siguen **por IP de soporte** (`.130`, `.143`, `.138`): son debug y el
  `8090` no tiene token.
- `22` sin cambios.
- Script reproducible e idempotente: **`scripts/ufw-naranjal.sh`** → instalado en
  `/opt/powerfin/bin/ufw-naranjal.sh`. Reinstalar el servidor ya no exige repetir el diagnóstico.
- Respaldo previo: `/root/ufw_user*.rules.bak.20261201-120704`.

**Por qué así**: `nginx` ya tenía `allow 192.168.0.0/24; deny all;`. `ufw` decide *quién llega a
nginx* y nginx decide el resto; dos decisiones distintas, cada una en una sola capa.

**Hallazgos laterales (no bloquean, registrados en `RED_Y_ACCESOS.md`)**

1. La tailnet **no** es filtrada por `ufw` (`ts-input` es la regla 1 de `INPUT`); quien la corta es
   **nginx** → desde `100.100.51.22` todo da **403**. Sigue pendiente definir ACLs / túnel.
2. `cloudflared` llegaría desde `127.0.0.1` → también **403** con el `allow` actual. Hay que
   ajustarlo el día del túnel.
3. El **POS rechaza el dominio**: `Host: neoguayas-naranjal.apx5.com` → *“Blocked request. This
   host is not allowed”* (vite). Al `pos/` le falta `allowedHosts` (el `admin/` sí lo tiene).
4. **DHCP sin reserva** para los equipos de desarrollo: la laptop cambió `.130` → `.138` en ~24 h.
   Conviene reservar IP en el router; con el modelo de subred ya no rompe el acceso, pero sí
   rompe los puertos de debug.
5. **Surtidores: 6/6 en `CLOSED`** — sigue el pendiente del 2026-11-30 (energía/cable de los
   armarios `COM40/41/42`). El bridge está suscrito; al energizarlos deberían pasar a `IDLE`.

---

## 2026-11-30 — Servidor completo: backend, bridge, frontends, HTTPS y watchdog

**Servidor nuevo** en `192.168.0.25` (Debian 13, kernel 6.12, 16 GB RAM, 221 GB disco),
usuario de servicios `app` con `sudo` sin contraseña.

**Stack instalado y verificado** (todo con `User=app`, unidades habilitadas al boot):

| Componente | Verificación |
|---|---|
| PostgreSQL 17.12 | 30 tablas, `alembic_version = a1b2c3d4e5f6` (head), seed de Naranjal aplicado |
| POS Backend `:8080` (127.0.0.1) | login `admin` → token; `/api/pos/config` y `/api/pos/prices` correctos |
| FusionBridge `:8090` | `Connected to Wayne Fusion OK` → `192.168.0.20:3011`; `fusionConnected: true` |
| POS `:5173` · Admin `:5174` | HTTP 200; `allowedHosts` del Admin ya incluye la IP y el dominio |
| nginx | POS en `https://192.168.0.25/`, Admin en `:8443`, `/api/` y `/bridge/` proxeados; SSE verificado (`event:INIT`, `PING`) |
| Watchdog | timer cada 60 s; `503` se interpreta como *bridge vivo sin Fusion*, no como cuelgue |
| `ufw` | activo; `5173`/`8090` solo desde `.130` y `.143`; `5174` solo desde `.143`; `443`/`8443` idem |

**Datos**: 3 surtidores, 10 pistolas, precios `SUPER 5.489` · `ECO_PAIS 3.124` · `DIESEL 3.063`,
usuarios `admin` (ADMIN) + `desp1`/`desp2` (DISPATCHER), SRI en pruebas (`sri_environment=1`,
Key49 deshabilitado).

**Pendiente / bloqueado**

1. **Los 6 surtidores reportan `CLOSED`** (no `IDLE`). El bridge recibe estados (`connected: true`,
   `hoseCount` 1,1,2,2,2,2 = 10 pistolas), así que es **campo**: energía de los 3 armarios o los
   ramales `COM40`/`COM41`/`COM42`.
2. Impresoras de isla: `dispensers.printer_ip` vacío.
3. `ufw` **no filtra la tailnet**: Tailscale inserta `ts-input` como regla 1 de `INPUT` y acepta
   todo (`ShieldsUp: false`). Se resuelve con ACLs en la consola de Tailscale.
4. Costos de compra: `product_cost_history` vacía → el KPI de utilidad sale en 0 hasta importar el
   CSV del ERP.
5. Cloudflare Tunnel / dominio: pendiente.

---

## 2026-11-26 — Cambio de IP del Synergy a `192.168.0.20`

**Cambio**: IP fija del Synergy reasignada de `192.168.10.20` → **`192.168.0.20`**.

**Verificación de conectividad**

| Prueba | Resultado |
|---|---|
| `ping 192.168.0.20` | 3/3, 1.6–3.3 ms |
| ARP | `68:1d:ef:4f:ea:cc` → **misma MAC**, es el mismo equipo |
| TCP `3011` | abierto |
| `SUBSCRIBE\|ALL` + `REQ_FCRT_*` | responde configuración completa |
| IP anterior `192.168.10.20` | **no responde** (correcto) |

**La configuración sobrevivió al cambio de IP** (no se perdió nada):
`SNA=NEOGUAYAS`, **`ATO=300`**, `PUMPS=6`, `TQT=3`, `MXAM=0`, precios
SUPER `5.517` · EXTRA-ECO `3.124` · DIESEL `3.063`.

**Estado de surtidores**: pumps **5 y 6 en `ST=ERROR`** y pumps **1-4 en `CLOSED`** — coherente
con *«no hay dispensadores conectados»*: el ramal `COM42` se sondea y nadie contesta. No es una
falla nueva; al reconectar el armario #3 vuelve a `IDLE`.

**Entorno de red (medido)**: `192.168.0.0/24`, gateway `192.168.0.1`
(MAC `e4:c3:2a:23:7f:db`), SSID **`NeoGuayas`**, 17 equipos vivos en el /24 (la misma red del
inicio del proyecto: `SERVCABOYANO` en `.47`, EPSON en `.112`).

**Confirmado por el usuario (2026-11-26)**

1. `192.168.0.0/24` es la **LAN DEFINITIVA** de la sucursal. La red Cudy `192.168.10.0/24` fue
   **solo temporal**, hasta reconfigurar la IP del Synergy.
2. La IP **`.20` quedó reservada en el DHCP** del router.

→ Implicación: el servidor del POS debe instalarse en esta misma subred (`192.168.0.0/24`).

**Documentación actualizada**: `FICHA.md`, `EQUIPOS.md`, `RED_Y_ACCESOS.md` (reescrito con
*historial de direccionamiento*), `PUESTA_EN_MARCHA.md`, `docs/estaciones/README.md`,
`NEXT_SESSION.md` y el `DEFAULT_IP` de `preset_test.py`.

### Reconexión de los armarios 5 y 6

Con los dispensadores **5 y 6 desconectados** el Fusion los reportó en `ST=ERROR` (ramal `COM42`
sondeado sin respuesta), tal como se esperaba. Al **reconectarlos**, ambos volvieron a
**`ST=IDLE`** inmediatamente, sin intervención ni reinicio:

| Pump | Estado | `AM` | `HN` |
|:--:|:--|--:|:--:|
| 5 | `IDLE` ✅ | **10.02** ⚠️ | 2 |
| 6 | `IDLE` ✅ | **27.52** ⚠️ | 2 |
| 1-4 | `CLOSED` | 0.00 | 1 / 2 |

⚠️ **Reaparecieron montos en `AM`** (ayer eran `1.00` y `25.00`, se limpiaron a `0.00`, y al
reconectar volvieron como `10.02` / `27.52`). Con `PR=0`, `RT=0` y `SU` vacío, el Fusion está
**presentando los montos almacenados en la placa del surtidor en cada conexión**. Como los valores
cambian entre conexiones, hay que determinar si son **despachos reales** hechos en la isla o
registros viejos de la placa. **Pendiente de decisión**: limpiarlos con `REQ_PUMP_CLEAR_PRESET`
(ya probado) o investigarlos primero.

> `REQ_GET_PUMP_SALES` responde `RC=ERROR MSG=SSF_TRANS_ERR_SALE_PARAMETERS` con `PM=n|QT=5` en
> `Rel-5.21.1` → no sirve para leer el histórico con la sintaxis documentada.

**Origen de los `AM` — aclarado**: el usuario confirmó que **sí hubo despachos**, pero fueron con el
**sistema anterior**. Por eso no se limpian: cuando empiecen las **ventas de prueba u oficiales** se
empiezan a marcar esas ventas. Queda documentado en `EQUIPOS.md`.

### Cambio de armario: se conectaron los pumps 3 y 4

Se desconectaron los pumps **5 y 6** y se conectó el **armario de gasolina = pumps 3 y 4**
(ramal `Serial_COM41_loop`, ramal distinto al de ayer). Resultado inmediato, sin intervención:

| Pump | Estado | `AM` | `HN` |
|:--:|:--|--:|:--:|
| **3** | **`IDLE`** ✅ | 10.00 | 2 |
| **4** | **`IDLE`** ✅ | 3.00 | 2 |
| 5, 6 | `CLOSED` (desconectados) | 5.00 · 10.02 | 2 |
| 1, 2 | `CLOSED` | 0.00 | 1 |

Conclusiones:

- El Fusion reconoce un armario distinto en **otro ramal** en cuanto se cablea: `IDLE` inmediato.
- Al **desconectar**, los pumps pasan a `CLOSED` y **conservan el último `AM`**.
- Los dos armarios probados están en ramales distintos (`COM41` gasolina, `COM42` el otro), y ambos
  responden correctamente.
- Pendiente: el número físico de este armario (la consola no lo informa), los lados A/B, y el ramal
  `COM40` (pumps 1-2, diésel).

### Tercer armario: el diésel (pumps 1 y 2)

Se desconectaron los pumps 3 y 4 y se conectó el **armario de diésel = pumps 1 y 2**
(ramal `Serial_COM40_loop`). Resultado inmediato:

| Pump | Estado | `AM` | `HN` |
|:--:|:--|--:|:--:|
| **1** | **`IDLE`** ✅ | 0.00 | **1** |
| **2** | **`IDLE`** ✅ | 0.00 | **1** |
| 3, 4, 5, 6 | `CLOSED` (desconectados) | conservan su `AM` | 2 |

**Hito**: con esto quedan validados los **tres ramales y los tres armarios** (`COM40`, `COM41`,
`COM42`), cada uno reconocido por el Fusion sin intervención.

**Estructura derivada** (la suma cuadra exactamente con la configuración del Fusion):

| Armario | Pumps | Pistolas/lado | Total |
|---|:--:|:--:|:--:|
| Diésel | 1, 2 | 1 | 2 |
| Gasolina (SUPER + EXTRA-ECO) | 3, 4 | 2 | 4 |
| EXTRA-ECO + DIESEL | 5, 6 | 2 | 4 |
| | | | **10** ✅ |

→ En la BD: **3 `dispensers`** y **10 `hoses`**.

**Pendiente**: número físico de cada armario, lados A/B, y confirmar `HO → GR` levantando pistolas.

### Mapeo de lados del armario diésel (levantando pistolas)

Con el ramal `COM40` conectado (pumps 1-2), se levantó cada pistola sin despachar y se leyó el
evento `ST=CALLING`:

| Levantó | Evento | Resultado |
|---|---|---|
| pistola del **lado izquierdo** | `ID_001 · HO=1 · GR=3` | **pump 1 = lado A = DIESEL** |
| pistola del **lado derecho** | `ID_002 · HO=1 · GR=3` | **pump 2 = lado B = DIESEL** |

Al colgar cada pistola, el pump volvió a `IDLE` limpio (sin preset ni estado residual).
→ **Número de lado (`A`/`B`) = número de pump** en este armario, con la convención A=izquierda.

### Numeración de armarios: confirmada por el usuario

Correspondencia **ramal serial → armario físico → pumps lógicos**:

| Ramal | Armario físico | Pumps lógicos | Contenido |
|:--|:--:|:--:|:--|
| `COM40` | **1** | 1 y 2 | diésel (1 pistola por lado) |
| `COM41` | **2** | 3 y 4 | gasolina: SUPER + EXTRA-ECO |
| `COM42` | **3** | 5 y 6 | EXTRA-ECO + DIESEL |

→ Con esto el levantamiento queda **completo en armarios, pumps y pistolas**. En BD: **3
`dispensers`** y **10 `hoses`**. Solo resta verificar en campo los lados A/B y los grados del
armario **#3** (pumps 5-6).

### Mapeo del armario #3 (pumps 5-6) — 4 levantamientos

Último armario. Dos productos distintos por lado y con precios muy próximos ($3.124 vs $3.063), así
que se miró el display en cada levantamiento:

| Lado | Posición | Evento | Resultado |
|:--|:--|:--|:--|
| izquierda | arriba | `ID_005 · HO=1 · GR=2` | pump 5 / A → **EXTRA-ECO** ✅ |
| izquierda | abajo | `ID_005 · HO=2 · GR=3` | pump 5 / A → **DIESEL** ✅ |
| derecha | arriba | `ID_006 · HO=1 · GR=2` | pump 6 / B → **EXTRA-ECO** ✅ |
| derecha | abajo | `ID_006 · HO=2 · GR=3` | pump 6 / B → **DIESEL** ✅ |

**4 de 4 coinciden → sin cruce.** Orden físico: arriba EXTRA-ECO, abajo DIESEL en ambos lados.

> **Con esto el levantamiento físico está COMPLETO**: 3 armarios, 6 pumps, 10 pistolas, lados A/B y
grados verificados uno por uno contra el display del surtidor.

### Mapeo del armario de GASOLINA (pumps 3-4) — 4 levantamientos

El armario crítico: dos grados por lado. Se levantó cada pistola y se cruzó el `GR` del evento con
el producto/precio que muestra la pantalla:

| Lado | Posición | Evento | Resultado |
|:--|:--|:--|:--|
| izquierda | arriba | `ID_003 · HO=1 · GR=1` | pump 3 / A → **SUPER** ✅ |
| izquierda | abajo | `ID_003 · HO=2 · GR=2` | pump 3 / A → **EXTRA-ECO** ✅ |
| derecha | arriba | `ID_004 · HO=1 · GR=1` | pump 4 / B → **SUPER** ✅ |
| derecha | abajo | `ID_004 · HO=2 · GR=2` | pump 4 / B → **EXTRA-ECO** ✅ |

**4 de 4 coinciden con la config del Fusion → no hay cruce de productos en este armario.** El orden
físico es **arriba = SUPER**, **abajo = EXTRA-ECO** en los dos lados.

**Actualización de precio (2026-11-26)**: el precio de **SUPER pasó de `5.517` a `5.489`** en el
Fusion. Verificado por protocolo: las dos pistolas de SUPER (pump 3 H1 y pump 4 H1) ya reportan
`5.48900`; EXTRA-ECO `3.124` y DIESEL `3.063` sin cambios.

> ⚠️ **Los precios son dato vivo y NO comparables** entre empresas ni entre sucursales de la misma
> empresa: **cambian mes a mes**. La BD de Naranjal (`products.base_price`, `price_lists`) se carga
> con el valor **vigente en esta consola a la fecha de la carga** (**5.489** al 2026-11-26), nunca
> copiando PAUTE ni una versión anterior.

> Lección operativa: en el armario de diésel el `GR` siempre es 3 y el test solo distingue lados; en
> los de gasolina el `GR` distingue **lados y productos**, que es donde un cruce cobra EXTRA a precio
> de SUPER.

Método: levantar la pistola y dejarla fuera del colgadero (no despacha), consultar con
`preset_test.py --status`, comparar el `GR` con lo que muestra la pantalla del surtidor, y colgar.

### Preset en el armario de diésel (cerrado el Transaction Engine)

Preset de 1 galón, cancelado al terminar (sin despachar combustible: el preset solo **habilita**; el
combustible sale únicamente si alguien aprieta el gatillo):

| Pump | Pistola | Resultado | `PR` | `PR_HO` | Vuelta a `IDLE` |
|:--:|:--:|:--|--:|:--:|:--:|
| 1 | `HO=1` | `ST=AUTHORIZED` ✅ | 1.000 | 1 | ✅ |
| 2 | `HO=1` | `ST=AUTHORIZED` ✅ | 1.000 | 1 | ✅ |

| Pump | Pistola | Resultado | `PR` | `PR_HO` | Vuelta a `IDLE` |
|:--:|:--:|:--|--:|:--:|:--:|
| 3 | `HO=1` | `ST=AUTHORIZED` ✅ | 1.000 | 1 | ✅ |
| 3 | `HO=2` | `ST=AUTHORIZED` ✅ | 1.000 | 2 | ✅ |
| 4 | `HO=1` | `ST=AUTHORIZED` ✅ | 1.000 | 1 | ✅ |
| 4 | `HO=2` | `ST=AUTHORIZED` ✅ | 1.000 | 2 | ✅ |

→ **10 de 10 pistolas aceptan preset** (5-6, 1-2 y 3-4). Cierra el Transaction Engine de los tres
armarios. Efecto colateral: los `AM` heredados de pumps 3 y 4 (3.00 y 15.00) quedaron en `0.00`.
Ninguna `SSF_TRANS_ERR_PRESET_EMPTY` → `ATO=300` / `Retries=4` / `ZeroSale=NO` activos en los tres.

### Prueba de campo con el Synergy REAL: 3 despachos y un atasco

Se armó un banco de pruebas completo en la laptop (backend + POS + Admin + bridge) y se descartó el
simulador: **el bridge se conectó al Fusion real** (`192.168.0.20:3011`, `fusionConnected: true`).

**Lo que funcionó**

| Despacho | Producto | Preset | Resultado | Detalle |
|---|:--|--:|:--|:--|
| 1 | ECO_PAIS | $5.00 | ✅ `COLLECTED` | 1.601 gal × 3.124 = **$5.00** |
| 2 | DIESEL | $1.00 | ✅ `COLLECTED` | 0.326 gal × 3.063 = **$1.00** |
| 3 | DIESEL | $1.00 | ✅ `COLLECTED` | 0.326 gal × 3.063 = **$1.00** |
| 4 | DIESEL | $1.00 | ⚠️ **`AUTHORIZED` $0.00** | el combustible salió, pero **no llegó `NEW_TRANSACTION`** |

El flujo completo (preset → `STARTING` → `FUELLING` → `NEW_TRANSACTION` → `completeDispatch` →
`COLLECTED`) funcionó en 3 de 4 casos, **con el hardware real y sin simulador**.

**El 4to despacho quedó atascado**: la bomba siguió en `FUELLING` (lo confirmamos consultando el
hardware) y el Fusion nunca emitió la transacción. Se pulsó Stop y Clear-stop, sin efecto. Como el
limpiador de huérfanos exige que la bomba vuelva a `IDLE`, el despacho queda `AUTHORIZED` y la
pistola bloqueada. **Ver bug 1 en `NEXT_SESSION.md`.**

**Caja**: se registró un egreso de $5.00 y un **depósito de caja de $200**. Con apertura 0 y ventas
en efectivo de $7.00, el saldo del turno quedó en **−198.00** (el depósito se resta: es un retiro a
caja fuerte). Ese negativo destapó el **bug 2** ("Resumen de Turno" en blanco).

**Bugs encontrados** — anotados en `NEXT_SESSION.md` para corregir en casa:
1. Bomba en `FUELLING` sin `NEW_TRANSACTION` → despacho colgado y pistola bloqueada.
2. `current_balance` negativo llega como **string** (la regex del middleware no acepta `-`) → la
   pantalla de resumen explota.
3. `receipt-data` devuelve 500 si el turno está **abierto** (`closed_at` nulo contra un schema que
   exige datetime). → **resuelto en v0.42.4**: 409 explícito (ver `NEXT_SESSION.md`, Bug 3).

---

## 2026-11-25 — Parametrización, primer armario conectado y pruebas de preset

### 1. Parametrización de la consola

| Cambio | Antes | Después | Verificación |
|---|---|---|---|
| `ATO` (Authorization timeout) | `0` (sin timeout) | **`300` s** | `RES_FCRT_PUMPS_CONFIG` → `ATO=300` |
| Precio G001 SUPER | `9.999` (fábrica) | **`5.517`** | `RES_FCRT_GRADES_CONFIG` |
| Precio G002 EXTRA-ECO | `9.999` | **`3.124`** | ídem |
| Precio G003 DIESEL | `9.999` | **`3.063`** | ídem |
| `Retries` | — | `4` | **declarado** por el usuario (no se puede leer por protocolo) |
| `ZeroSale` | — | `NO` | **declarado** por el usuario |
| Límites de venta | — | **sin límite** (`MXAM=0`, `MXVO=40000`) | decisión: igual que PAUTE |

Las 10 pistolas reportan el precio de su grado; ninguna quedó descolgada.
Los precios se cargaron **desde el equipo** (no copiados de PAUTE). ⚠️ **No son comparables entre
empresas ni sucursales, y cambian mes a mes** — ver la nota de `EQUIPOS.md`.

**Nota sobre `ATO`**: el doc del proyecto (`docs/CONFIGURACION_WAYNE.md`) dice `180`, pero la
consola de **producción de PAUTE tiene `300`**. Se adoptó `300` por consistencia con la estación
que ya opera. El código no depende del valor exacto (los umbrales de `dispatch_cleanup.py` son
120 / 900 / 1800 s).

### 2. Conexión del primer armario (físico #3 → pumps 5 y 6)

**Síntoma inicial** (logs del Fusion, 12:43): el ramal `COM42` no comunicaba.

```
SSF.FC-SSFStdSelectDevCtrl::selectDevCtrl-[DEBUG]-Including DEAD DevCtrl [5] ... Reason [TIMED OUT]. Expired timeout of [30] seconds
SSF.FC-SSFSerialComm::readBytes-[ERROR]-[Serial_COM42-\\.\COM42] - CommError[1]-Timeout[ 1000 ], reading bytes [0] from [1]
Pump.5/.6 - SSFPumpGilbarco::checkPumpStatus-[ERROR]-Error asking pump status ...
```

Lectura: **el puerto abría y escribía 1 byte, y leía 0** → adaptador y cable OK, el surtidor no
respondía. Tras 30 s el Fusion marcó el Device Controller como DEAD y las bombas pasaron a
`ST=ERROR`.

**Resolución**: se cableó/direccionó el armario en el ramal `COM42`. Resultado a las 16:49:

```
pump 005 → ST=IDLE   (HN=2)
pump 006 → ST=IDLE   (HN=2)
pump 001..004 → ST=CLOSED   (ramales COM40/COM41 sin cablear: no se sondean, no generan error)
```

`IDLE` = el Fusion ve el hardware. **Armario físico #3 = pumps 5 y 6.**

### 3. Pruebas de preset (4 pistolas, 1 galón cada una)

Herramienta: [`preset_test.py`](preset_test.py) (en esta misma carpeta).

| Pump | Pistola | Resultado | `PR` | `PR_HO` | Vuelta a `IDLE` |
|:--:|:--:|:--|--:|:--:|:--:|
| 5 | `HO=1` | `ST=AUTHORIZED` ✅ | 1.000 | 1 | ✅ |
| 5 | `HO=2` | `ST=AUTHORIZED` ✅ | 1.000 | 2 | ✅ |
| 6 | `HO=1` | `ST=AUTHORIZED` ✅ | 1.000 | 1 | ✅ |
| 6 | `HO=2` | `ST=AUTHORIZED` ✅ | 1.000 | 2 | ✅ |

Conclusiones:

- **No hizo falta Método B**: el armario se energizó *después* del cambio a `ATO=300`, así que el
  Transaction Engine ya arrancó con `ATO=300` / `Retries=4` / `ZeroSale=NO` válidos. Cero
  `SSF_TRANS_ERR_PRESET_EMPTY` (el problema que sí tuvimos en PAUTE).
- **Hallazgo importante**: el Fusion **solo emite eventos a clientes suscritos**, y las
  suscripciones individuales no emiten de forma confiable en este firmware → hay que mandar
  **`SUBSCRIBE|ALL`**. En la primera corrida el preset se ejecutó pero no vimos nada. Queda
  documentado en `docs/FUSION_PROTOCOL.md`.
- **Efecto colateral útil**: `REQ_PUMP_CLEAR_PRESET` **limpió las transacciones heredadas** de la
  placa del surtidor (`AM` 1.00 → 0.00 en pump 5 y 25.00 → 0.00 en pump 6). Ya no hay montos
  pendientes.

### 4. Decisiones tomadas

| Tema | Decisión |
|---|---|
| Límites de venta | **Sin límite** (`MXAM=0`, `MXVO=40000`), igual que PAUTE. `MXAM=0` significa *sin límite*, no *venta inválida* (PAUTE opera así con 39.686 despachos) |
| Transacciones heredadas `AM=1.00` / `25.00` | Se dejaron de lado; terminaron limpiándose solas con `CLEAR_PRESET` |
| `AM` | Es **Amount** (monto de la transacción), **dato de lectura**, no se parametriza. Los parámetros son `MXVO` (Maximum sale volume) y `MXAM` (Maximum sale amount) |

### 5. Pendiente para la próxima jornada

1. **Mapear producto físico por pistola** (`HO → GR`): levantar cada pistola y leer el evento
   `ST=CALLING` (trae `HO` y `GR`) — **no despacha combustible**.
   ```bash
   cd docs/estaciones/neoguayas-naranjal && python3 preset_test.py --watch 60
   ```
2. **Cablear los otros dos armarios**: `COM40` (pumps 1-2, DIESEL) y `COM41` (pumps 3-4,
   SUPER + EXTRA-ECO). Repetir conexión → `IDLE` → preset.
3. Definir lados **A/B** e islas de cada pump (el Fusion no lo informa).
4. Recién después: servidor + BD + bridge (`FUSION_IP=192.168.10.20`) + POS.

---

## 2026-11-24 — Descubrimiento del equipo y lectura de configuración

- Red de la sucursal relevada: **`192.168.10.0/24`**, gateway `192.168.10.1` (Cudy,
  MAC `80:af:ca:d8:1a:4e`), WiFi `Cudy-1A4E`. Solo **3 equipos vivos** en el /24: router,
  el Synergy y un PC de trabajo (`192.168.10.177`). **Sin impresoras** (`9100`/`515`/`631` → 0).
- Synergy localizado en **`192.168.10.20`** (MAC `68:1d:ef:4f:ea:cc`, OUI Wayne/Dover),
  ping 1.4 ms, TTL 128.
- Protocolo validado: `ECHO` responde con longitud correcta y `RES_FCRT_*` entregan configuración
  completa. Firmware **`Rel-5.21.1`** (build 2026-01-28), más nuevo que `Rel-5.19.1` de PAUTE.
- Configuración leída: **6 pumps / 10 pistolas / 3 grados / 3 tanques** de 20.000 gal.
  Loops: `COM40` (pumps 1-2), `COM41` (3-4), `COM42` (5-6).
- Precios en el **placeholder de fábrica `9.999`** y **`ATO=0`** (sin timeout) — se corrigieron
  el 2026-11-25.
- Las 6 bombas en `ST=CLOSED` (sin dispensadores cableados).

> Antecedente de red: la estación **no tiene ruta** hacia el segmento de PAUTE (`192.168.1.0/24`)
> ni viceversa. El router manda lo desconocido a internet (`traceroute` → `192.168.10.1` →
> CPE del ISP → IP pública). Para llegar al Synergy hay que estar en esta LAN.
