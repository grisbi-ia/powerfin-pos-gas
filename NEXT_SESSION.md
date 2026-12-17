# NEXT_SESSION.md — Powerfin POS

## 📌 Resumen de la sesión 2026-12-15 (v0.46.11 → ticket de cierre + script forma de pago + PAUTE al día)

**Versión: `v0.46.12`** · `main` y tags en `origin` · **Naranjal y PAUTE corriendo `v0.46.11`**.

### 1. Ticket de cierre de turno (v0.46.11) — desplegado en las dos estaciones

Salía con `USUARIO:` y `APERTURA:` **en blanco** (leía `$shift.user_name` de un store que la
página ya había limpiado con `shift.clear()`, y `openedAt` iba hardcodeado `''`) y `FECHA`/`HORA`
= momento de imprimir. La reimpresión iba por otro camino y mandaba `opened_at`/`closed_at` como
ISO crudo y `surplus: "0"` (se colaba al `{#surplus}` del bridge → `SOBRANTE: $ 0`).

- **Un solo constructor** del payload `SHIFT_CLOSE`: `pos/src/lib/utils/shift-close-ticket.ts`
  (cierre + reimpresión). Fechas en `America/Guayaquil` (`ticket-datetime.ts`).
- Backend: `CloseShiftResponse.cashier_name` nuevo en `/close` y `/receipt-data`;
  `accounting_cash_code` vuelve a ser solo el código contable.
- Docs: `docs/CUADRE_CAJA.md` §6.6 y `docs/MANUAL_OPERACIONES_CAJA.md` §2.6.5.
- Tests: backend **706**, POS **108**, bridge **89**.

### 2. Corregir la forma de pago de un despacho ya cobrado

Caso real: factura `002-201-000000133` ($178,00, despacho `#2149`, turno 33 de Naranjal) cobrada
como EFECTIVO cuando fue **transferencia** (ref. `63554178`). Se corrigió `dispatch_payments` →
transferencias del turno **$325 → $503** y efectivo esperado **$461,99 → $283,99**.
**Decisión fiscal**: la factura ya `AUTHORIZED` queda con `01`; no se reemite ni se abre NC.

Nueva herramienta `scripts/fix_payment_method.py` (dry-run por defecto, `--apply` con respaldo CSV,
idempotente, aviso fiscal). Documentada en `docs/FORMAS_DE_PAGO.md` §6 y `docs/CUADRE_CAJA.md` §6.7.

### 3. PAUTE al día (igual que Naranjal)

- `sudo` sin contraseña para `app` (`/etc/sudoers.d/powerfin`, `app ALL=(ALL:ALL) NOPASSWD: ALL`,
  y `app` fuera del grupo `sudo`) → el deploy se automatiza con `estacion.sh` en las dos.
- Deploy `v0.46.7` → `v0.46.11` (backend + frontend, 28,7 s). Naranjal: 33 s.
- Limpieza: 2 archivos sueltos e inútiles (`pos/src/powerfin.ts`, `pos/src/SaleWizard.svelte`).
- Docs de deploy actualizadas: `AGENTS.md`, `docs/ACTUALIZACION.md`, `docs/DEPLOY_QUICK.md`.
- Bitácoras: `docs/estaciones/neoguayas-naranjal/BITACORA.md` (2026-12-11 y 2026-12-15) y
  `docs/estaciones/neoguayas-paute/BITACORA.md` (nueva, 2026-12-15).

### 4. Precios programados a una hora del día — **solo analizado, sin código**

Se revisó la cadena del precio (config → caché del POS → `/api/pos/prices` → `unit_price` que manda
el cliente → `HO=hose@precio` en el preset y precio de consola del Wayne) y se propusieron 3
opciones; **recomendada**: vigencia en BD (`valid_from timestamptz`, espejo de `product_cost_history`)
+ validación del precio en `POST /api/pos/dispatches` (**409** si cambió, sin sobrescribir) +
(F2) llevar el precio al surtidor y leer `P00xH1PRICE` para detectar divergencia. Sin spec escrita
ni código: queda como propuesta para la próxima sesión.

### 5. Tickets sin negrita (v0.46.13) — **desplegado en PAUTE y NARANJAL**

Todos los tickets (despacho, movimiento de caja, cierre de turno y prueba de impresora) se
imprimen en peso normal: se eliminaron `BOLD_ON`/`BOLD_OFF` (`ESC E 1/0`) de `TemplateRenderer` y
`ESC ! 0x08` de `PrintResource.buildTestTicket`, y el separador `===` ya no activa negrita. Los
tags `[BOLD]` de plantillas antiguas se siguen descartando (no se imprimen). Tests bridge **91**.
**PAUTE desplegado 2026-12-16 22:01** (solo fusion-bridge, `md5sum` OK, plantilla con 0 `BOLD`,
8 surtidores IDLE, `fusionConnected:true`). En PAUTE no existía archivo de plantilla en disco.
**NARANJAL desplegado 2026-12-16 22:05:58** (solo fusion-bridge, `md5sum` OK, plantilla con 0
`BOLD`, 6 surtidores IDLE, `fusionConnected:true`; tampoco tenía archivo de plantilla en disco).
SSH: nuevas llaves `~/.ssh/NEOGUAYAS_PAUTE` y `~/.ssh/NEOGUAYAS_NARANJAL` (+ alias en `~/.ssh/config`).

### Pendientes

- Propuestas sin aprobar: **conteo ciego** y **control de sesión/turnos** (secciones siguientes).
- Precios programados: escribir `docs/PRECIOS_PROGRAMADOS.md` y arrancar F1.
- Backlog fiscal PAUTE (37 CNT EP, 101 `FAILED`, 23 facturas jun/jul) y Naranjal (`CHECK` con
  `sri_code` 20 → 21).

---

## 🆕 TAREA DE DESARROLLO PROPUESTA — Conteo ciego de caja (posición oculta) — 2026-12-10

> **Estado: PROPUESTA. No aprobada, no implementada, sin rama, sin tocar código.**
> La decisión es del gerente/administrador de cada estación. Racional operativo completo
> (ventajas, desventajas y cómo se activa): `docs/MANUAL_OPERACIONES_CAJA.md` → **Anexo F (§8.F)**.

### Por qué

Es el **único hueco de fraude que no deja rastro**: el POS le muestra al despachador el efectivo
esperado y con ese número transfiere/deposita exactamente lo esperado, quedándose el **sobrante**
(ej.: el sistema dice $100, el despachador tiene $105, transfiere $100 y cierra "cuadrado"). El POS
**nació sin mostrar la posición**; se habilitó a pedido de los administradores (querían saber cuánto
tener para depositar). Esta tarea recupera ese comportamiento como **modo opcional**.

### Qué hay que construir

Flag por estación que **oculta el efectivo esperado mientras el turno está `OPEN`** y lo muestra
recién en el cierre. El monto de transferencia/depósito se **teclea siempre**: nunca se autocompleta
(si se autocompleta, el modo no sirve — ver Anexo F.1).

**Backend (`pos_backend/`)**

| # | Cambio | Archivo |
|---|---|---|
| 1 | `cash_blind_mode` en `system_config` (bool, **default `false`**) y exponerlo en `/api/pos/config` junto a `max_cash_in_hand` | `app/api/config.py:220-250`, `app/schemas/__init__.py:129` |
| 2 | `GET /shifts/{id}/cash-summary`: con flag ON y `shift.status == 'OPEN'` → `current_balance = null` + `over_limit: bool` | `app/api/cash.py:271`, `app/schemas/__init__.py:486` |
| 3 | Quitar `running_balance` de las respuestas del POS con flag ON (alta, listado y reimpresión) | `app/api/cash.py:112,125,150,180` |
| 4 | `POST /transfers` y `POST /cash-movements`: no devolver saldo al cliente; aprovechar para validar `amount > 0` (hoy acepta **montos negativos**) | `app/api/cash.py:88,284` |
| 5 | **No** reactivar `_available_cash`: hace `max(result, 0)` y miente con saldos negativos | `app/api/cash.py:27` |
| 6 | **Sin cambios**: `/close`, `/receipt-data`, Admin y reportes siguen mostrando todo | `app/api/shifts.py`, `app/api/admin/reports.py` |

**POS (`pos/`)**

| # | Cambio | Archivo |
|---|---|---|
| 7 | Pantalla de saldo: con modo ciego y turno abierto, mostrar solo "turno abierto" (sin monto) | `src/routes/(pos)/cash/summary/+page.svelte:54,150` |
| 8 | Home: conservar la alerta de límite **sin monto** (usar `over_limit` del backend, no `cashInHand`) | `src/routes/(pos)/+page.svelte:285-293` |
| 9 | Tipos: `current_balance: number \| null`, `over_limit?: boolean` | `src/lib/api/types.ts:524` |
| 10 | Verificar que el monto **nunca** se precargue en transferencia ni en movimiento | `.../cash/transfer/+page.svelte`, `.../cash/movement/+page.svelte` |
| 11 | El cierre sigue mostrando `total_cash` y la diferencia **después** de cerrar | `src/routes/shift/close/+page.svelte` |

### Criterios de aceptación

- [ ] Flag **OFF**: comportamiento idéntico al actual (0 cambios visibles).
- [ ] Flag **ON** + turno abierto: **ninguna** pantalla ni respuesta del POS expone el esperado
      (las 4 puertas del Anexo F.5: saldo, consulta, listado y alerta).
- [ ] Flag **ON** + turno cerrado: ticket y detalle del cierre muestran el esperado y la diferencia.
- [ ] El monto de entrega se teclea siempre; ningún botón lo autocompleta.
- [ ] Admin, reportes y reimpresión del cierre **no cambian**.
- [ ] Tests: `pytest` (cash-summary y movimientos con flag on/off) y `vitest` (summary y alerta sin monto).

### Métrica de éxito (2 semanas)

**Sobrantes con monto > 0 por cada 100 turnos cerrados**, antes vs después, y cantidad de faltantes.
Hoy debería ser ~0 (todos copian el número); si sube, **es lo que estaba oculto**. Comparar contra los
30 días previos (el reporte de Turnos ya trae las columnas Sobrante / Faltante).

### Riesgos y decisiones abiertas

1. **Pierde el autochequeo** del despachador: un error ajeno (una transferencia mal declarada por un
   compañero) se descubre al cierre, no durante el turno.
2. **Exige acuse de recibo del receptor.** Sin conteo al recibir, el faltante ajeno cae en el honesto.
   Hoy ese flujo **no existe**: si se activa el ciego, hay que decidir si se implementa junto.
3. **No es un muro**: quien suma sus ventas reconstruye el esperado. Es fricción, no prevención.
4. **A medias es peor que nada**: si una sola puerta queda abierta, el modo es teatro y da falsa
   sensación de control.
5. No confundir con la seguridad de sesión (token en `localStorage`, 8 h): es otro tema, ver manual §3.5.

### Fuera de alcance

Aprobación previa de egresos, acuse de recibo de transferencias y conciliación de tarjeta/caja fuerte:
son decisiones de **control humano** ya asignadas al administrador y al contador (manual §3, §4).

> **Coordinación:** esta tarea comparte la pantalla de cierre con la propuesta de **control de sesión y
turnos** (siguiente sección). Orden recomendado: primero sesión, después conteo ciego.

---

## 🆕 TAREA DE DESARROLLO PROPUESTA — Control de sesión y turnos (M1–M7) — 2026-12-10

> **Estado: PROPUESTA. Decisiones TOMADAS el 2026-12-10; no implementada, sin rama.**
> **Spec de implementación (autoritativa): `docs/CONTROL_SESION_TURNOS.md`** — aquí queda el resumen y
> el porqué; el detalle de contratos, migraciones, tests y activación está en el documento.
> Origen: brief de la sesión que investigó el incidente del **2026-12-09/10 en Naranjal** (turno fantasma
> de `opastor`: abierto 16 h 29 min, una venta a nombre del ausente). **No es un cambio al modelo de
> caja**: no se toca el cuadre, ni el conteo, ni Key49.

### Verificación de las referencias del brief (hecha el 2026-12-10)

| Afirmación | Estado |
|---|---|
| `shifts.py:246-253` cierra el turno anterior **en silencio**, sin calcular sobrante/faltante | ✅ confirmado |
| `(pos)/+page.svelte:75` `handleOpenShift` es **código muerto** | ✅ confirmado: sin `on:click`; el único camino real es `shift/open/+page.svelte:52` (disparado en 45, 194, 202) |
| `shift/close/+page.svelte:137` `handleBack()` → `/` | ✅ confirmado (dos botones: 220 y 383) |
| `jwt_expire_minutes = 480` | ✅ `app/config.py:22` |
| `PinKeyboard.svelte` y `verify_pin()` reutilizables | ✅ `app/services/auth_service.py:20` |
| `users/online` se deriva de turnos `OPEN` | ✅ `app/api/cash.py:391` |
| Job de fondo reutilizable | ✅ `dispatch_cleanup.py:212` (`run_cleanup_loop`), arrancado en `main.py:130` |

**Hallazgos nuevos de esta revisión (no están en el brief y cambian el alcance):**

1. **`CloseShiftRequest.notes` se acepta y se descarta**: `Shift` no tiene columna `notes`. El "motivo"
   del cierre forzado (M3) y del automático (M5) necesita **columna propia**.
2. **El turno en `localStorage` no está atado al usuario** (`pos/src/lib/stores/shift.ts`): guarda el
   objeto sin verificar de quién es. Si no se limpia, una sesión nueva puede seguir viendo el turno del
   anterior hasta que el home reconcilie (y si entra por deep link a `/cash`, no reconcilia). El `Shift`
   ya trae `user_id` → la guarda es trivial (**M2b**).
3. **El PIN se puede probar sin límite**: agregar reautenticación (M1) sin rate limiting crea un oráculo
   **más rápido que el login** (no pide usuario). El rate limiting debe entrar en **F1**, no en F3.
4. **`/users/online` muestra al fantasma como cajero en línea**: un turno olvidado aparece como
   conectado. M5 debe marcarlo o excluirlo, si no el admin sigue viendo fantasmas.

### Las medidas

| ID | Finalidad | Flag (default) | Archivos principales |
|---|---|---|---|
| **M1** | Abrir turno exige **PIN** (acto atribuible) | `pos_require_pin_on_open` (false) | `schemas:236`, `shifts.py:239`, `shift/open`, `PinKeyboard` |
| **M2** | **Cerrar turno cierra la sesión** | — (siempre) | `shift/close:137,220,383`, `auth.ts` |
| **M2b** | El turno local solo vale para el usuario de la sesión | — (siempre) | `stores/shift.ts`, `+layout.svelte` |
| **M3** | **409** si ya hay turno abierto (+`force` auditado) | — (siempre) | `shifts.py:239` |
| **M4** | Expiración por **inactividad** | `pos_idle_logout_minutes` (20; 0=off) | `+layout.svelte`/`IdleGuard`, `/api/pos/config` |
| **M5** | Turno **zombi**: alerta + cierre de vacíos | `shift_zombie_warn_hours` (4), `shift_zombie_autoclose_hours` (12) | servicio nuevo + endpoint admin |
| **M6** | Auditoría de accesos (IP/equipo) | — | middleware + logger |
| **M7** | Invalidación de sesión **en el servidor** | — (decisión) | `users.token_version` + `deps.py` |

**M1 · PIN al abrir turno.** `OpenShiftRequest += pin`. Validar con `verify_pin()` **antes** de
`db.add`; PIN malo → `401` explícito, sin crear nada; el PIN no se escribe en logs ni en la respuesta.
Tocar **solo** `shift/open` (el otro handler es código muerto). *Riesgo:* con PIN compartido pierde
fuerza; el límite de intentos lo cubre F1.

**M2 · Cerrar turno = cerrar sesión.** En «Turno cerrado», el botón final hace `auth.logout()` +
`shift.clear()` + `/login`. **Orden obligatorio: primero imprimir, después salir** — con conteo ciego,
la pantalla de cierre es el único lugar donde se ve el esperado y la diferencia.

**M2b · Turno atado al usuario (nuevo).** Al montar la app: si `$shift && $auth.user &&
$shift.user_id !== $auth.user.user_id` → `shift.clear()`. Cubre la sesión heredada **y** el deep link que
no reconcilia. Cierra de paso el "estado viejo" que permite registrar movimientos sobre un turno ajeno.

**M3 · 409 sin cierre silencioso.** Si hay turno `OPEN` del usuario → `409` con `shift_id` y
`opened_at`. Escape `force` + motivo para ADMIN (¿también SUPERVISOR? decisión 8), **registrado**.
*Dependencia dura:* M3 sin M5 deja al despachador atrapado por el turno fantasma de un compañero →
M5 (o el `force`) deben ir en la misma fase.

**M4 · Inactividad.** Temporizador de **interacción del usuario** (toques, teclas, navegación); el
polling (2 s/3 s/30 s) y el SSE **no** cuentan. Aviso a los 60 s con «Seguir». Al vencer: logout +
`/login`. Un despacho `AUTHORIZED` no se pierde: se retoma al volver a entrar. *Límite honesto:* es un
control de UX; el servidor no lo hace cumplir.

**M5 · Turno zombi.** Cada 10 min: `WARN` si no hay actividad hace > 4 h; **cierre automático solo si
el turno está vacío** (0 despachos no cancelados, 0 movimientos de caja, 0 transferencias que lo
referencien) **y** tiene > 12 h. El chequeo de "vacío" va **dentro de la transacción**. Si hay plata o
ventas: no se toca, se lista para cierre auditado. Migración: `shifts.close_reason`
(`MANUAL | AUTO_EMPTY | FORCED`) + `shifts.close_notes` (que además arregla el `notes` que hoy se
descarta).

**M6 · Auditoría.** Línea estructurada en login, `shifts/open` y `shifts/close`: usuario, IP
(`X-Forwarded-For`), User-Agent, resultado. Sin PIN y sin datos de la venta. Empezar por **log**
(`access_event`), tabla solo si se necesita histórico consultable.

**M7 · Invalidación en servidor (nuevo, opcional).** `users.token_version` en el JWT + comparación en
`get_current_user`; logout lo incrementa. Es lo único que cierra el **token copiado o robado** — M2 y
M4 solo limpian el cliente. *Costo:* al salir se cierran **todas** las sesiones de ese usuario (con 1–2
terminales por persona es aceptable; decisión 7).

### Fases (revisadas)

| Fase | Contenido | Migración | Riesgo | Versión |
|---|---|---|---|---|
| **F1** | M1 + M2 + M2b + M3 + rate limiting (PIN y login) | No | Bajo | v0.47.0 |
| **F2** | M4 + M5 + Admin «Turnos con problemas» + `close_reason`/`close_notes` | Sí (1) | Medio | v0.48.0 |
| **F3** | M6 (solo log) + M7 (`token_version`) + `POST /auth/logout` | Sí (1) | Bajo | v0.49.0 |
| **F4** | Identidad de terminal — **hasta 4 islas, obligatoria (decisión 4)** + `terminal_code` | Sí (1) | Medio | v0.50.0 |

### Plan conjunto con el conteo ciego (para no pisarse)

| Punto | Acuerdo |
|---|---|
| Complementarios | El ciego cierra el **sobrante no declarado**; M1–M7 cierran la **suplantación de sesión**. El manual §8.F.7 ya dice que el ciego no evita usar el PIN de un compañero |
| **Orden** | **Primero sesión (M2/M2b), después ciego.** El ciego depende de la pantalla de cierre (mostrar el esperado después de cerrar y antes de imprimir) |
| Archivos compartidos | `shift/close/+page.svelte` (M2 + ciego) · `(pos)/+page.svelte` (alerta del ciego + M2b/M4) · `types.ts` |
| Sin cruces | El ciego no toca `auth.ts`; M2 no toca `cash.py` |
| Flags independientes | `cash_blind_mode` vs `pos_require_pin_on_open` / `pos_idle_logout_minutes` / `shift_zombie_*`. **No acoplar** |
| Ramas y tags | Un PR y un tag por fase; nunca mezclar ciego y sesión en el mismo commit |

### Decisiones tomadas (2026-12-10)

| # | Pregunta | Decisión |
|---|---|---|
| 1 | ¿M1 activado por defecto? | **SÍ**, en las dos estaciones (default operativo `true`) |
| 2 | Inactividad / zombi | **20 min** · aviso **4 h** · cierre de vacíos **12 h** |
| 3 | ¿Cierre automático de vacíos? | **SÍ**, con la guarda «vacío» dentro de la transacción |
| 4 | Terminales por estación | **Hasta el número de islas (4 habituales)** → F4 deja de ser opcional |
| 5 | ¿PIN por persona o compartido? | **Por persona** |
| 6 | Auditoría: tabla o log | **Solo LOG** (sin tabla `access_events`) |
| 7 | ¿M7 (invalidación en servidor)? | **SÍ** |
| 8 | ¿Quién fuerza un cierre? | **ADMIN y SUPERVISOR**, con motivo obligatorio |

**Pendiente solo de ejecución, no de decisión.** Detalle completo: `docs/CONTROL_SESION_TURNOS.md`.

### Métricas (2 semanas después)

- **Turnos `OPEN` con más de 4 h sin actividad → 0.**
- **Aperturas sin login previo del mismo usuario (requiere M6) → 0** — es la firma exacta del incidente.
- Turnos cerrados con `close_reason = AUTO_EMPTY`: revisar que de verdad estuvieran vacíos.
- Revisar a mano: despachos autorizados por alguien distinto del dueño del turno (hoy **7**, turnos 12/22/27/28). **No es anomalía por sí solo**: cobrar por otro es legítimo (manual §1.7).
- Sobrantes y faltantes por 100 turnos (métrica compartida con el conteo ciego).

### Documentación a actualizar **cuando el código esté en `main`** (no antes)

- Manual `docs/MANUAL_OPERACIONES_CAJA.md`: §2.1 (PIN al abrir) · §2.6 (salir cierra sesión) · §3.5 (la
  inactividad ya no es solo humana) · §7 (quitar las filas que dejen de ser ciertas).
- `AGENTS.md` (reglas nuevas) y este mismo archivo.
- **Hoy no se toca el manual**: describe la realidad, y estas mejoras todavía no existen.

---

## 📌 Resumen de la sesión 2026-12-08 (clave de acceso SRI + PAUTE actualizado + Key49 activado)

**Versión: `v0.46.8`** · `main` y tags en `origin` · **Naranjal y PAUTE corriendo `v0.46.7`** (el
`v0.46.8` es solo el script de deploy, ya copiado a los dos servidores).

**Resultado de la jornada:** se corrigió la generación de la clave de acceso SRI, **Key49 activó su
validación** y desde las **10:41** la clave que imprimimos **es la misma que queda autorizada en el
SRI**, en las dos estaciones. PAUTE se actualizó de `v0.40.10` a `v0.46.7`.

### 1. Auditoría de la operación de Naranjal → la clave impresa no existía en el SRI

Revisando la venta del 07-08 dic se detectó que **solo 30 de 265** claves impresas coincidían con la
que Key49 registró: el ticket llevaba `dispatch.access_key` (generada por nosotros, con código
numérico **aleatorio**) mientras Key49 guardaba la suya. Dos causas:

1. **Bug nuestro**: `_modulo_11` devolvía `0` cuando `11 - (suma mod 11) == 10`, y el SRI mapea ese
   caso a **`1`**. Medido: **Naranjal 29/274 (10,6 %)**; **PAUTE 3.806/42.649 (8,9 %)**.
2. **Bug de Key49**: `persistNewDocument` no guardaba `request.access_key` y `SignConsumer` generaba
   otra en silencio. Su clave solo se respetaba en el **reciclado de rechazadas** — de ahí los
   “cortes” que veíamos (13-sep en PAUTE, 7-dic 15:20 en Naranjal): dejaron de reenviar rechazos.

**Fix (v0.46.6)** en `access_key_service.py`:
- DV con la regla correcta (`11 → 0`, `10 → 1`), validada contra **296 claves reales** de Key49 (296/296).
- **Código numérico determinista**: `SHA-256("powerfin-pos/sri/codigo-numerico/v1|estab|punto|secuencial")`
  → un reintento o una reimpresión reproducen la clave impresa (antes `random`).
- **`issue_date` se lee de la clave**, no de “hoy” → evita `DATE_MISMATCH` al reenviar.
- `access_key_mismatches()` replica localmente las validaciones de Key49 (DV, fecha, serie,
  secuencial, RUC, ambiente, tipo de emisión, tipo de comprobante) y queda en el log antes de enviar.
- Si la clave falta o es inválida se **regenera antes de enviar** (WARNING), y nunca se envía una
  clave que sepamos inválida. El `except Exception: pass` de `create_dispatch` pasó a `logger.exception`.

**Activación del lado de Key49**: verificada entre **10:37:22** (`002-202-000000303`, todavía
reemplazada) y **10:41:02** (`002-201-000000025`, ya con la nuestra). Desde entonces:
**Naranjal 2/2 y PAUTE 2/2 con `access_key == key49_access_key`, 0 rechazos.**

Detalle completo: `docs/key49/CASO_CLAVE_ACCESO.md` (informe al proveedor + §9) y
`docs/key49/IMPACTO_MODO_CLIENTE.md` (análisis interno).

### 2. v0.46.7 — dos correcciones que salieron de la operación

- **Cierre de turno con despachos `AUTHORIZED`**: el guard solo miraba `COMPLETED`. Una venta en
  curso podía cerrarse dentro de un turno ya cerrado, dejando esa plata fuera del cuadre. Caso real:
  `OV-20261208083658-218` estuvo **46 min** en `AUTHORIZED` porque **la pistola no estaba bien
  asentada** (el pump quedó en `FUELLING` y el `PAY_IN` no llegó hasta que se asentó). Se resolvió
  solo al asentar la pistola: $35,00 cobrados y factura `NOTIFIED`. **No cancelar nunca un despacho
  en `FUELLING`** — se pierde el combustible ya entregado.
- **Logging de los loops de fondo**: uvicorn deja el root logger en `WARNING`, así que los
  `logger.info` de `dispatch_cleanup`, `sri_retry` y `sri_sync` se descartaban y los loops parecían
  muertos. Ahora `main.py` les da handler a los namespaces `app` y `pos`.

Tests: **705**.

### 3. v0.46.8 — el deploy de PAUTE tumbó el backend (y su fix)

`sudo powerfin-gas deploy-all` en PAUTE aplicó las dos migraciones correctamente pero **el backend no
arrancó**: `deploy-backend` corre `alembic` **como root**, deja `__pycache__` de root, y el
`ExecStartPre` del unit (que corre como `app`) falla al borrarlos → `status=1/FAILURE`.
Fix en `scripts/powerfin-gas`: tras `alembic upgrade head` se purga `__pycache__` y se hace
`chown -R app:app` del árbol **antes** del restart; igual después de cada `npm run build`
(`.svelte-kit`, `build`, `node_modules/.vite`), que antes quedaban de root y rompían el dev server.
CLI `v0.46.8` copiado a **los dos** servidores.

### 4. PAUTE actualizado (`v0.40.10` → `v0.46.7`)

- SSH: no había llave (el ficha decía “roto”); se agregó con `ssh-copy-id`. **`sudo` pide contraseña**
  (Naranjal tiene `NOPASSWD: ALL`) → el deploy lo ejecutó el usuario con `ssh -t … deploy-all`.
- **Preflight que evitó sorpresas**: `psycopg2 2.9.12` ya instalado, `pos/package.json` y
  `admin/package.json` **sin cambios** (no hizo falta `npm install`), `app/config.py` **sin cambios**
  (no hay variables nuevas), 412 GB libres, discos/pertenencias en `app`.
- **Migraciones**: `a1b2c3d4e5f6 → b7c8d9e0f1a2 → c9d0e1f2a3b4` ✅.
- **Datos**: contratos 1-VILLA, 2-NEOGUAYAS y 4-GRISBI recibieron los 3 combustibles
  (`credit_contract_products`, `amount` = cupo del contrato); `CREDITPU`/`CREDITPR` **activados**
  con su `credit_contract_type`; `CAJ000003` (TARJETA) corregido a **`sri_code = 19`** (estaba en `20`
  = transferencia).
- **PAUTE corre Python 3.13** (Naranjal y dev, 3.10). El código importa sin problemas.

### 5. Datos corregidos a mano en Naranjal (solo SQL)

- 5 facturas pasaron de EFECTIVO a TRANSFERENCIA y **3 volvieron a EFECTIVO** (el cliente pagó en
  efectivo): `002-201-000000022`, `002-201-000000023`, `002-202-000000295`. Quedan en TRANSFERENCIA
  `002-201-000000020` (ref. `410000341449912`) y `002-202-000000279` (ref. `734923020900`).
- Ojo con la serie: `002-002-*` **no existe**; Naranjal emite en `002-201/202/203`.
- **La factura electrónica no cambia** con estos cambios (se emitió con `01`/EFECTIVO): son ajustes
  contables. Un cambio fiscal requiere nota de crédito.

### Pendientes (fuente viva)

- [ ] **23 facturas de jun/jul ($418,76)** sin emitir, en el **tenant viejo** de Key49 (anterior al
      5-ago): con la API key actual no se pueden reconciliar. El `sri_retry` las reporta como
      `expired` en cada ciclo. Decisión fiscal pendiente.
- [ ] **PAUTE: 37 ventas a crédito de CNT EP** ($1.206,14, `PENDING_BULK_INVOICE`) esperando la
      liquidación consolidada; y **101 `FAILED`** por cédula/RUC inválidos ($1.473,06, anteriores a
      v0.38.0) que no se reintentan solos.
- [ ] **PAUTE: probar una venta con TARJETA** para confirmar el `sri_code 19` corregido.
- [ ] **Naranjal: `CHECK` (CHEQUE) tiene `sri_code 20`** y debería ser `21`.
- [ ] **PAUTE: rate limiting del login** (el Admin está publicado en internet; su vhost no lo gestiona
      `estacion.sh`).
- [ ] **PAUTE: usuarios inactivos** `fcalle` y `aaraujo` ya no pueden entrar (cambio de
      comportamiento del login con `is_active`).
- [ ] Evaluar **habilitar `NOPASSWD` para `powerfin-gas`** en PAUTE (hoy el deploy exige contraseña).
- [ ] El backlog anterior sigue vivo (extranjeros sin cédula, crédito POS UX, precios programados,
      pago mixto, etc.).
- [ ] **PROPUESTA (sin aprobar): conteo ciego de caja** — ocultar el efectivo esperado al
      despachador mientras el turno está abierto (flag `cash_blind_mode`, default OFF). Cierra el
      único hueco sin rastro: el **sobrante no declarado**. Spec en la entrada del 2026-12-10;
      racional en `docs/MANUAL_OPERACIONES_CAJA.md` §8.F.
- [ ] **PROPUESTA (sin aprobar): control de sesión y turnos (M1–M7)** — PIN al abrir turno, cerrar
      turno cierra sesión, turno local atado al usuario, `409` sin cierre silencioso, expiración por
      inactividad, turno zombi, auditoría de accesos e invalidación en servidor. Nace del **turno
      fantasma de Naranjal (9-10 dic)**. Fases F1–F4 en la entrada del 2026-12-10. **Orden: sesión
      primero, conteo ciego después.**


## 📌 Resumen de la sesión 2026-12-07 (primera operación real en Naranjal)

**Naranjal arrancó a vender. Tres incidentes en el día, todos resueltos.** Sin commit ni tag todavía:
la versión sigue en **`v0.46.2`** y hay **4 archivos modificados sin desplegar** (ver *Deploy pendiente*).

### 1. Facturación caída: 35/35 facturas `REJECTED` en Key49 (resuelto, solo datos)

**Causa raíz**: `products.tax_type_id = 2` (**IVA 0 %**) en Naranjal (PAUTE tiene `1` = IVA 15 %). Con
`tax_rate = 0` el payload a Key49 mandaba **`rate_code: "0"` (0 %) con `rate: 15`** — porque
`tax_rate_pct = 15.0 if not det.tax_rate else …` (0 es falsy) mientras `_sri_rate_code(0.0)` devuelve
`"0"`. Payload incoherente ⇒ el SRI rechaza. Además la factura salía **15 % arriba de lo cobrado**
(`unit_price` iba con el precio con IVA incluido y Key49 sumaba 15 % encima).

**Fix aplicado** (solo SQL, sin deploy): `UPDATE products SET tax_type_id = 1` + recálculo de
`dispatch_details` (`subtotal = total/1.15`, `tax_amount = total - subtotal`, `tax_rate = 0.15`) y de
las cabeceras. Las 35 rechazadas se reemitieron con el loop de retry → **0 rechazadas**
(`NOTIFIED 28 + AUTHORIZED 11 + RECEIVED 4`, $245,09).

**Aprendido clave**: Key49 **recicla** el documento `REJECTED` al re-POSTear el mismo
establecimiento/punto/secuencial (devuelve 202 y lo re-firma con el contenido nuevo) ⇒ **no se
consumió ningún secuencial nuevo**. Hay que poner `access_key = NULL` para forzar la regeneración.

**Pendiente menor**: en algunos montos la factura queda **$0,01 por debajo** de lo cobrado
(2,80 → 2,79: neto 2,43 + IVA 0,36). No existe neto de 2 decimales cuyo 15 % redondeado sume 2,80.
Anotado para el contador.

### 2. Despacho "desaparecido" de la pantalla de cobro (resuelto, es diseño del POS)

Despacho 3B de **$35,53** (`OV-20261207170301-534`): lo autorizó **asolorzano** (turno 13) y lo cobró
**dramos** (turno 12) desde su propio celular, por error. Asolorzano recibió **409 "Orden ya cobrada"**
y la tarjeta desapareció de su pantalla.

**Por qué pasa** (documentado en el código):
- `GET /api/pos/dispatches/active` devuelve **todos** los despachos pendientes de **todos los turnos
  abiertos** (*"every dispatcher sees all pending orders regardless of who created them"*) ⇒ la tarjeta
  de cobro **aparece en todos los celulares**.
- `POST /collect` hace `dispatch.shift_id = collected_by_shift_id` ⇒ el despacho **se muda al turno que
  cobra** y desaparece de los demás sin aviso.

Se reasignó el despacho al turno de asolorzano (`UPDATE dispatches SET shift_id = 13`) y se convirtió a
crédito del contrato SUBZONA GUAYAS (ver más abajo).

> ⚠️ **Segundo caso pendiente de confirmar con el personal**: `OV-20261207172410-786` ($10,00 EFECTIVO,
pistola 7, autorizado por asolorzano a las 17:24) se cobró a las 17:25:35 en el turno de **dramos**,
**sin 409** (nadie del otro lado intentó cobrarlo). Hay que preguntar **quién recibió esos $10**; si fue
asolorzano, moverlo al turno 13 igual que el anterior (el `UPDATE` mueve también el efectivo esperado).

**Idea aprobada para evaluar (NO implementada — el usuario va a conversar con los despachadores primero)**

Un **modal de confirmación** cuando el despacho pertenece a otro turno, más un **badge en la tarjeta**.
El badge es la barrera principal; el modal, la segunda (un diálogo frecuente se cierra en piloto
automático). Diseño propuesto:

1. **Tarjeta de cobro** (`DispenserCard.svelte`): mostrar **de quién es** el despacho —
   `$35.53 · Placa ABC123 · 👤 Turno 13 · Andrés S.`
2. **Modal al pulsar "Cobrar"** (`SaleWizard.svelte`, antes de `handleCollect`), **solo si
   `order.shift_id !== $shift.shift_id`**:
   *"Este despacho lo autorizó Andrés Solorzano en el turno 13. Monto $35.53 · Placa ABC123 ·
   Cliente X. Si lo cobras, pasa a **tu** turno (12) y la plata se registra en **tu** caja."*
   Botones: **[Cancelar]** · **[Sí, cobrar el despacho de Andrés]** (no un genérico "Aceptar").
3. **Comparar por `shift_id`, no por usuario** (un cajero puede cerrar y abrir otro turno).
4. **No bloquear duro**: si el otro turno ya cerró o el cajero se fue, alguien tiene que poder cobrar.
5. **Es solo frontend**: `GET /active` **ya devuelve** `shift_id`, `cashier_name` y
   `authorized_by_user_id`; hoy `pendingOrders.reconcile` los descarta
   (`pos/src/lib/stores/pendingOrders.ts:206-230`). Habría que agregar `ownerShiftId` / `ownerCashierName`
   al store y usarlos en la tarjeta + el wizard. Testeable con un helper `isForeignOrder(order, myShiftId)`.

**Gap de auditoría asociado**: **quién cobró no se guarda**. `collected_by_name` existe solo en el
schema de respuesta (`dispatches.py:936`, tomado del JWT); `dispatch_payments` no tiene `created_by` y
`dispatches` solo `authorized_by_user_id`. Propuesta: columna **`collected_by_user_id`** en `dispatches`
(o `dispatch_payments`) + migración. Sin eso, "¿quién cobró?" solo se responde revisando `journalctl`.

### 3. Contratos de crédito: 7 contratos operativos (solo datos)

| # | Contrato | Tipo | Vehículos |
|---|---|---|--:|
| 1 | UDAF | NO_INDEFINIDO | 34 |
| 2 | SUBZONA GUAYAS | NO_INDEFINIDO | 622 |
| 3 | SUBZONA AZUAY | NO_INDEFINIDO | 15 |
| 4 | CENTRO DE SALUD | NO_INDEFINIDO | 2 |
| 5 | GAD JESUS MARIA | NO_INDEFINIDO | 1 |
| 6 | INDUSTRIAL CAÑAS | **INDEFINIDO** | 10 |
| 7 | GAD MOLLTURO | NO_INDEFINIDO | 3 |

- **Ningún contrato tenía cupos por producto** ⇒ toda venta a crédito se bloqueaba con *"El producto no
  está asignado al contrato de crédito"* (`validate_credit_dispatch`). Se cargaron **9999.99 por producto**
  en los 7 (el tope real lo pone el cupo total del contrato).
- Placas cargadas por lote desde los archivos del usuario (**619 vehículos creados** solo para SUBZONA
  GUAYAS). `credit_contract_vehicles` con `date_from = hoy` y sin `date_to` ⇒ vigentes desde el mismo día.
- **INDUSTRIAL CAÑAS pasó a `INDEFINIDO`** (ente privado): sus despachos nacen `PENDING_PAYMENT`, **sí**
  consumen secuencial y **sí** generan factura individual al cobrar (método **CREDITPR**).
- `TEI1377` se reasignó de INDUSTRIAL PESQUERA SANTA PRISCILA a SUBZONA GUAYAS (tenía 0 despachos).
- Auditoría posterior: **0 vehículos con dueño distinto al titular del contrato**, 0 placas duplicadas o
  con variantes, 0 placas en dos contratos.

### Deploy v0.46.3 — DESPLEGADO en Naranjal el 2026-12-07 20:50

Commit `7bf8a7a`, tag **`v0.46.3`** (en `origin`). Ventana aprovechada con la estación sin clientes
(**0 despachos activos**, 0 ventas en los 5 min previos). Respaldo previo:
`powerfin_gas_20261207_203930.sql` (2,4 MB). **Solo backend + nginx**: el bridge, el POS y el Admin
no se tocaron (no cambiaron). `alembic current` sigue en `c9d0e1f2a3b4` (sin migraciones).

| Archivo | Fix |
|---|---|
| `pos_backend/app/api/dispatches.py` | `from sqlalchemy import select, text` — `complete_dispatch_by_pump` daba **`NameError: name 'text' is not defined`** (500) y dejaba muerto el fallback "celular apagado / PAY_IN sin orderId" |
| `pos_backend/app/services/key49_service.py` | Elimina el fallback silencioso `rate=15.0` y el `RATE_CODE_BY_PERCENT.get(pct, "2")` que caía a 12 % en silencio. Un `tax_rate` ausente o sin código **falla explícito**. Agrega 14 % → código `"3"` |
| `pos_backend/app/services/auth_service.py` | `authenticate_user` ahora exige **`is_active`**: un usuario desactivado ya no entra al POS ni al Admin |
| `scripts/estacion.sh` | **Rate limiting de login** por IP (`limit_req_zone` en `/etc/nginx/conf.d/powerfin-auth-ratelimit.conf`, 15 rpm + burst 5) en los dos vhosts. De paso se corrigieron 2 defectos del template: una línea del bloque `/bridge/` que se generaba pegada y un comentario con backticks que el shell ejecutaba |

**Verificado después del deploy**
- `pos-backend` activo desde **20:50:29**; `/health` → `{"status":"ok"}`; **0 tracebacks** en el journal.
- **`complete-by-pump` ya responde 200** (`{"status":"ok","detail":"no hose found"}` con bomba 99) — antes 500.
- Login POS y Admin → **401** con credenciales falsas (endpoint sano); ráfaga de 12 intentos → **5×401 y luego 429** (rate limit activo).
- POS `:443` → 200, Admin `:8443` → 200, `fusion-bridge` **UP** con `fusionConnected: true` y los 6 surtidores `IDLE` (no se reinició).
- Tests antes de desplegar: **660 passed** (suite completa, 6m52s).

**Pendiente de esta ventana**: una **venta real** (autorizar → despachar → cobrar → ticket) para
confirmar el flujo completo y el SRI. `DEBUG=true` se dejó como estaba (decisión del usuario).

### v0.46.4 — el Admin ahora se identifica por estación (2026-12-07 21:02)

El panel de PAUTE y el de Naranjal eran **idénticos**: mismo `<title>` hardcodeado y el mismo
`commercial_name` (“NEOGUAYAS”) en las dos bases. Ahora `AdminShell.svelte` toma
**`company_info.city`** (lo único que ya difiere: `NARANJAL` / `PAUTE`) y con eso:

- **título de la pestaña** → `Powerfin GAS · NARANJAL — Admin` (vía `<svelte:head>`);
- **badge de color** bajo el logo (Naranjal verde esmeralda · PAUTE azul cielo · estación nueva → color
  estable derivado del nombre);
- topbar móvil → `NEOGUAYAS · NARANJAL`.

**No se tocó `commercial_name`** a propósito: ese valor **se imprime en el ticket**
(`locationName`) y aparece en los reportes PDF/Excel, así que cambiarlo habría alterado documentos.
La factura electrónica no lo usa (el nombre va por el tenant de Key49).

Desplegado solo el **Admin** (`npm run check` 0 errores · `npm run build` OK). Sin cambios en POS,
backend ni bridge. Para verlo hay que **recargar el panel** (corre como `npm run dev`).

### v0.46.5 — el nombre de la estación en la apertura de turno (2026-12-07)

La fila **Estación** de la pantalla de apertura de turno mostraba **`NEOGAS`** en todas las
estaciones. No era configurable: era el **default del schema**
(`UserResponse.location_name: str = "NEOGAS"`) y el login **nunca lo enviaba**, así que el literal
ganaba siempre — aunque `company_info.commercial_name` ya decía `NEOGUAYAS`.

Fix: `POST /api/pos/auth/login` ahora lee `company_info` y manda
**`commercial_name · city`** (helper `_location_name` en `app/api/auth.py`):

- Naranjal → **`NEOGUAYAS · NARANJAL`**
- PAUTE → **`NEOGUAYAS · PAUTE`**

Si no hay fila de empresa devuelve cadena vacía y el POS muestra `—` (antes inventaba `NEOGAS`).
El default del schema pasó a `""` y el POS cambió `?? '—'` por `|| '—'` (una cadena vacía no la
atrapaba el nullish coalescing). Tests: 2 nuevos en `test_api_auth.py`.

### Otros pendientes detectados hoy

- [ ] **`fusion-bridge` loguea ~1.048 WARN/día de "Unhandled event (new Wayne event type?)"**, todos del
      **tráfico interno de la consola Fusion**, no nuestro: `REQ_GET_SALE_DETAIL` y
      `REQ_PAYMENT_CLEAR_SALE` con `TY=MOD_TICKET`, `PM=0`, `PTY=SSF_TRANS_PAY_TYPE_AUTOMATIC`. El bridge se
      suscribe a `ALL` y no reconoce esos eventos, así que los grita como WARN (también el
      `RES_PAYMENT_CLEAR_SALE` con `MSG=SSF_TRANS_PAY_ERROR_SALE_ALREADY_CLEARED`). **No afecta la venta**
      (la venta 254 se cobró y facturó normal), pero ensucia el log y esconde WARN reales. Fix sugerido:
      bajar esos eventos conocidos a DEBUG o filtrarlos en `FusionEventHandler`.
- [ ] **`npm run build` del POS emite un aviso de CSS** (`Expected identifier but found "-"`,
      `css-syntax-error`) del minificador sobre clases de Tailwind con valores arbitrarios. El build
      termina OK; revisar cuando se toque el frontend.

- [ ] **PAUTE: el Admin está publicado en internet** (`https://neoguayas-paute.apx5.com/` sirve el panel y
      `/api/admin/auth/login` responde sin restricción). El rate limiting del `estacion.sh` **no** lo cubre
      porque PAUTE tiene su propio vhost y no hay SSH desde desarrollo. Restringir a LAN/Tailscale como
      Naranjal, o aplicar el `limit_req` a mano.
- [ ] `datago_enabled = false` en Naranjal (la API key ya es real) → el POS obliga a registrar el cliente
      a mano.
- [ ] `product_cost_history` vacío en Naranjal → el dashboard de utilidad sale sin margen (falta el CSV
      de costos del ERP, como los 59 registros de PAUTE).
- [ ] Usuarios de prueba activos en Naranjal: `desp1`, `desp2` y `dramos` (id 16, duplicado de `dramos1`).
- [ ] `authorization_number` de los puntos de emisión sigue en el placeholder `1234567890` (no lo usa
      ningún servicio: en electrónica el número de autorización **es** la clave de acceso).
- [ ] Despachos cancelados **consumen secuencial** (huecos legítimos en la numeración).

---

## 📌 Resumen de la sesión 2026-12-06 (v0.45.6 → v0.46.1)

**Formas de pago con semántica propia + limpieza de la BD de Naranjal para arrancar operación real.**
Última versión: **`v0.46.1`** · **NEOGUAYAS NARANJAL desplegado en `v0.46.1`** (2026-12-06 22:11) ·
**PAUTE sigue en `v0.40.10`**.

**Despliegue en Naranjal (2026-12-06 22:11)**: `backend + frontend + admin` (sin bridge, no cambió).
Respaldo previo `powerfin_gas_20261206_221049.sql`. Esquema en `c9d0e1f2a3b4`. `CREDITPU` y
`CREDITPR` activos con `is_counter_payment = false`. Health: backend/POS/admin 🟢; el FusionBridge
sigue **DEGRADED (503)** porque el Wayne no está conectado (`fusionConnected: false`) — es previo al
despliegue, no lo causó. Ver "Pendientes".

| Versión | Qué entró | Dónde |
|---|---|---|
| **v0.46.0** | **Formas de pago: dos preguntas, dos campos.** `payment_methods.is_counter_payment` (¿se elige a mano en caja?) + `credit_contract_type` (`INDEFINIDO`/`NO_INDEFINIDO`). Motivo: `is_active` hacía dos trabajos y costó dos incidentes — una venta en efectivo marcada como “CRÉDITO SERCOP” (no entra a caja → cierre con sobrante) y en PAUTE **35 facturas de sector público como TARJETA** ($1.144,88) y 1 como EFECTIVO. Migración `c9d0e1f2a3b4`. El POS filtra los botones y resuelve el crédito por tipo de contrato **sin fallback** (`utils/credit-method.ts`); `POST /collect` valida método ↔ contrato (422); `/active` devuelve `contract_type` para multi-dispositivo; Admin con los dos campos. **PAUTE: activar `CREDITPU`/`CREDITPR` (Paso 6b de `docs/ACTUALIZACION.md`).** | backend + POS + admin |
| **v0.46.1** | **Cuadre de caja: transferencia recibida contada dos veces (solo visualización + ticket).** `_compute_shift_summary` sumaba `INCOME + TRANSFER_IN` en `income` y además reportaba las transferencias aparte; el POS, al imprimir el cierre, sumaba `cash_income + cash_transfers_in` → **TOTAL EFECTIVO del ticket inflado**. Ahora `income` = solo `INCOME`, la transferencia entra una vez en el nuevo `total_cash` (backend, fuente única) y el POS no recalcula. `receipt-data` devuelve `total_cash` (antes la reimpresión imprimía `$0.00`). Misma corrección en reportes y `scripts/ventas_turno.sql`. | backend + POS |
| **v0.46.2** | **El bridge dejó de reconectar para siempre (bug de overflow).** `(long) Math.pow(2, attempts) * 5_000L` desborda el `long` en el intento ~55 → delay negativo → `vertx.setTimer` lanza y **el loop de reconexión muere**. Naranjal estuvo **18 h `DEGRADED`** con el Wayne encendido: el POS mostraba “Sin conexión con Fusion Bridge”. Fix: `reconnectDelayMs()` saturado (tope 60 s) + 5 tests de regresión. Desplegado en Naranjal 22:52 → `fusionConnected: true`. | fusion-bridge |
| — | **BD de Naranjal limpiada** (167 filas de prueba): 27 despachos, 43 movimientos de caja, 11 turnos, 12 personas, 13 vehículos, 1 contrato. Catálogo intacto. Respaldo CSV en `backups/naranjal_limpieza_20261206_195254/` (gitignored). Quedó en 0 personas → **el POS no puede vender hasta migrar clientes**. | producción |

**Pendientes de la próxima sesión**

- [x] **Personas y vehículos MIGRADOS (2026-12-06)**: **17.001 personas** + **18.151 vehículos**
      desde `clientes_neoguayas_naranjal_final.xlsx` (ERP). Script idempotente
      `scripts/migrate_persons_vehicles.py`, detalle en `docs/MIGRACION_CLIENTES.md`.
      66 vehículos omitidos (su identificación no existe / no valida): `backups/vehiculos_sin_dueno.csv`.
      1 RUC duplicado fusionado. **Email y teléfono NO se migraron** (placeholders del ERP) y por eso
      el POS mostrará "Datos faltantes" en cada venta — no bloquea, pero es un toque extra.
- [ ] **FusionBridge DEGRADED en Naranjal** (`fusionConnected: false`, health 503): revisar la
      conexión TCP con el Wayne en `192.168.0.20:3011`. Sin eso no se puede despachar.
- [ ] Naranjal: `company_info.sri_environment` está en **1 (PRUEBAS)** → debe ser `2`.
- [ ] Naranjal: punto de emisión con serie **`666-777`** y `current_sequential = 23` → resetear a 1 y poner la serie real (no hay facturas emitidas).
- [ ] Naranjal: `key49_api_key` es el literal `"key49_api_key"` (placeholder).
- [ ] Usuarios de prueba activos: `desp1`, `desp2`, `dramos` (id 16, duplicado de Diego Ramos).
- [ ] Deuda: `payment_method_id == 1` = efectivo hardcodeado en 6 consultas + POS (ver `docs/FORMAS_DE_PAGO.md` §7).
- [ ] PAUTE: ventana `v0.40.10 → v0.46.0` (backend + **fusion** + frontend) y activar los dos métodos de crédito.

---

## 📌 Resumen de la sesión 2026-12-02 (v0.43.0 → v0.45.5)

**Todo lo de hoy está desplegado y verificado en NEOGUAYAS NARANJAL. PAUTE sigue en `v0.40.10`, intacto.**
Última versión: **`v0.45.5`** · `main` y tags en `origin`.

| Versión | Qué entró | Dónde |
|---|---|---|
| **v0.43.0** | **Clientes del exterior**: `PAS` (SRI 06) y `EXT` (SRI 08, genérico). Sin dígito verificador, **sin consulta a DATAGO** (`external_lookup_skipped`). Se eliminó el *fallback* silencioso a cédula en Key49 (`UnsupportedIdTypeError`). Migración `b7c8d9e0f1a2` (`persons.id_number` 13→20). | backend + POS |
| **v0.44.0** | **Colores fijos por producto** en las tarjetas del POS (Eco verde · Diésel naranja · Súper beige). | POS |
| **v0.44.1** | Admin bloqueado por Vite (*“Blocked request”*): `allowedHosts` por estación vía `VITE_ALLOWED_HOSTS` + acción nueva `estacion.sh <est> hosts`. | admin + scripts |
| **v0.44.2** | Runbook de PAUTE reescrito para el salto real `v0.40.10 → v0.44.1` (+ preflight de `psycopg2`). | docs |
| **v0.45.0** | Crédito de sector público: método por **código** (`CREDITPU`), no por nombre; ticket con **`DESPACHO: {{order_id}}`**. | POS + bridge |
| **v0.45.1** | Cola del ticket: crédito público ya no promete factura del SRI → *“SE FACTURA EN EL CONSOLIDADO DEL CONTRATO”*. | bridge |
| **v0.45.2→v0.45.3** | Interlineado: `ESC 3 0` → `ESC 3 24` (sin efecto) → **`ESC 2`** (default del equipo), que sí se obedece en la 3nStar RPT004. | bridge |
| **v0.45.4** | Sin línea en blanco antes de las separadoras y sin líneas de relleno `.` en el bloque de firma. | bridge |
| **v0.45.5** | `CAJERO` en las reimpresiones (`/shifts/{id}/dispatches` no devolvía `cashier_name`) + espacio real para la firma con `[FEED n]`. | backend + bridge |

**Estado de las estaciones**

| | Versión | Notas |
|---|---|---|
| **Naranjal** | `v0.45.5` | POS corre `npm run dev` (sin build) · impresoras en `192.168.0.21:9100` · `CREDITPU` activado · `key49_enabled=false` a propósito · `datago_enabled=false` |
| **PAUTE** | `v0.40.10` | **sin tocar**. Ventana pendiente: ver `docs/ACTUALIZACION.md` (falta `ssh-copy-id` + filas `datago_*` + `psycopg2` en el venv) |

**Pendientes para la próxima sesión (impresión)**

- [ ] `PRECIO SIN SUBSIDIO` / `SUBSIDIO: $0.0000` se imprimen aunque no haya subsidio → hacerlos
      condicionales (el motor ya soporta `{#price_without_subsidy}` / `{#subsidy_amount}`).
- [ ] Los **7 `.` finales** ahora cuestan ~2 cm de papel con `ESC 2` → evaluar bajarlos a 4.
- [ ] Ajustar el espacio de firma si hace falta (`[FEED 3]` → `[FEED 4/5]`).
- [ ] Evaluar **perfil por impresora** (`dispensers.printer_profile`) para que cada modelo tenga su
      fuente/interlineado sin tocar código (Font A quedó descartado por tamaño).

**Otros pendientes vivos**

- [ ] **PAUTE**: ventana de actualización (bloqueantes y orden en `docs/ACTUALIZACION.md`).
- [ ] Facturación con `08` + DNI: **probar una venta real** cuando se habilite Key49 en Naranjal
      (verificar antes que el tenant no esté en PRUEBAS).
- [ ] `docs/KEY49-INTEGRATION-GUIDE.md` (guía vieja) quedó desfasada: manda `docs/key49/`.
- [ ] Alta de cliente exige **email** también para EXT/PAS; Key49 solo pide el nombre → decidir.
- [ ] `license_plate` (ANEXO 12) y `X-Idempotency-Key`: fase aparte, decisión ya tomada de no tocarlo.
- [ ] Deuda de códigos quemados: «efectivo = `payment_method_id == 1`» en `shifts.py`, `cash.py`,
      `admin/reports.py`, `admin/dashboard.py` y POS; propuesta: columna `is_cash` +
      `credit_contracts.payment_method_id`.

## 🆕 Interlineado del ticket: 3nStar RPT004 imprimía ilegible (v0.45.2) — 2026-12-02

**Síntoma**: en la impresora **3nStar RPT004** la letra del ticket salía muy chica y las líneas
pegadas; el mismo ticket en otra impresora (clon tipo "Logic…") se veía legible.

**Causa**: `TemplateRenderer` enviaba `ESC M 1` (**Font B**, 9×17 puntos) y **`ESC 3 0`**
(interlineado **0**: avanza solo la altura del glifo). Era una decisión de la Fase 10b para ahorrar
papel. El RPT004 es un emulador ESC/POS **fiel** (80 mm, 203 dpi, 576 puntos/línea) y obedece; los
clones tolerantes ignoran Font B o recortan el interlineado a un mínimo, y por eso "se veían bien".
Configurar la impresora no sirve: nuestros bytes fijan fuente e interlineado **después** de sus
valores por defecto.

**Decisión**: cambiar **solo el interlineado** (no la fuente).

**Medición real (hoja de calibración enviada a la impresora)**: la RPT004 **ignora `ESC 3 n`**.
Los bloques con `ESC 3 0`, `ESC 3 24` y `ESC 3 30` salieron **idénticos** (letras montadas); el bloque
con **`ESC 2`** salió **legible**; Font A (`ESC M 0`) quedó **demasiado grande**. Conclusión: se usa
**`ESC 2`** (default del equipo) y **no** se impone un pitch. Constante única: `LINE_SPACING`.
Aplica a los 3 documentos.

**Verificación**: tests de bytes (FusionBridge **79**): el ticket sale con `ESC 2` y ya no con
`ESC 3`, en ticket de combustible, movimiento de caja y cierre de turno. **Desplegado solo en Naranjal**; PAUTE
queda intacto hasta su ventana.

**Ajuste fino (v0.45.4)** tras ver el primer ticket real: se quitó la **línea en blanco antes de cada
separadora** (con `ESC 2` el salto natural ya deja aire; antes se sumaban los dos) y se eliminaron las
**líneas de relleno `.`** del bloque de firma (FIRMA / RECIBIDO POR / CEDULA), que existían para
simular interlineado cuando el pitch era 0. Tests: FusionBridge **81**.

**v0.45.5**: (a) espacio real para la firma con el tag `[FEED n]` (`ESC d n`) → `[FEED 3]` antes de
`FIRMA:`, sin puntos visibles; (b) en la reimpresión el ticket salía con **`CAJERO:` vacío** porque
`GET /api/pos/shifts/{id}/dispatches` **no devolvía `cashier_name`** (el `TURNO` sí estaba bien). Se
agregó el campo al payload, tomado del dueño del turno. Tests: backend **645**, FusionBridge **83**.

**Pendiente si aún se ve chico**: pasar a Font A (`ESC M 0`) obliga a bajar `COLUMNS` de 50 a 42–48
(Font A da 48 columnas y las separadoras se envolverían), y conviene el perfil por impresora
(`dispensers.printer_profile`) para no tocar código por modelo.

## 🆕 Crédito de sector público: ticket decía TARJETA + N° de despacho (v0.45.0) — 2026-12-02

**Síntoma**: en Naranjal, una venta con **contrato público** (`NO_INDEFINIDO` → `PENDING_BULK_INVOICE`)
imprimía `FORMA DE PAGO: TARJETA CREDITO/DEBITO`, y el ticket **no tenía ningún número de despacho**.

**Causa (dos capas)**:
1. En `payment_methods` de Naranjal existían los 9 métodos de PAUTE, pero **`CREDITPU` (CREDITO
   SERCOP) y `CREDITPR` (CREDITO DIRECTO) estaban inactivos**; el POS solo recibe los activos
   (`config.py` filtra `is_active`), así que no había ningún método de crédito disponible.
2. El POS resolvía el método del crédito público **por nombre**
   (`m.name.includes('CREDITO')`), y *"TARJETA CREDITO/DEBITO"* hacía match → grababa `payment_method_id=4`
   (evidencia: despachos 14, 16 y 18 de la placa `ABC123` en Naranjal).

**Arreglo**:
- Dato: `CREDITPU` activado en Naranjal.
- POS: `publicCreditMethodId` se resuelve por **código exacto** (`CREDITPU`, respaldo `CREDITPR`);
  **se eliminó el fallback por nombre**. Si no existe, queda 0 (no usa un método de caja).
- Ticket: el renderer ahora soporta el condicional `{#order}` y la plantilla por defecto imprime
  `DESPACHO: {{order_id}}` (el backend ya enviaba `fuelData.orderId`). El `{/order}` va **solo en su
  línea**: `skipConditional` arrastra lo que comparta línea con el cierre y rompería el bloque
  `{#invoice}` siguiente.
- Tests: FusionBridge **74** (3 nuevos: muestra/oculta el despacho y no rompe la factura), POS **90**.

**Decisión del usuario**: **no** tocar el backend (no se agregó validación de que el crédito público
use el método de crédito). Los despachos de prueba se borran, no se corrigen.

**Cola del ticket (v0.45.1)**: una venta de crédito público decía *"DOCUMENTO CON VALIDEZ TRIBUTARIA /
DESCARGA DE FACTURA EN www.sri.com.ec"* aunque **no emite factura individual** (va en el consolidado).
Ahora hay un condicional `{#bulk}`: si `isBulkInvoice` → imprime
*"CREDITO SECTOR PUBLICO / SE FACTURA EN EL CONSOLIDADO DEL CONTRATO"* y **no** promete factura; si hay
factura individual → la cola de siempre. **Bug de paso encontrado y corregido**: `{/subsidy_amount}`
compartía línea con el bloque siguiente, y `skipConditional` lo arrastraba, así que
*"DOCUMENTO CON VALIDEZ TRIBUTARIA"* **nunca** se imprimía (solo salía la línea de descarga del SRI);
el subsidio casi nunca está presente. Regla: **cada etiqueta de cierre va sola en su línea**. FusionBridge **77** tests.

**Deuda anotada (pregunta del usuario: «¿cada forma de pago nueva exige tocar fuentes?»)**: agregar
un método **no** requiere código (el `sri_code` viaja desde la BD a Key49 y el POS lo lista desde
`system_config`), **pero** hoy hay dos semánticas quemadas:
- **«efectivo = `payment_method_id == 1`»** en `shifts.py` (2), `cash.py` (2), `admin/reports.py` (2),
  `admin/dashboard.py` (2) y en el POS (`SaleWizard` recibido/vuelto, 2 puntos). Un segundo método de
  efectivo no se contaría y el vuelto no se calcularía.
- **crédito por código** (`CREDITPU`/`CREDITPR`) en el POS.
  Propuesta para otra fase: columna `is_cash` en `payment_methods` y `credit_contracts.payment_method_id`
  (ya estaba en la lista de pendientes) → nada quemado en los fuentes.

## 🆕 Admin bloqueado por Vite (`Blocked request`) — v0.44.1 — 2026-12-02

El Admin de Naranjal no abría por dominio: `admin/vite.config.ts` traía
`allowedHosts` **hardcodeado con los hosts de PAUTE**, y Vite (≥5.4.12 / 6.x) rechaza cualquier
`Host` no declarado. El POS no lo sufría porque se usa por **IP** (Vite siempre permite IPs y
localhost).

**Arreglo**: la lista se compone con los valores de PAUTE como respaldo **+ `VITE_ALLOWED_HOSTS`**
(coma-separada), en `admin/` y en `pos/`. Nueva acción:

```bash
./scripts/estacion.sh <estacion> hosts    # escribe el drop-in de systemd desde la ficha
```

Escribe `/etc/systemd/system/{pos,admin}-frontend.service.d/allowed-hosts.conf` con
`Environment="VITE_ALLOWED_HOSTS=<PUBLIC_HOST>,<SERVER_LAN>,localhost,127.0.0.1"`, recarga systemd y
reinicia ambos. Idempotente. Documentado en `docs/INSTALL.md` §9.3.

**Verificado en Naranjal**: `https://neoguayas-naranjal.apx5.com:8443` → 200
(`<title>Powerfin GAS - Admin</title>`) y `https://neoguayas-naranjal.apx5.com` → 200, sin
“Blocked request”. Por IP sigue igual.

**Dos cosas detectadas en el camino**
- `apply_file` **no verificaba el `tee`**: si el directorio del drop-in no existía, `tee` fallaba y
  el script igual decía “aplicado”. Corregido (aborta) y `action_hosts` hace `mkdir -p`.
- **Para el túnel de Cloudflare**: el vhost tiene `allow 192.168.0.0/24; deny all;`. Las peticiones
  de `cloudflared` llegan desde `127.0.0.1` → **403**. Habrá que agregar `allow 127.0.0.1;` al
  publicar el dominio (pendiente, no se tocó).

## 🆕 Colores fijos por producto en el POS (v0.44.0) — 2026-12-02

**Pedido**: en la selección de producto las tarjetas deben ir pintadas por combustible —
**Eco = verde**, **Diésel = naranja**, **Súper = beige / blanco hueso**.

- Utilidad nueva `pos/src/lib/utils/grade-theme.ts`: `gradeTheme(grade_id, grade_name)` devuelve
  `{card, title, sub, dot}`. Clasifica por **código y nombre**, normalizando acentos y mayúsculas,
  porque el mismo combustible se llama distinto por estación (`ECO_PAIS` en PAUTE, `EXTRA-ECO` en
  Naranjal, `Súper`/`SUPER`). Lo que no reconoce queda con la tarjeta gris de siempre.
- Aplicado en `SaleWizard` (paso «Seleccione el combustible») y en la página legacy
  `new-dispatch`. El **nombre del grado siempre se imprime** y hay un punto de color: el color no
  es la única señal (daltonismo / impresión en blanco y negro).
- `DispenserCard` **no** se tocó: sus colores indican **estado** de la pistola, no producto.
- También: fix de `scripts/estacion.sh` — la asignación `TARGETS=""` descartaba la variable de
  entorno y redesplegaba los 4 componentes (reinició el bridge sin necesidad en el deploy del
  2026-12-02). Ahora `TARGETS="${TARGETS:-}"`; sigue funcionando por argumentos posicionales.

## 🆕 Clientes del exterior: tipos PAS y EXT (v0.43.0) — 2026-12-02

**Pedido**: en NARANJAL hay muchos clientes de Perú con **DNI** (sin cédula ni RUC). El
DNI **no se valida** ni se consulta el API externo, pero sí hay que capturar nombre,
dirección, correo y teléfono.

**Decisión**: dos tipos genéricos, cuatro pestañas en el POS — **Cédula · RUC · PAS · EXT**.
`EXT` es el cajón único para todo documento extranjero que no sea pasaporte (DNI de
Perú/RENIEC, CPF de Brasil, RUC extranjero), así no se gana una pestaña por país.

| `id_type` | Validación local | Consulta externa | Código SRI |
|---|---|---|---|
| `CED` | módulo 10 | Sercobaco | `05` |
| `RUC` | estructura + registro | SRI | `04` |
| `PAS` | solo formato 3-20 alfanum. | **no** | `06` |
| `EXT` | solo formato 1-20 alfanum. | **no** | `08` |

**Lo que se hizo**

- `id_validation.py` + espejo `id-validation.ts`: `pasaporte_error()` / `ext_error()`
  (sin dígito verificador: Key49 confirmó que el SRI solo mira longitud) y
  `requires_external_lookup()` (solo CED/RUC).
- `persons/lookup`: para PAS/EXT responde `found:false` +
  **`external_lookup_skipped: true`** con aviso explícito, **sin ninguna petición**. Es
  distinto de `external_lookup_disabled` (config) y de `external_lookup_failed` (caída).
- `key49_service`: `ID_TYPE_MAP` ahora es `CED→05, RUC→04, PAS→06, EXT→08` y se eliminó el
  **fallback silencioso a `05`**: un tipo desconocido lanza `UnsupportedIdTypeError`, el
  despacho queda `sri_status='FAILED'` con mensaje accionable y **no se envía nada**. Ese
  fallback era el que perdía facturas (Key49 responde *Invalid identification for type 05*).
- POS: componente `IdTypeTabs` con las 4 pestañas, reusado en las 4 pantallas (búsqueda,
  registro, re-captura, cambio de titular) + validación en vivo y `maxlength` por tipo.
  En «Cambiar facturación» (modo cobro) si el cliente no existe ahora se puede
  **registrar en línea** en vez de quedar en un callejón sin salida.
- Migración `b7c8d9e0f1a2`: `persons.id_number` 13 → **20** caracteres (pasaportes y
  documentos del exterior). `id_type` sigue en `varchar(5)`; el downgrade se niega si hay
  filas de más de 13 caracteres (no trunca en silencio).
- Tests: backend **644** (15 nuevos en `test_foreign_identification.py`, 6 en
  `test_id_validation.py`), POS **85** vitest, `svelte-check` 0 errores.

**Fuera de alcance por decisión del 2026-12-02** (no reabrir sin pedido explícito)

- **`license_plate`** (tag `<placa>` del ANEXO 12): se sigue mandando la placa solo en
  `additional_info.placa`. La guía nueva de Key49 dice que eso **no cumple** el requisito
  del SRI en facturas de combustible — el usuario revisará la normativa antes de
  implementarlo.
- **`ZZZ9999`**: no se toca código. Se creará un vehículo con esa placa y el despachador
  cambia el titular de facturación con la cédula del cliente real.
- **`X-Idempotency-Key`**: hoy la clave incluye un `timestamp`, así que la idempotencia de
  Key49 no protege; nos cubre el `409 DUPLICATE_DOCUMENT` (que ya linkea el documento
  existente). Deuda anotada, sin cambios.
- **Factura global del sector público y notas de crédito**: quedan en manos del
  Powerfin ERP (cada ente público tiene sus reglas).

**Pendiente de esta misma tanda**

- [ ] Probar una factura real con `08` + DNI en el ambiente correcto (⚠️ verificar que el
  tenant de Key49 **no** esté en PRUEBAS — pasó el 2026-11-30 con el error SRI 35).
- [ ] `docs/KEY49-INTEGRATION-GUIDE.md` (la guía vieja) quedó desfasada: no conoce `08` ni
  `license_plate`. La fuente autoritativa es **`docs/key49/`**. Marcar la vieja como
  obsoleta o eliminarla.
- [ ] El alta de cliente en el POS exige **correo** también para EXT/PAS; Key49 no lo exige
  (solo el nombre). Decidir si se relaja.

## 🆕 DATAGO parametrizado + firewall LAN + pgcrypto en NARANJAL — 2026-12-01 (v0.41.0)

**Consulta de identidad (Sercobaco/SRI) fuera del código**

- El proveedor **migró de Bearer JWT a `X-API-Key`** y el perfil `ALL` → `BASIC`. El JWT viejo
  quedó **revocado** (401): por eso la consulta no funcionaba pese a tener `exp` válido hasta 2027.
- Todo se lee de `system_config` en cada consulta: `datago_enabled`, `datago_api_key`,
  `datago_base_url`, `datago_endpoint_profile`, `datago_timeout_seconds`.
- `datago_enabled=false` → **cero peticiones** (medido: 1.7 ms) y el POS cae a registro manual
  con aviso visible. `401/403` = fallo de credencial explícito (nunca “no existe”).
- `scripts/limpiar_ids_invalidos.py` ya no lleva el token: exige `DATAGO_API_KEY` en el entorno.
- Verificado en Naranjal: cédula inexistente → `IdentityNotFoundError`; RUC real → nombre+dirección.
- ⚠️ **PAUTE**: insertar las 5 filas `datago_*` antes de desplegar este backend, o la consulta
  quedará deshabilitada (SQL en `docs/IDENTITY_API.md`).

**PAUTE — actualización pendiente (documentada, sin ejecutar)**

- Corre ≈ `v0.40.10`. Lo que falta es **solo backend**: no hay migraciones ni cambios de Java.
- **Bloqueante**: insertar las 5 filas `datago_*` en `system_config` (con la API key nueva) **antes**
  del deploy; sin ellas la consulta de identidad queda deshabilitada (degradación visible).
- También pendiente: la llave SSH de la máquina de desarrollo no está autorizada en PAUTE
  (`ssh-copy-id`) → `deploy-to-server.sh` no puede subir nada por esa vía.
- Runbook completo y rollback: **`docs/ACTUALIZACION.md` → «PAUTE — pendientes para la próxima ventana»**.

**Operación de la estación**

- Firewall por LAN (`80/443/8443`) + `80 → HTTPS`; los celulares tenían el marcador viejo
  `:5173` (dev server). Ver `docs/estaciones/neoguayas-naranjal/BITACORA.md`.
- `pgcrypto` instalado en las dos bases: el script de alta de usuarios del ERP
  (`crypt(pin, gen_salt('bf'))`) ya funciona. Mejor forma: una sola sentencia (INSTALL §6.4).
- Sigue bloqueante: **6/6 surtidores en `CLOSED`** (energía/cableado de `COM40/41/42`).

## 🆕 Sucursal NEOGUAYAS NARANJAL — red, consola, topología y BD local validadas — 2026-11-25/26

Sucursal nueva **en instalación**. **No se tocó el código del proyecto** (no corresponde versión
nueva). Todo el detalle operativo vive en **`docs/estaciones/neoguayas-naranjal/`** — empezar por
`FICHA.md` y `BITACORA.md`.

**Hecho**

- Consola Wayne Synergy detectada en **`192.168.0.20`** (IP fija cambiada el 2026-11-26; antes
  `192.168.10.20`), en la **LAN definitiva `192.168.0.0/24`** (la Cudy `192.168.10.0/24` fue
  temporal) y con `.20` **reservada en el DHCP**. Firmware
  **`Rel-5.21.1`**. Configuración leída completa: **6 pumps / 10 pistolas / 3 grados /
  3 tanques**, loops `COM40` (1-2), `COM41` (3-4), `COM42` (5-6).
- Parametrización: **`ATO` 0 → 300**, precios reales (**SUPER 5.489** desde 2026-11-26; EXTRA-ECO 3.124 ·
  DIESEL 3.063), `Retries=4` / `ZeroSale=NO`, y **sin límites de venta** (`MXAM=0`,
  igual que PAUTE — confirma que `0` es *sin límite*).
- **Armario físico #3 = pumps 5 y 6**: pasó de `ST=ERROR` (ramal `COM42` sin respuesta:
  el puerto abría y escribía, el surtidor no contestaba) a **`ST=IDLE`**. Las 4 pistolas
  aceptaron preset de prueba (`ST=AUTHORIZED` → vuelta limpia a `IDLE`), sin necesidad de
  Método B. Tras desconectar y reconectar los armarios el 2026-11-26 **volvieron a `IDLE` solos**.
- Las transacciones heredadas de la placa (`AM=1.00` y `25.00`) se limpiaron a `0.00`, pero
  **reaparecieron al reconectar** como `10.02` y `27.52` → el Fusion relee los montos almacenados
  en la placa del surtidor en cada conexión. El usuario confirmó que son **ventas del sistema
  anterior**: no se limpian, se marcarán cuando empiecen las ventas de prueba u oficiales.
- **Los 3 ramales y los 3 armarios validados el 2026-11-26**: `COM40` = pumps 1-2 (**diésel**,
  `HN=1`) · `COM41` = pumps 3-4 (**gasolina** SUPER+EXTRA-ECO, `HN=2`) · `COM42` = pumps 5-6
  (EXTRA-ECO+DIESEL, `HN=2`). Los tres reconocidos en `IDLE` sin intervención.
  → Estructura: **3 armarios · 6 pumps · 10 pistolas** (2+4+4), que cuadra con la config del Fusion
  → en BD serán **3 `dispensers`** y **10 `hoses`**.
- Al **desconectar** un armario sus pumps pasan a `CLOSED` (deja de sondearse el ramal) y
  **conservan el último `AM`**.

**Aprendizajes que ya están en la documentación del proyecto**

- `docs/FUSION_PROTOCOL.md` → **`SUBSCRIBE|ALL` es obligatorio**: con suscripciones individuales
  el Fusion no emite eventos de forma confiable (el preset se ejecuta pero el cliente no ve nada).
- `docs/FUSION_PROTOCOL.md` → `REQ_PUMP_CLEAR_PRESET` **limpia el `AM` presentado** (sirve para
  transacciones heredadas sin conocer el `SA`).
- `docs/CONFIGURACION_WAYNE.md` → el **`ATO` de producción es `300`**, no `180`.

**Pendiente próxima jornada**

- [x] ~~Mapear `HO → GR` levantando cada pistola~~ → **hecho 2026-11-26: 10/10 pistolas verificadas
  contra el display del surtidor, sin cruces** en los tres armarios.
- [x] ~~Definir lados A/B~~ → **A = izquierda, B = derecha** (visto desde la isla), confirmado en los 3.
- [ ] Cablear los ramales `COM40` (pumps 1-2 DIESEL) y `COM41` (pumps 3-4 SUPER + EXTRA-ECO).
- [ ] Servidor de la estación + BD propia (`powerfin_gas_naranjal` ya existe en local) + bridge con
  `FUSION_IP=192.168.0.20` + POS/Admin.
- [ ] Impresoras de isla: no están en la red → `dispensers.printer_ip` sigue `NULL`.
- [ ] Definir establecimiento y punto de emisión SRI de Naranjal (`emission_points` hoy es placeholder).
- [ ] Decidir el código del grado 2 (`ECO_PAIS` vs `EXTRA-ECO`): viaja a la factura del SRI.
- [ ] Formas de pago de la estación (hoy 3 genéricas; PAUTE tiene 8 con códigos de caja del ERP).

**BD local de pruebas** (`localhost:5433`, PostgreSQL 13)

- Base **`powerfin_gas_naranjal`** creada con las 13 migraciones al día y sembrada con la topología
  real: 3 `dispensers`, 10 `hoses`, precios vigentes, `dispatch_types` y `system_config`.
- Script reproducible: **`pos_backend/seed_naranjal.py`** (idempotente).
- Auditoría contra PAUTE (solo lectura): **misma revisión Alembic `a1b2c3d4e5f6` y esquema idéntico
  de 30 tablas**; `dispatch_types`, `roles`, `products`, `grades` y `price_lists` coinciden.
- Key49 y los tres loops SRI quedan **en `false`** a propósito (no debe emitir comprobantes).

**Prueba de campo con el Synergy real (2026-11-26)**

- Se descartó el simulador: el bridge se conectó al **Fusion real** (`192.168.0.20:3011`).
- **3 despachos completados y cobrados** (uno de $5.00 y dos de $1.00), cantidades y precios correctos
  (`0.326 gal × 3.063 = 1.00`, `1.601 gal × 3.124 = 5.00`).
- El **4to despacho quedó atascado**: el combustible salió pero **nunca llegó `NEW_TRANSACTION`** y la
  bomba quedó en `FUELLING` (ver bug 1).
- Se registró un **depósito de caja de $200**, que dejó el saldo del turno en **−198** y destapó el bug 2.

## 🐛 Bugs detectados en la prueba de Naranjal — corregir en casa

Ninguno es exclusivo de Naranjal: son bugs **preexistentes** que PAUTE no toca habitualmente porque
requieren casos de borde (saldo negativo, turno abierto, bomba que no cierra la transacción).

### Bug 1 — La bomba queda en `FUELLING` y el despacho nunca se completa

**Síntoma**: sale combustible, el dashboard sigue en "Despachando", el despacho queda
`AUTHORIZED` con `$0.00`.

**Evidencia** (bridge log, 2026-11-26 12:43): preset → `AUTHORIZED` → `STARTING` → `FUELLING`, y
después **ningún `NEW_TRANSACTION`**. La bomba siguió en `FUELLING` indefinidamente.

**Causa**: el Fusion sólo emite la transacción cuando la bomba la cierra (normalmente al **colgar la
pistola**). Si se pulsa STOP o se deja la pistola fuera del colgadero, la transacción queda abierta.

**Agravante nuestro**: `dispatch_cleanup.py` sólo limpia huérfanos cuando la bomba ya volvió a
`IDLE` (`ORPHAN_AGE_IDLE=120`). Con la bomba en `FUELLING` **el barrido nunca dispara** → el despacho
queda `AUTHORIZED` para siempre y la pistola bloqueada (409 en el siguiente despacho).

**Posible arreglo**: detectar `FUELLING` sostenido sin `NEW_TRANSACTION` (p. ej. > 5 min) y
(a) intentar `REQ_PAYMENT_CLEAR_SALE`/`REQ_PUMP_CLOSE`, o (b) marcar el despacho para revisión
manual en el Admin en vez de dejarlo colgado. **Nada silencioso**: si no se puede cerrar, avisar.

### Bug 2 — "Resumen de Turno" queda en blanco cuando el saldo es negativo

**Evidencia**: `GET /api/pos/shifts/1/cash-summary` → HTTP 200 pero
`"current_balance": "-198.0"` **como string**, mientras el resto son números.

**Causa raíz**: `DecimalFixMiddleware` (`pos_backend/app/main.py:34`) usa
`re.compile(r'"(?:0|[1-9]\d*)(?:\.\d+)"')`, cuya regex **no admite el signo menos**. Un Decimal
negativo serializa como `"-198.0"` y no se convierte → el frontend hace
`summary.current_balance.toFixed(2)` sobre un string → `TypeError` → Svelte deja la pantalla vacía.

**Por qué no se ve en PAUTE**: el saldo del turno siempre da positivo. **Pero es latente**: cualquier
**faltante** de arqueo produce negativos → misma pantalla en blanco.

**Arreglo**: agregar `-?` a la regex (`r'"-?(?:0|[1-9]\d*)(?:\.\d+)"'`) y, por las dudas, hacer
`Number(...)` defensivo en el `fmt()` de `cash/summary/+page.svelte`.

### Bug 3 — Reimpresión del recibo de turno devuelve 500 si el turno está abierto — RESUELTO (v0.42.4)

**Evidencia**: `GET /api/pos/shifts/1/receipt-data` → 500.

```
pydantic ValidationError: closed_at — Input should be a valid datetime, input=None
  app/api/shifts.py:338  →  CloseShiftResponse(...)
```

**Causa**: el schema `CloseShiftResponse` exige `closed_at: datetime`, pero un turno **abierto** lo
tiene en `NULL`. El endpoint se usa desde `history/+page.svelte` (reimprimir recibo).

**Arreglo (v0.42.4)**: el endpoint devuelve **409** con mensaje explícito —«El turno sigue abierto:
no hay recibo de cierre para reimprimir. Cierra el turno primero.»— en vez de 500. Se hizo en el
endpoint, no en el schema: un turno abierto **no tiene** recibo de cierre, así que relajar
`closed_at` habría inventado un dato. También cubre el estado inconsistente `status=CLOSED` con
`closed_at=NULL` (seguía reventando). El POS ahora muestra el `detail` real del backend
(`errorDetail()` en `powerfin.ts`) en vez de un texto genérico.

**Alcance**: bug **latente de API**, no de UI. En PAUTE no se dispara: la pantalla de historial solo
ofrece «Reimprimir cierre de turno» cuando el turno está `CLOSED` y el turno de respaldo también se
filtra por `CLOSED` (`history/+page.svelte:33,337`). Apareció llamando el endpoint a mano durante la
validación de la BD local de Naranjal.

**Tests**: `pos_backend/tests/test_api_shift_receipt.py` (5): abierto → 409, cerrado → 200 con el
mismo instante de cierre, `CLOSED` sin `closed_at` → 409, turno inexistente → 404, sin token → 401.

---

## 💥 FusionBridge muerto por fuga SSE (OOM) — ventas sin autorizar — 2026-11-21 — RESUELTO (v0.40.10)

Aplicado en producción el **2026-11-21 18:41** (`powerfin-gas deploy-fusion`).
Detalle técnico: `docs/FUSION_BRIDGE.md` → *«SSE — ciclo de vida de las suscripciones»*.

**Síntoma**: desde ~17:40 no se autorizaba ningún despacho. El POS mostraba errores de
comunicación al preseleccionar y los despachadores cancelaban. **17 despachos cancelados
entre 17:40 y 17:46** ($0 cobrados). Inmediatamente después, la pista siguió vendiendo con
el sistema ya recuperado.

**Qué pasó realmente**:

- El `fusion-bridge` **se quedó sin heap** (`OutOfMemoryError: Java heap space`, 17:47:24) y
  quedó **vivo con el event loop muerto**: seguía aceptando TCP en `:8090` pero nunca
  respondía. `systemctl` lo reportaba `active` y **`Restart=always` no actuó** porque el
  proceso nunca terminó.
- `curl :8090/health` desde el servidor **no respondía** (timeout); desde Tailscale el puerto
  abría la conexión. El backend (`:8080`) **sí estaba sano** — escucha solo en `127.0.0.1`,
  así que probarlo por Tailscale da `connection refused` y **no** significa que esté caído.

**Causa raíz (fuga de memoria, no un pico de carga)**:

- `SseEventResource.stream()` suscribía a cada cliente SSE al `BroadcastProcessor` del
  `StationEventBus` y **nunca cancelaba la suscripción cuando el cliente se desconectaba**.
- Cada suscripción muerta retenía su `SseEventSink` → `RoutingContext` +
  `Http1xServerConnection` + headers (~30 KB por conexión).
- El `EventSource` del POS (`pos/src/lib/api/bridge.ts`) reintenta cada ~3 s mientras no hay
  red, y cada recarga/reapertura del POS abre una conexión nueva → **~1.000 conexiones
  fugadas por día**.
- Con 36 días de uptime: **35.516** contextos HTTP retenidos y heap al **100 %**
  (261.085 K / 262.144 K). Además cada `broadcast` recorría todas las suscripciones muertas.

**Evidencia recolectada antes de reiniciar** (para repetir el diagnóstico sin heap dump):

```bash
curl -m 5 http://127.0.0.1:8090/health            # no responde → colgado
J=/usr/lib/jvm/java-21-openjdk-amd64/bin
$J/jcmd <pid> GC.heap_info                        # used ≈ total → 100 %
$J/jcmd <pid> GC.class_histogram | head -25       # QuarkusResteasyReactiveRequestContext ×35.516
ss -tn | grep ':8090' | head                      # CLOSE-WAIT con Recv-Q de 400 KB–1,2 MB
journalctl -u fusion-bridge | grep -B2 OutOfMemory
```

**Fix desplegado**:

- `fusion-bridge/.../sse/SseEventResource.java`: registro `Map<SseEventSink, Client>` con la
  suscripción de cada cliente; se **cancela** al cerrarse el sink, al fallar un `send`, o al
  registrarse uno nuevo sobre el mismo sink. Barrido + heartbeat `PING` cada 30 s que purga
  los sinks muertos (RESTEasy reporta la desconexión de forma asíncrona).
- El evento `PING` es ignorado por el POS: `bridge.ts` solo escucha eventos con nombre
  (`addEventListener`), no usa `onmessage`.
- 71/71 tests del bridge pasando; JAR verificado por md5 en producción.

**Endurecimiento operativo en el servidor** (no vive en el JAR, ver `scripts/systemd/`):

- `fusion-bridge-watchdog.{service,timer}` + `scripts/fusion-bridge-watchdog.sh`: cada 60 s
  consulta `/health`; **2 fallos consecutivos → `systemctl restart fusion-bridge`**.
- `MemoryMax=1200M` + `StartLimitIntervalSec=0` en el unit: si vuelve a fugar, el kernel
  mata el JVM y systemd lo reinicia en 10 s (antes quedaba zombi indefinidamente).

**Estado post-deploy (2026-11-21 19:19)**: servicio reiniciado 18:41, `fusionConnected:true`,
heap 160 MB / 1200 MB, sin errores del fix, ventas y tickets normales. Los `WARN
RES_GENERIC_ERROR … SSF_TRANS_ERR_CLSTOP_NOT_STOPPED` del log son **ruido preexistente**
(el Wayne rechaza `CLEAR_STOP` cuando no hay stop activo), no tienen relación con el incidente.

**Pendientes que dejó el incidente**:

- [ ] **Alerta externa de salud**: hoy nadie se enteró hasta que los despachadores se
      quejaron. Falta un chequeo fuera del servidor (Cloudflare/cron externo) que avise
      cuando `/health` del bridge no responda en 5 s. El watchdog reinicia, pero **no notifica**.
- [ ] **`/health` reporta `version: 0.39.4`** (literal en `BridgeHealthResource.java:36`)
      mientras el proyecto va en `v0.40.10`. Debe derivarse de la versión del build
      (`quarkus.application.version` fijado por el tag en CI) en vez de hardcodearse.
- [ ] **Ruido `CLSTOP_NOT_STOPPED`**: el bridge manda `REQ_PUMP_CLEAR_STOP` de más y el
      Wayne responde error. Inofensivo, pero ensucia el log y tapa errores reales.
      Revisar qué camino dispara el `CLEAR_STOP` sin `STOP` previo.
- [ ] **Conexiones SSE por cliente**: considerar exponer `activeStreams` en `/health` para
      detectar acumulación antes de que llene el heap (hoy solo se ve en `jcmd`).
- [x] **`~/.ssh/id_rsa` de la máquina de desarrollo está corrupto** (96 bytes, contiene una
      línea `ssh-ed25519` pegada). **Resuelto 2026-12-16**: se crearon llaves por estación con
      nombre descriptivo (`~/.ssh/NEOGUAYAS_PAUTE` y `~/.ssh/NEOGUAYAS_NARANJAL`) + alias
      `neoguayas-paute` / `neoguayas-naranjal` en `~/.ssh/config`; ambas autorizadas y
      verificadas con `BatchMode=yes`. `id_rsa` corrupto se ignora. Ver `docs/DEPLOY_QUICK.md`.

---

## 🔧 Surtidores 5 y 6 en `CALLING` ("LLAMANDO") — 2026-10-30 — RESUELTO

**Procedimiento documentado: `docs/SOP_DESTRABAR_SURTIDOR_CALLING.md`**

Reporte: los dos surtidores del armario **DIESEL I2** (pump 5 y 6 = hose 7 y 8, `dispenser_id` 3)
quedaron en `CALLING` y no salían de ahí. La isla de diésel estuvo fuera de servicio ~3 h 45 min.

**Diagnóstico (descartado y confirmado):**

- ❌ **No había transacción bloqueada.** El Wayne respondió `SSF_TRANS_PAY_ERROR_SALE_ALREADY_CLEARED`
  a nuestro `CLEAR` y `ST=OK` al `UNLOCK` para las dos ventas (`SA 32090` pump 5 $180,01 y
  `SA 32088` pump 6 $25,00). Totalizadores idénticos y `iaReadPumpLastSale` en `0.000/0.000`
  → **cero combustible despachado sin registrar**, nada que reconciliar.
- ❌ No fue Fusion (reconecta solo, `NRestarts=0`, up desde 2026-10-16) ni FusionBridge.
- ✅ **Era la placa del surtidor** (latch). `CLOSE`+`OPEN` en la consola volvía a `CALLING` en
  **184 ms** (`clearPerpetualCalling` → `[ERROR] → [CALLING]`).
- ✅ **El corte de energía al armario DIESEL I2 (30–60 s) liberó pump 5** (09:48:55 → `IDLE`) y
  volvió a vender diésel con normalidad (09:58 `AUTHORIZED(CALL_WAITING) → FUELLING`).
- ⚠️ **Pump 6**: sin eventos desde 09:23:35 y display encendido en `0.00` (igual que un pump IDLE)
  → **estado congelado en Fusion**, cosmético; se resincroniza reiniciando `fusion-bridge`
  cuando todo esté `IDLE` (manda `REQ_PUMP_STATUS_ID_000`). **No** se reinicia el Fusion.

**Claves para la próxima vez:**

1. `CALLING` = señal del **switch de pistola**, no un bloqueo. **En `CALLING` se puede vender**
   (el preset pasa por `MONEY_PRESET+CALL_WAITING`).
2. Display en `0.00` = pantalla de reposo normal, **no** una venta pendiente.
3. `REAUTH` es solo para `PAUSED`; `STOP`/`CLEAR_STOP` no tocan el latch de llamado.
4. Un pump **sin eventos nuevos** + display normal = estado congelado en Fusion → reiniciar el
   **bridge**, nunca el Fusion.

- [x] SOP creado: `docs/SOP_DESTRABAR_SURTIDOR_CALLING.md`
- [ ] **Pump 6** — reiniciar `fusion-bridge` con todos los surtidores `IDLE` para resincronizar
- [ ] Alerta de `CALLING` > 15 min sin despacho (requiere activación explícita y aprobación)
- [ ] Exponer `REQ_GET_PUMP_SALES` / `REQ_GET_SALE_DETAIL` en el bridge (hoy no existen):
      permiten recuperar el `SA` de una venta sin depender del log ni de la consola Fusion

**Bugs detectados durante el incidente (backlog, sin impacto hoy):**

- [ ] **Handshake de pago frágil** (`pos/src/lib/components/SaleWizard.svelte:642`): es
      fire-and-forget en el navegador, con `.catch(() => {})`, y **se omite entero** si falta
      `collectOrder.fusionSaleId`. La venta `32088` (pump 6, cobrada 06:06:09) **nunca ejecutó el
      handshake**. Además el Wayne ya limpia solo (`SALE_ALREADY_CLEARED`). Fix: persistir
      `fusion_sale_id` + estado del handshake por despacho y ejecutarlo **en el backend con
      reintentos y log del resultado** (nunca en el navegador ni en silencio).
- [ ] **Eventos duplicados en el bridge**: cada evento se procesa dos veces (`New transaction` y
      `completeDispatch body` aparecen duplicados; `/api/dispensers` refleja doble transición).
      Es idempotente por suerte (los `completeDispatch OK` salen con `attempt 1`).
- [ ] **Sesión expirada en medio del cobro**: 3 × `HTTP 401` en
      `POST /api/pos/dispatches/.../collect` (06:08:25–28); al re-loguear se pierde el
      `fusionSaleId` en memoria.

---

## ✅ Dashboard Admin — Utilidad, costos y operación (2026-10-26) — v0.40.0 → v0.40.8

**Estado de producción (2026-10-26):**
- Backend desplegado y migración `a1b2c3d4e5f6` aplicada.
- **59 vigencias ERP** cargadas; **19.625 detalles** con costo congelado.
- **12.383 detalles anteriores al 05-ago** sin costo (utilidad parcial en junio/julio).
- **Admin v0.40.8 desplegado** (KPI de utilidad + fix de cambio de vista);
  dashboard en revisión con el gerente/directivo.
- Incidente resuelto: DBVisualizer dejó una transacción abierta (`idle in transaction`,
  PID 2287751) que bloqueó la migración; se terminó esa sesión, sin pérdida de ventas.

- [x] **Costo de compra con vigencia**: tabla `product_cost_history` (`valid_from` +
      costo neto sin IVA; el “hasta” se calcula con la siguiente fila) y snapshot
      `dispatch_details.unit_cost` al momento de la venta. Si no hay costo para la
      fecha, el bucket queda `utility=null` / `utility_complete=false`, nunca en cero.
- [x] **Gráfica de utilidad por producto** (v0.40.2): una línea por producto
      (Diesel, Súper, Eco País), sin IVA, sin mezclar compra/venta. La versión inicial
      de tres líneas (venta/costo/utilidad) se descartó. Las gráficas de ventas llevan
      la etiqueta “con IVA”; la de margen, “sin IVA”.
- [x] **Admin → Productos → Editar**: historial de vigencias (Desde / Hasta / Costo sin
      IVA / Origen / Nota) y alta/baja de costos. La lista de productos muestra el
      costo vigente.
- [x] **Datos de ejemplo** solo en desarrollo (`scripts/seed_product_costs.py`,
      `source='EXAMPLE'`, desde 2026-06-01). **Producción usa los 59 costos reales del
      ERP** importados el 2026-10-26, no los ejemplos.
- [x] **v0.40.1 — etiquetas con/sin IVA**: las gráficas de ventas dicen “(con IVA)”;
      la de margen dice “(sin IVA)”.
- [x] **v0.40.2 — utilidad por producto**: la gráfica muestra una línea de utilidad por
      producto (Diesel, Súper, Eco País), sin mezclar compra/venta. Se agregó la tabla
      **Utilidad por Día y Producto** en la vista mensual. `gallons-by-period` devuelve
      `net_sales`, `cost`, `utility` y `utility_complete`.
- [x] **v0.40.3 — importador adaptado al CSV real**: acepta `PRODUCT_ID` y resuelve
      duplicados (`average` por defecto; también `last`/`first`/`error`). Dry-run:
      63 filas → 59 vigencias, 4 duplicados (dos compras/día → promedio), 0 errores.
      **Aplicado en producción el 2026-10-26 como `postgres`.**
- [x] **Importar el CSV real del ERP** — **HECHO 2026-10-26**: 59 vigencias
      `ERP` cargadas (4 fechas de doble compra promediadas) y backfill de **19.625
      detalles** desde el 05-ago. Quedan 12.383 detalles anteriores al 05-ago sin
      costo (utilidad parcial en junio/julio). Verificado: utilidad del día
      $51,17 sobre venta neta $1.250,56.
- [x] **v0.40.4 — fix del backfill**: `--since` como fecha y `UPDATE ... FROM
      dispatches d`; aplicado y verificado en producción.
- [x] **Deploy backend + migración `a1b2c3d4e5f6`** — HECHO 2026-10-26.
- [x] **v0.40.5 — utilidad por galón**: la tabla “Utilidad por Día y Producto”
      muestra utilidad total y $/galón por producto (promedio ponderado en totales);
      el tooltip de la gráfica muestra utilidad, galones y $/galón.
- [x] **v0.40.7 — KPI de utilidad**: nueva tarjeta “Utilidad del Día / del Mes / del Año
      (sin IVA)” en la primera fila de KPIs, con margen % o aviso de utilidad parcial.
- [x] **v0.40.8 — fix KPI congelado**: los datos del dashboard pasan a `$state`;
      la utilidad ya cambia con la vista (Día/Mes/Año) y se corrigió el error de
      Chart.js al cambiar de período (`new Chart(null)`).
- [x] **Deploy admin v0.40.8** — HECHO 2026-10-26. Incluye la tarjeta KPI de utilidad
      (v0.40.7) y el fix de reactividad/charts (v0.40.8). En revisión con el
      gerente/directivo.
- [ ] **Revisión con el gerente/directivo** del dashboard de utilidad.
- [ ] **Costos de junio/julio**: si el ERP los tiene, importarlos para completar la
      utilidad histórica (hoy quedan 12.383 detalles sin costo).
- [ ] **Decisión de negocio**: confirmar que “utilidad” = margen bruto (venta neta de
      IVA − costo neto de IVA), sin sueldos, transporte ni merma.

---


## 📅 Reunión comercial — 2026-10-21

- [x] **Hoja de reunión de 1 página A4** — **HECHA** (`comercial/hoja-reunion.html`
      + `hoja-reunion.pdf`): 4 rubros, 4 modalidades con costo a 5 años, tramos,
      red, servicios opcionales, qué incluye/no incluye y contacto. A4 vertical,
      tono claro. Verificado: **1 página**, render revisado, sin cortes; bordes
      de tablas e importes cuadran con el análisis v4.1.
- [x] **Guión de la reunión** — **HECHO** (`comercial/GUION_REUNION.md`, interno):
      45 min con tiempos y frases, apertura con preguntas, recorrido del brochure,
      **bloque de precios en 5 pasos** (costo del problema → 4 rubros → el número
      y silencio → elegir modalidad → límites), 6 objeciones con respuesta corta,
      cierre pidiendo el levantamiento, resguardos (SLA, Key49, movilización,
      plazos, actualización mayor) y cifras de bolsillo.
- [x] **Guión en PDF y versión de bolsillo** — **HECHOS**: `GUION_REUNION.pdf`
      (5 páginas, generado desde el MD con `python3 build-guion.py`) y
      `guion-bolsillo.pdf` (1 página A4: 5 pasos del precio, 6 objeciones, tabla
      de números, cierre, “no decir” y resguardos).
- [ ] **Ensayar el guión en voz alta** con el cotizador abierto (una pasada de
      15 min) y marcar las frases que suenan a lectura.
- [x] **Verificar entregables antes de salir** — **HECHO 2026-10-21**:
      `brochure.pdf` = 12 páginas con p.10 actualizada (y ya en tono claro para
      impresión); cotizador con defaults v4.1 verificados; hoja de reunión = 1
      página.
- [ ] **Tener respuesta o frase de resguardo** para los 5 pendientes que pueden
      salir en la mesa: tarifa/tope de Key49 (3.000 facturas/mes), SLA con
      fines de semana, radio de movilización, costo real de soporte y
      autorización de logos NeoGas/NeoGuayas.
- [ ] **Modo reunión:** cotizador abierto para editar en vivo + un JSON de
      respaldo. Si piden otro inicial o tasa, mostrarlo sin tocar los
      documentos; los cambios del navegador **no** son oficiales.
- [ ] **Si se aprueba un precio:** aplicarlo en `ANALISIS_PRECIOS.md` (§4.1,
      §4.2, §5 y §7), `brochure.html` p.10 + PDF regenerado, `DEFAULTS` del
      cotizador y `README.md`; recalcular la invariante
      `costo5a(financiado) − costo5a(contado) = interés` y el payback (§10).

---

## 🖨️ Comercial (2026-10-21) — brochure en tono claro para impresión

- Portada, página 12 y las **9 bandas de énfasis** ya no tienen fondo negro:
  blanco / gris muy claro con acento rojo. PDF regenerado, **12 páginas**.
- Medición de píxeles oscuros: p.1 **97% → 3,8%**, p.12 **24,9% → 1,9%**,
  p.2 **7,3% → 1,3%**; promedio del documento **~1,7%**.
- Regla para el futuro: no volver a fondos oscuros a página completa; ver
  `comercial/README.md` → “Diseño optimizado para impresión”.

---

## 💼 Comercial (2026-10-20) — precios v4: cuatro rubros

- **Decisión:** reemplazar los “planes” por **cuatro rubros explícitos**:
  1. Instalación, implementación y capacitación: **$1.200** (único)
  2. Precio del sistema (ERP + POS + Admin): **$7.500** (único o financiado)
  3. Soporte mensual y actualizaciones menores: **$175/mes**
  4. Actualizaciones mayores: **20% del sistema ($1.500)** por versión, opcional
- **Por qué:** la v3 seguía mezclando el precio del sistema con el soporte, y
  “Total lista”/“Anticipo” no se entendían sin explicar la fórmula. Además, el
  soporte implícito variaba con el plazo ($237,50 / $141,67 / $93,75) y el plan
  de 48 m vendía soporte bajo costo.
- **Contado:** $8.875 el día 0 (instalación + sistema + primer soporte) y
  $175/mes. Costo a 5 años: **$19.200** ($320/mes equivalente, dentro del rango
  de mercado $150–$500/estación/mes).
- **Financiado (20% inicial + 15% anual — v4.2):**
  - 24 m: $3.166 el día 0 y **$466/mes**; total $13.884
  - 36 m: $3.083 el día 0 y **$383/mes**; total $16.488
  - 48 m: $3.042 el día 0 y **$342/mes**; total $19.116
  - La tasa subió de 12% a 15% el 2026-10-28 (tasa bancaria): al 12% el
    financiamiento perdía ~$220 por venta si el capital costaba 15%. Escenarios
    comparados en ANALISIS §7.5.
- **Redes:** licencia 2.ª–3.ª al 60%, 4.ª–6.ª al 50%, 7.ª+ al 40%; instalación y
  soporte por estación.
- **Benchmark:** SaaS de gasolineras $150–$500/estación/mes; SAP B1 cloud
  $40–$110/usuario/mes; mantenimiento ERP 18–22% de la licencia; POS de pista
  internacional $10.000–$20.000+/sitio.
- **Archivos:** `comercial/ANALISIS_PRECIOS.md` (v4.2), `comercial/brochure.html`
  (p.10 rediseñada), `comercial/brochure.pdf` (12 páginas, regenerado),
  `comercial/cotizador.html` (**v5: parametrizable + JSON**) y `comercial/README.md`.
- **Cotizador v5 (parametrizable, 2026-10-20):** panel “Parámetros de cálculo”
  con todos los valores editables (rubros, % inicial, tasa, plazos, islas,
  tramos por pistolas, descuento de red y catálogo de conceptos adicionales);
  persistencia en `localStorage`; Exportar/Importar JSON por prospecto;
  Restablecer lista v4.2; aviso “parámetros modificados”; validación visible
  (no calcula con datos inválidos); comparación de las 4 modalidades y cálculo
  paso a paso (interno, no se imprime). Sigue siendo un HTML autónomo.
- **v4.1 (misma fecha) — método y horizonte:** el análisis documenta **cómo se
  fijó cada precio** (§5: instalación 15–30% de la licencia, sistema 4,3% del
  margen anual del cliente, soporte 18–22% + hosting + Key49) y separa dato de
  supuesto (§5.6). Se agregó la columna **Costo a 5 años** en brochure p.10,
  análisis §4.2, cotizador y README: el contado es el más barato ($19.200 vs
  $20.184 / $20.688 / $21.216); antes la tabla comparaba 60 meses contra 24/36/48
  y hacía parecer más barato financiar. El **payback** del anexo quedó corregido:
  “0,05% de merma” daba 15 meses, no 6; la cifra para pagar en 12 meses es
  **0,09% del volumen** (~110 gal/mes). Además se acotó “pago mixto” a API (la
  UI envía un solo medio) y el destrabe `PAUSED` a comando `REAUTH` (botón UI
  pendiente).
- **Pendiente:** confirmar tarifa/tope de Key49 (3.000 facturas/mes), SLA con
  fines de semana, radio de movilización, costo real de soporte y autorización
  de logos NeoGas/NeoGuayas.

---

## 🔴 Pendientes (2026-10-16) — destrabe de surtidores en `PAUSED`

- [x] **v0.39.4 — `REQ_PUMP_REAUTH` para destrabar surtidores `PAUSED`** (commit `192c469`).
  Causa raíz: **`PresetOverrun`** — el cliente llega al preset de VOLUMEN, el surtidor se
  sobrepasa y el firmware lo deja en `PAUSED` **sin emitir `EVT_PUMP_NEW_TRANSACTION`**
  → bomba retenida + venta abierta. Único comando que lo libera: `REAUTH` (el firmware
  ejecuta `eaClearPause`). Validado contra hardware real (bomba 5: `PAUSED` → `IDLE` en <5 s).
  **Procedimiento: `docs/SOP_DESTRABAR_SURTIDOR_PAUSED.md`**
  Endpoint: `POST /api/dispatch/reauth {"dispenser_id": <pump 1-8>}` ← número de **pump** del
  Fusion, no el del armario (armario 3 = pumps 5 y 6).
- [ ] **Botón “Destrabar” en el POS/Admin** — verificar que el surtidor esté en `PAUSED` y
  enviar `REAUTH` desde la UI con confirmación. Hoy solo existe el endpoint crudo (curl)
- [ ] **Detección automática de `PAUSED`** con un despacho `AUTHORIZED` asociado → alertar al
  despachador. Cualquier automatismo necesita activación explícita y aprobación (AGENTS.md
  prohíbe fallbacks silenciosos)
- [ ] **`POST /api/dispatch/stop` devuelve falso éxito** — responde `{"status":"STOPPED"}`
  con solo escribir al socket e **ignora** los `RES_GENERIC_ERROR` del Wayne (se loguean como
  `Unhandled event (new Wayne event type?)`). Debe reportar el resultado real al caller
- [x] **Incidente 2026-10-16 cerrado**: bomba 5 destrabada con `REAUTH`; despacho `29504`
  reparado (`12.0620` gal / `$37.36`, coincide con el registro del propio Wayne, Sale Id 28824).
  El cierre a mano de la venta lo hizo el despachador **porque necesitaba la factura** →
  documentado en el SOP como prohibido: con `REAUTH` el flujo normal ya funciona

---

## 🔴 Incidente SRI/Key49 (2026-09-25) — facturas del emisor anterior emitidas por NEOGUAYAS

- **Informe completo:** `docs/INCIDENTE_SRI_2026-09-11.md`
  · **Desglose + acciones:** `docs/incidente_sri_2026-09-11_desglose.csv` (323 filas, columna `accion`).
- El re-clavado masivo del **11/09** (cierre del PLAN_EXPIRED) emitió **233 facturas del
  emisor anterior** (RUC `0190379760001`, serie `001-40x`) **con el RUC de NEOGUAYAS**
  ($2.658,58 base · $398,50 IVA · $3.057,08) → **reversar con nota de crédito**.
- **NO hay duplicado en el SRI** (verificado con `GET`): un solo documento por número.
- Efectos: **154** ventas de NEOGUAYAS quedaron **sin factura propia** (reemitir) y
  **69** ventas del emisor anterior siguen sin facturar. **76** colisiones latentes.
- Caso **22294 corregido** el 2026-09-25 (secuencial nuevo `003-501-000006802`, factura
  propia de NEOGUAYAS).
- **Pendiente:** fix del handler 409 + soporte multi-emisor; payload de `POST /v1/credit-notes`
  (Key49 sí lo soporta); decisión fiscal + credenciales del tenant anterior.
- **Sin cambios en BD salvo el 22294 (autorizado).**

---

## ✅ Acciones ejecutadas (2026-09-21) — v0.39.3

| # | Acción | Resultado |
|---|---|---|
| 1 | **POS: identificación editable en el paso “⚠️ Datos faltantes”** | **HECHO**: cuando el cliente tiene `id_number = NULL` y le faltan teléfono/dirección, el paso `incomplete` mostraba la identificación como **texto fijo (solo lectura)** y `submitIncomplete` era un **no-op silencioso** si el id era NULL → el despachador quedaba atascado. Ahora, si el id es **NULL** se muestra un campo editable (Cédula/RUC + validación en vivo); si ya existe un id válido, sigue **de solo lectura** (condición pedida). Se guarda con `PUT /api/pos/persons/{id}` sobre la **misma persona** (antes `POST /customers` podía crear un duplicado). Errores del backend visibles. 32 de los 197 clientes sin identificación caen en este paso (tienen vehículo y les falta teléfono/dirección) |
| 2 | **Tests** | POS: **77 passed** + `svelte-check` 0 errores. Backend: **548 passed** (+1 test de re-captura conjunta id+contacto en `test_api_identification_guard.py`) |

> Nota: el `readonly` que queda en `SaleWizard` es el del formulario **“Registrar nuevo cliente”** (la cédula ya se validó al buscarla); no aplica al flujo de actualización de clientes existentes.

---

## ✅ Acciones ejecutadas (2026-09-18)

| # | Acción | Resultado |
|---|---|---|
| 1 | **Push a `origin/main`** | Commit `c6cef87` (docs: por qué el SRI autoriza con ID inválido) publicado. `main` == `origin/main` |
| 2 | **Verificar `dispatch 20500`** (`003-502-000002401`, $10,00, VALAREZO PATRICIO) | **RESUELTO**: el reconciler la cerró → `sri_status = NOTIFIED`, `sri_authorization_date = 2026-09-13 22:28:45`, `key49_invoice_id fb801e60-d789-4b7f-a7cd-ae44d72d1f22`. No requiere intervención |
| 3 | **Limpiar RUC temporal de `person_id 10404`** (*Fabián nieves*) | **HECHO**: `UPDATE persons SET id_number = NULL WHERE person_id = 10404` (valor anterior `0104248314001`, RUC inválido). Sin contratos de crédito ni duplicados. El POS pedirá la identificación en su próximo despacho |

| 4 | **Reenvío de las 3 facturas del 17** (`22001`, `22073`, `22074` · $16,79) | **HECHO**: `recover_pending_invoices.py --min-age-hours 0 --execute` → 3/3 finales (1 `AUTHORIZED` + 2 `NOTIFIED`) con clave regenerada a hoy (`18092026…`). Día 17–18 en 0 pendientes |
| 5 | **Prueba Key49 con fecha original** (dispatch `22073`) | **RECHAZADA**: `HTTP 400 INVALID_ISSUE_DATE — Must be today's date`. Herramienta: `scripts/resend_pending_original_date.py`. Confirma que reenviar sin cambiar la fecha es imposible |
| 6 | **v0.39.0 — reintento automático de facturas “nunca enviadas”** | **HECHO**: loop `run_sri_retry_loop`, regeneración de clave al cruzar medianoche, cutoff configurable y fix del filtro `credit_status`. Ver “RESUELTO (v0.39.0)” abajo. 7 tests nuevos (543 en total) |
| 7 | **GAD Paute — 186 despachos marcados como facturados** (facturados en el ERP, no en Key49) | **HECHO**: 181 del lote (`--contract-id 3`) + 5 individuales (`--dispatch-id … --clear-sequential`), todos `credit_status=INVOICED`, `sri_status=AUTHORIZED`, `sri_authorization_date=2026-08-24`, `sri_messages=NULL`. A los 5 se les quitó el `sequential_number` y `access_key` (nunca llegaron a Key49). **0 pendientes y 0 problemas de Paute**; total $11.209,49. Respaldos: `~/.powerfin_backups/facturado_erp_contract3_*.csv` y `…_dispatches5_*.csv`. Script: `scripts/marcar_facturado_erp.py` |

| 8 | **Incidente v0.39.0 (tras el deploy) — el retry facturaba ventas en curso** | **DETECTADO Y MITIGADO**: un despacho recién `AUTHORIZED` nace con `sri_status='PENDING'`, y el retry no exigía `COLLECTED`. Kill switch `sri_retry_enabled=false` en prod. **Sin daño** (0 `AUTHORIZED` con factura). Fix **v0.39.1**: exige `status='COLLECTED'` + edad mínima 120 s. ✅ **v0.39.1 desplegada y `sri_retry_enabled=true`**; loop verificado en prod (log: `23 PENDING invoice(s) older than 72h` omitidas) |

| 9 | **Monitor SRI — solo `COLLECTED` (v0.39.2)** | **HECHO**: el monitor ya no cuenta ventas en curso (`AUTHORIZED` con `sri_status='PENDING'`) ni `CANCELLED` como problemas. 2 tests nuevos (547 en total) |

> Verificado con acceso directo a prod (`100.97.47.123:5432`, `agent_llm`, ver `docs/DB_ACCESS.md`) vía Tailscale.

---

## 📅 PLAN PARA MAÑANA (2026-09-14)

> El objetivo es **cerrar agosto/2026** con el mismo procedimiento que se usó hoy para
> septiembre (`v0.38.0`): reasignar el titular de las facturas rechazadas por identificación y
> reemitirlas **con fecha de hoy** por Key49.

### 1. Facturas de AGOSTO/2026 — pendiente hacer (datos ya medidos)

| Concepto | Valor |
|---|---|
| Facturas con problema | **60** |
| Monto | **$725,24** |
| Rango | 2026‑08‑01 → 2026‑08‑31 |
| Clientes distintos involucrados | **29** |
| ¿Tienen `key49_invoice_id`? | **NO, ninguna (0/60)** → el documento nunca existió en Key49/SRI → **no hace falta anular ni nota de crédito** |
| Causa | `Invalid identification for type 05` (54 facturas, $604,12) y `type 04` (6, $121,12) |
| Resto de agosto | 6.275 `NOTIFIED` + 481 `AUTHORIZED` — sin problemas |

**⚠️ Bloqueante para mañana:** se necesita la **lista de titulares** que va a dar el contador
(los nombres + cédula/RUC). Con la lista se valida que las identificaciones sean válidas
(`app/services/id_validation.py`) y se arma el reparto.

**Reparto propuesto** (equilibrado por monto, mismo algoritmo LPT que hoy): $725,24 entre los
5 titulares de hoy ≈ **$145 cada uno**. Si el contador da más titulares, se reparte entre todos.

### 2. Procedimiento a repetir (ya validado dos veces hoy)

```bash
# 1) respaldo del estado original
#    (dispatch_id, sequential, total, cliente) → /tmp/reasignacion_agosto.tsv

# 2) validar que los titulares tengan identificación válida

# 3) solo cambios de facturación (person_id + sri_status='PENDING' + sri_messages=NULL)
#    ⚠️ NO tocar vehículos ni reasignar placas

# 4) emitir (el script regenera la clave con FECHA DE HOY y reconcilia contra Key49)
cd pos_backend && source venv/bin/activate
DATABASE_HOST=100.97.47.123 DATABASE_PORT=5432 DATABASE_NAME=powerfin_gas \
DATABASE_USER=agent_llm DATABASE_PASSWORD=... PYTHONPATH=. \
  python scripts/recover_pending_invoices.py \
    --dispatch-id …(x60)… --min-age-hours 0 --limit 70 --execute

# 5) verificar en BD (sri_status + key49_invoice_id) y en la API de Key49
#    que el receptor quede correcto en cada documento
```

Notas del procedimiento:
- `--min-age-hours 0` es **obligatorio** (el default 24 omitiría las facturas de días anteriores).
- Las que queden en `CREATED/SIGNED/SENT/RECEIVED` las cierra **solo** el reconciler (120 s).
- Filtro de las candidatas: `sri_status='PENDING'` (por eso hay que ponerlas en PENDING antes),
  `status <> 'CANCELLED'` y `credit_status IS DISTINCT FROM 'PENDING_BULK_INVOICE'`.

### 3. Junio/Julio — los revisa el contador mañana

- **23 facturas, $418,76** (15 de junio + 8 de julio), todas con identificación **válida**.
- `sri_messages` idéntico en todas: `"Referencia Key49 inexistente (404) — se reemitirá"`:
  quedaron marcadas para reemisión en la recuperación del 11/12‑09 y **nadie las reemitió**
  (el mismo agujero del punto 4).
- **No se tocan hasta que el contador decida** (cambiaría la fecha del comprobante a la fecha
  de ejecución).

### 4. Otros pendientes técnicos (no bloquean lo de mañana)

- ~~**Verificar al arrancar:** `dispatch 20500` ... `RECEIVED`~~ → ✅ **RESUELTO 2026-09-18**:
  quedó en `NOTIFIED` con `key49_invoice_id fb801e60-…` y `sri_authorization_date`
  2026-09-13 22:28:45. El reconciler la cerró solo (no requirió intervención).

- ~~**Reintento automático** de `PENDING` sin `key49_invoice_id` ...~~ → ✅ **RESUELTO (v0.39.0)**:
  loop `run_sri_retry_loop` + regeneración de clave al cruzar medianoche + cutoff configurable.
- ~~**Extranjeros sin cédula ni RUC**: decidir Pasaporte (SRI 06) vs Consumidor Final (07).~~ →
  ✅ **RESUELTO (v0.43.0)**: tipos `PAS` (06) y `EXT` (08), sin consulta externa. Ver el
  bloque del 2026-12-02 al inicio de este archivo.
- Tabla de auditoría `dispatch_billing_changes` (hoy `person_id` se sobreescribe y el cliente
  original se pierde; el rastro queda en los CSV de respaldo).
- ~~**RUC TEMPORAL para migración al ERP (limpiar después):** `person_id` **10404** ...~~ →
  ✅ **LIMPIEZA EJECUTADA 2026-09-18**: `UPDATE persons SET id_number = NULL WHERE person_id = 10404;`
  (valor previo `0104248314001`, RUC inválido). `persons.id_type` sigue en `RUC`; el POS pedirá
  la identificación en el próximo despacho de ese cliente.
- **Respaldo de la limpieza de IDs perdido:** el CSV `/tmp/ids_invalidos_backup_*.csv` y
  la tabla `persons_invalid_id_backup` ya no existen (el `/tmp` se limpió y `agent_llm` no
  tiene `CREATE`). `limpiar_ids_invalidos.py` debe escribir el respaldo a una ruta persistente
  (no `/tmp`).
- **¿Por qué el SRI autoriza una factura con RUC/cédula inválido?** Explicado en
  `docs/SOP_REENVIO_SRI_KEY49.md` §5.5 (el SRI valida la *forma* del comprobante, no la
  *matemática* del comprador).

---

## Estado actual (2026-09-13) — v0.38.0

### 📌 Acciones ejecutadas en PRODUCCIÓN hoy (2026-09-13)

| # | Acción | Resultado |
|---|---|---|
| 1 | **Deploy** backend + frontend (`deploy-backend` → `deploy-frontend`) | Migración `5c6d7e8f9a01` aplicada; FusionBridge y Admin **no** tocados. Verificado: `:5173` 200, `:5174` 200, `:8090/health` UP con `fusionConnected:true`, backend vivo tras Nginx |
| 2 | **Factura `003-501-000004859`** (dispatch 21031, nunca enviada, 7 h en `PENDING`) | Reemitida con `recover_pending_invoices.py --dispatch-id 21031 --min-age-hours 0 --execute` → **`NOTIFIED`** (`key49_invoice_id 92bc97d0-…`), autorizada 19:48 |
| 3 | **7 facturas fallidas del día** ($76.45) — titular reasignado y emitidas | **AURACORE SOLUCIONES SAS** (`person_id 10472`, RUC `0195160252001`, **creada**; $56.45) y **VALAREZO PATRICIO** (`person_id 3750`, $20.00) → **7/7 autorizadas**, 6 `NOTIFIED` + 1 `AUTHORIZED`. Respaldo previo: `/tmp/reasignacion_antes.tsv` |
| 4 | **Limpieza de IDs inválidos** (`limpiar_ids_invalidos.py --apply`) | **198 clientes** con `id_number = NULL` (182 cédulas + 16 RUC inexistentes). Respaldo CSV: `/tmp/ids_invalidos_backup_20260914_023929.csv`. Ningún titular de contrato de crédito activo afectado |
| 5 | **Día fiscal 2026-09-13** | **266 facturas, $3.721,05 — 0 fallidas, 0 pendientes de envío** |
| 6 | **12 facturas `FAILED` de septiembre** ($149.51) — reasignadas y emitidas con fecha de hoy | Reparto entre **5 titulares** ya existentes: Justin barahona (`10299`, $35.00) · AURACORE (`10472`, $34.00) · AVILA CEVALLOS (`9321`, $30.00) · VALAREZO PATRICIO (`3750`, $25.50) · SOLIS NARZON (`5254`, $25.01). Ninguna tenía `key49_invoice_id` → no hubo que anular nada. **11/12 finales** (10 `NOTIFIED` + 1 `AUTHORIZED`); 1 en `RECEIVED` (dispatch 20500) que el reconciler cierra solo. Respaldo previo: `/tmp/reasignacion_sept.tsv` · reparto: `/tmp/reparto_sept.sql`. **Septiembre queda en 0 problemas.** |

**Pendiente inmediato del dueño:** avisar a los despachadores que, para los clientes limpiados,
 el POS pedirá la cédula (paso 🪪) — y que **ROMUALDO ONCE (4483)** y **CARLOS CARDENAS (5338)
no tienen vehículo**, así que solo se encuentran con la pestaña **“Por Nombre”**.

**Nota de entorno:** `agent_llm` tiene **lectura/escritura de datos pero NO `CREATE`** en el
schema `public` (por eso el respaldo de la limpieza va a CSV). Tampoco hay SSH desde la máquina
de desarrollo al servidor: los scripts de recuperación se corren contra la BD de producción
(golpean la API de Key49 directamente).

### ✅ Validación de cédula/RUC + el POS obliga a re-pedir la identificación

**Incidente que lo motivó:** el 2026-09-13 se perdieron **7 facturas** ($76.45) con
`Key49 HTTP 400 VALIDATION_ERROR — Invalid identification for type 05`, **después**
de haber despachado y cobrado. Los 6 clientes tenían cédula con dígito verificador
inválido. Causa raíz en 3 capas:

1. **Sercobaco caído** (`No existe un contrato activo...`, desde el 09-12) → el POS
   no puede verificar ninguna cédula.
2. `GET /api/pos/persons/lookup` se tragaba el error y devolvía `found:false` → el
   despachador caía al registro manual **sin ningún aviso** y escribía lo que le decían.
3. **Nadie validaba el dígito verificador.** El POS solo validaba **longitud**
   (`SaleWizard.svelte`, `idValid = length === 10/13`) y el backend nada. Además ya
   había **198 clientes activos con ID inválido**, así que al buscarlos devolvía
   `found:true` y la venta seguía.

**Reglas derivadas con datos reales (no de teoría):**

| Tipo | Regla | ¿Bloqueante? |
|---|---|---|
| Cédula | módulo 10 (provincia 01-24 y 30) | **Sí** — es exactamente lo que aplica Key49. 3.743 IDs ya aceptados por el SRI → **0 falsos negativos** |
| RUC persona natural (3er dígito 0-5) | cédula módulo 10 + `001` | **Sí** — 637/637 RUC naturales aceptados por el SRI la cumplen |
| RUC jurídica (9) / pública (6) | **solo estructura** | **No** — el módulo 11 **no es confiable**: el registro del SRI tiene RUC que lo fallan (CLICK SOLUCIONES 1793200847001 factura normal) y el sistema lineal sobre 90 RUC confirmados es **inconsistente**. Bloquear con él rechazaría clientes reales |
| Existencia en el registro | broker del SRI | **Sí** — es la autoridad para RUC |

**Cambios (pos_backend):**
- **Nuevo** `app/services/id_validation.py` — fuente única de la regla + tests
  (`tests/test_id_validation.py`, 57 casos: IDs reales aceptados y los 6 rechazados del 09-13).
- **Nuevo** `tests/test_api_identification_guard.py` (16 tests) — cubre toda la barrera.
- `POST /api/pos/customers`, `GET /api/pos/persons/lookup`, `GET /api/pos/customers/by-id`
  → **422** con mensaje accionable. El número inválido **nunca se guarda**.
- `POST /api/pos/dispatches` y `POST .../collect` → **422** si el cliente no tiene
  identificación (`id_number IS NULL`) o es inválida. También en `POST .../billing`.
- **`persons.id_number` ahora es nulable** (migración `5c6d7e8f9a01`): `NULL` es el
  estado explícito “identificación no verificada”. El `UNIQUE (id_type, id_number)`
  se mantiene (Postgres permite varios NULL). `downgrade` falla ruidosamente si
  todavía hay NULL.
- `PUT /api/pos/persons/{id}` acepta `id_type`/`id_number` → es el endpoint de
  **re-captura**; valida el dígito, detecta duplicados con **409**.
- `identity_service.py`: se separó **`IdentityNotFoundError`** (el registro responde
  “no existe” → **bloquea**, 422) de **`IdentityProviderError`** (proveedor caído →
  sigue al registro manual **con aviso visible**). Antes ambos eran lo mismo y un RUC
  inexistente podía registrarse a mano.
- `CreateDispatchRequest`/`BillingRequest` aceptan `person_id` (el POS lo conoce desde
  el lookup; necesario cuando `id_number` es NULL, porque `customer_id` ya no existe).
- `emitir_factura_global` (sector público) falla explícito si el cliente no tiene ID.

**Cambios (POS):**
- **Nuevo** `src/lib/utils/id-validation.ts` (espejo del backend) + 36 tests.
  `SaleWizard` y `new-dispatch` ahora validan **checksum con mensaje en pantalla**,
  antes de buscar.
- **Paso Cliente bloqueado**: si el dueño/preferencial/cliente cargado no tiene
  identificación válida, se muestra banner rojo y **“✓ Correcto” queda deshabilitado**;
  el único camino es **“🪪 Ingresar identificación”** (nuevo paso `captureId`), que
  vuelve a pedir el número y hace `PUT /api/pos/persons/{id}`.
- `lookupPerson`, `registerCustomer`, `updatePerson`, `updateDispatchBilling` ahora
  muestran el **`detail` real del backend** (antes un mensaje genérico).
- Aviso visible cuando el proveedor está caído (“no se pudo verificar…”).

**Limpieza de datos:** `scripts/limpiar_ids_invalidos.py` — dry-run por defecto;
`--apply` escribe y primero respalda en `persons_invalid_id_backup`.
Detecta **198 clientes** (182 cédulas inválidas + 16 RUC inexistentes en el SRI).
⚠️ **NO ejecutado**: pendiente de aprobación.

**Tests:** pos_backend **536 passed** (era 461). POS: **77 passed** (era 41) +
`svelte-check` 0 errores.

### ⏳ Pendientes inmediatos (v0.38.0)
- [x] **Ejecutado 2026-09-13**: `scripts/limpiar_ids_invalidos.py --apply` → **198 clientes**
  quedaron sin identificación (`id_number = NULL`). Respaldo: `/tmp/ids_invalidos_backup_20260914_023929.csv`
  (198 filas con `person_id, id_type, old_id_number, name, reason`).
  ⚠️ El respaldo en tabla **no** se pudo hacer: `agent_llm` no tiene `CREATE` en `public` → el
  script ahora **respalda a CSV siempre** (y avisa si la tabla falla).
  Consecuencia esperada: en el próximo despacho de esos clientes el POS mostrará ⛔ y pedirá
  la cédula (paso 4f). 2 de ellos (ROMUALDO ONCE, CARLOS CARDENAS) **no tienen vehículo** →
  hay que buscarlos con la pestaña **“Por Nombre”**.
- Re-emitir las **7 facturas del 09-13** → ✅ **HECHO**: reasignadas a AURACORE SOLUCIONES SAS
  (`person_id 10472`, RUC `0195160252001`) y PATRICIO VALAREZO (`person_id 3750`) y emitidas
  al SRI (7/7 autorizadas, $76.45). Ver commit de docs y memoria.
- Queda pendiente el **backlog de 23 facturas** de junio/julio ($418.76) — decisión fiscal.
- **Sercobaco caído**: escalar el contrato (`No existe un contrato activo`).

---

### ✅ RESUELTO (v0.39.0, 2026-09-18) — Reintento automático de facturas “nunca enviadas”

**Detectado el 2026-09-13** al revisar el comprobante `003-501-000004859`
(orden `OV-20260913124828-174`, dispatch 21031), que estuvo **7 horas pegado** en
`PENDING` con el mensaje *“Key49 no disponible — se reintentará”*.

**Causa raíz:** el reintento de esas filas existe (`retry_pending_invoices`) pero
**ningún scheduler lo llama**. El único loop de fondo (`sri_sync_service`, cada 120 s)
**solo lee** Key49 y **solo** para despachos que **ya tienen** `key49_invoice_id`. Un
`PENDING` **sin** `key49_invoice_id` no lo toca nadie.

> El docstring de `retry_pending_invoices` dice *“Called periodically by the
> scheduler”* — **ese scheduler no existe.** Solo es alcanzable por HTTP
> (`POST /api/pos/dispatches/retry-pending-invoices`, ADMIN/SUPERVISOR).

**Solución implementada (v0.39.0):** nuevo loop de fondo `run_sri_retry_loop`
(`key49_service.py`, cada 300 s) que llama a `retry_pending_invoices()`. Además se
corrigieron tres bugs que lo hacían inútil:

1. **No había scheduler** — el loop no existía.
2. **El filtro `credit_status != 'PENDING_BULK_INVOICE'` descartaba las ventas normales**:
   en SQL, `NULL != 'x'` es `NULL` (no verdadero), así que toda venta con `credit_status`
   nulo quedaba fuera. Ahora usa `IS DISTINCT FROM` (igual que el script de recuperación).
3. **Cruce de medianoche**: reenviar ayer con la clave de ayer es imposible —
   Key49 responde `HTTP 400 INVALID_ISSUE_DATE` (probado). Ahora el reintento **regenera
   la clave de acceso con la fecha de hoy** cuando la guardada no es de hoy (mismo secuencial).
4. **Cutoff**: antes marcaba `FAILED "Vencida"` a las >24 h (las perdía). Ahora las deja
   `PENDING` para reemisión manual, con ventana configurable
   (`sri_retry_max_age_hours`, default 72 h; 0 = sin límite).

**Gates**: `sri_retry_enabled` (default on) y `key49_enabled`. Serializado con un lock de
proceso para que el loop y el endpoint HTTP no emitan dos veces.

**Backlog actual (2026-09-13, verificado): 23 facturas nunca enviadas, $418.76**
(15 de junio + 8 de julio, todas con identificación **válida** — **ninguna fue por
cédula/RUC**). `sri_messages` de todas: `"Referencia Key49 inexistente (404) — se
reemitirá"` → quedaron marcadas para reemisión durante la recuperación del 11/12-09 y
**nadie las reemitió**. Se pueden rescatar con la Opción D del SOP (el script regenera
la clave con la fecha de hoy), pero **cambia la fecha del comprobante → decisión fiscal**.
Además hay **140 despachos de GAD PAUTE** que van por **factura global**, no por aquí.

---

### ✅ RESUELTO (v0.43.0, 2026-12-02) — Extranjeros sin cédula ni RUC

> Se implementaron **PAS** (SRI 06) y **EXT** (SRI 08, genérico para cualquier documento
> extranjero que no sea pasaporte). No se valida el número y no se consulta el registro.
> Detalle al inicio del archivo. Lo que sigue es el análisis original del 2026-09-13.

**Descubierto el 2026-09-13 al revisar el caso de los 198 IDs inválidos.** El bloqueo de
identificación (v0.38.0) deja a un extranjero **sin ningún documento ecuatoriano** sin
forma de cargar combustible: el POS exige Cédula o RUC y no hay pasaporte.

**Estado actual (verificado):**

| Punto | Hallazgo |
|---|---|
| POS | Solo pestañas **Cédula** y **RUC**. Nunca hubo Pasaporte |
| `persons.id_type` | `varchar(5)` → **no cabe** "PASAPORTE" |
| `persons.id_number` | `varchar(13)` — un pasaporte puede ser más largo |
| Datos reales | 9.463 clientes: 7.373 CED + 2.090 RUC, **cero pasaportes** en toda la historia |
| `id_validation.py` | Rechaza todo lo que no sea CED/RUC: *"Tipo de identificación no soportado"* |
| `key49_service.ID_TYPE_MAP` | **Ya tiene** `PASAPORTE → 06` (quedó previsto, nunca se cableó) |
| Puntos de emisión | Solo `doc_type = FACTURA`. **No existe nota de venta** |
| Key49 (guía del proyecto, línea 195 y 927) | `04=RUC, 05=Cédula, 06=Pasaporte, 07=Consumidor Final`; si `id_type=07` el id debe ser `9999999999999` y **esas facturas no se pueden anular** |

**Qué cambió con v0.38.0:** antes el despachador **inventaba** una cédula (10 dígitos al
azar) y la venta pasaba perdiendo la factura — de ahí parte de los 198 IDs basura
(nombres “Mono”, “Rfv”, “Ghv”). Ahora eso se **bloquea en el mostrador** con un mensaje
claro. Es más honesto, pero el turista se queda sin cargar.

> Matiz: un **residente extranjero con cédula ecuatoriana** funciona normal (tiene dígito
> verificador). Solo queda fuera quien no tiene **ningún** documento ecuatoriano.

**Opciones (decidir con el dueño antes de codificar):**

- **A) Pasaporte (SRI 06) — recomendada**
  - Validación: **sin dígito verificador**; solo formato alfanumérico (5–15).
  - `persons.id_type`: usar código `PAS` (cabe en varchar(5)) **o** ampliar la columna.
  - `persons.id_number`: ampliar a `varchar(20)`.
  - UI: tercera pestaña “Pasaporte” en los mismos puntos que Cédula/RUC.
  - Mapear `PAS → 06` en `ID_TYPE_MAP`.
  - Migración + tests: ~1,5–2 h.
  - **Validar antes:** que Key49/SRI acepten pasaporte en una factura de combustible
    (probar en el ambiente de pruebas de Key49 o con una venta real).
- **B) Consumidor Final (SRI 07, `id=9999999999999`)** — cubre a cualquier anónimo, ya
  soportado por Key49 según la guía; **pero** se eliminó a propósito en la Fase 7 y esas
  facturas **no se pueden anular**. Decisión fiscal, no técnica.
- **C) Identificación del exterior (SRI 08)** — la guía del proyecto **no** lo lista
  (solo 04/05/06/07); habría que confirmar con Key49 si lo acepta.

**Antes de codificar:** contar cuántos extranjeros sin documento ecuatoriano se atienden
por semana. Si es ~0, basta con el bloqueo explícito actual; si es frecuente, urge la
opción A.

---

## Estado anterior (2026-09-12) — v0.37.3

### ✅ Fix: ventas anónimas — se exige cliente y no se pierde la placa (v0.37.3)
- **Problema:** 9 despachos `SALE` se crearon sin `person_id` **ni** `vehicle_id` y
  luego fallaron con `Datos insuficientes para factura electrónica`.
- **Causa raíz (2 bugs):**
  1. `dispatch_types.requires_customer = true` para `SALE`, pero el backend **nunca
     lo validaba** en `POST /api/pos/dispatches`.
  2. Si llegaba una `plate` cuyo vehículo no existía y no había `customer_id`, la
     placa **se descartaba en silencio** (`dispatches.py`).
- **Fix:**
  1. **Se valida `requires_customer`.** Si falta el cliente → `422` con mensaje
     claro. Si el `customer_id` no existe → `404`. Si el cliente está inactivo →
     `422` (se usa 422 y no 409 porque el POS mapea todo 409 al mensaje de
     "dispensador en curso").
  2. **Nueva columna `dispatches.plate_raw`** (migración `4b5c6d7e8f90`): la placa
     se guarda **siempre**, aunque no exista el vehículo. Se usa como fallback en
     ticket/recibo, despachos activos, historial y `_get_plate` de Key49.
- **POS:** `new-dispatch` ahora muestra el mensaje real del backend (antes era
  genérico), consistente con `SaleWizard`.
- **Tests:** pos_backend **461 passed** (+5 nuevos: sin cliente, cliente
  inexistente, cliente inactivo, `plate_raw` con vehículo desconocido, CALIBRATION
  anónimo con placa). POS: `npm run check` 0 errores + 41/41 tests.
- **Migración verificada**: `alembic upgrade head` + `downgrade`/`upgrade` OK en dev.
- **Ojo al desplegar:** el deploy corre Alembic (columna aditiva, nullable).

### ⏳ Pendientes (del análisis B)
- **183 `FAILED`** históricos por cédula/RUC inválido (0 auto-recuperables).
  Excel de trabajo para completar datos: `/tmp/backlog_facturas_failed_2026-09-12.xlsx`
  y por cliente: `/tmp/clientes_facturas_con_problema_2026-09-12.xlsx`.
- **9 facturas sin cliente** (Fernando Calle) — irrecuperables desde datos; solo
  ticket físico. Con este fix no vuelve a pasar.
- ~~**228 clientes activos con ID inválido** → falta validar el dígito verificador
  módulo 10/11 al crear/editar cliente~~ → **RESUELTO en v0.38.0** (validación +
  nulabilidad + script de limpieza con respaldo).
- **Sercobaco (cédulas) caído**: `"No existe un contrato activo"` → escalar contrato.

---

## Estado anterior (2026-09-12) — v0.37.2

### 🔴 Incidente Key49 (ambiente PRUEBAS) — DIAGNOSTICADO Y RESUELTO
- **Síntoma:** en Key49 aparecía el error SRI 35 `ARCHIVO NO CUMPLE ESTRUCTURA XML`
  con `additional_info: "El ambiente de la solicitud PRODUCCIÓN no coincide con el
  de ejecución PRUEBAS"`. Ejemplo: factura `003-501-000004663` (dispatch `20705`).
- **Causa raíz:** el **tenant de Key49 estuvo en ambiente PRUEBAS** en ventanas del
  09-11 (~22:43–23:15) y 09-12 (~01:24–07:54) (+2 casos aislados el 09-11). Nuestro
  lado siempre envió correctamente (`company_info.sri_environment=2`, todas las
  access keys con dígito de ambiente `2`). El ambiente lo define el **tenant** de
  Key49, no el API key. Se corrigió solo desde 09-12 ~08:00. **No era bug nuestro.**
- **Evidencia clave:** Key49 **no expone `sri_messages` por API** para estos
  rechazos (llega `[]`), aunque su UI sí muestra el motivo; los docs en `RETRY`
  (retry_count 4-5) sí se reintentan y terminan `NOTIFIED`; el error 35 no.
- **Recuperación:**
  1. Sync de 29 docs stale (27 → `NOTIFIED`, 2 → `REJECTED`).
  2. Key49 reprocesó los rechazados desde su UI.
  3. Re-sync de 39 docs (34 `REJECTED` + 4 `FAILED` + 1 `RECEIVED`) → **todos
     `NOTIFIED`**. Verificado: 0 docs con `key49_invoice_id` en estado no-final.

### ✅ Fix: reconciler SRI cubre TODOS los estados no-finales (v0.37.2)
- **Problema:** `sri_sync_service.py` (cada 120s, `sri_sync_enabled=true`) solo
  tomaba `sri_status='PENDING'`. Cuando Key49 pasaba a `NOTIFIED` estando local en
  `RETRY`/`RECEIVED`/`FAILED`, **nunca se sincronizaba** → 27 docs quedaron stale.
- **Fix:** ahora reconcilia cualquier estado no-final con `key49_invoice_id`
  (incluye `REJECTED`/`FAILED`, para captar un reproceso de Key49).
- **Seguridad:**
  - Sigue siendo **solo lectura** sobre Key49 y **nunca reemite** (no llama a
    `emitir_factura`). No toca el flujo de venta.
  - Cooldown en memoria (`STALLED_RECHECK_SECONDS=3600`): los `REJECTED`/`FAILED`
    se re-consultan máximo 1 vez por hora (evita martillar el rate limit de Key49).
  - Omite el commit si el estado no cambió.
- **Tests:** `tests/test_sri_sync_service.py` 11 tests (era 4). Suite completa:
  **456 passed**. Verificado contra prod: el reconciler **no tiene filas que tocar** hoy.

### ⏳ Pendientes (NUEVOS, separados del incidente)
- **183 despachos `FAILED`** históricos por `Invalid identification for type 04/05`
  (cédula/RUC inválido) + algunos `Datos insuficientes`. Requieren corregir el dato
  del cliente y reemitir. 8 son ≥ 09-10.
- **23 `PENDING` sin `key49_invoice_id`** (15 de 2026-06, 8 de 2026-07) — backlog viejo.
- Mejora opcional: usar `updated_at` de Key49 como `sri_authorization_date` para los
  sincronizados (hoy queda con la hora del sync → infla el KPI "tiempo a autorización").

---

## Estado anterior (2026-09-11) — v0.36.0

### ✨ Nuevo: Módulo Monitoreo SRI/Key49 en Admin (Fase 1 — solo lectura)
- Sección **"Facturación SRI"** (`/sri`) en Admin, con pestañas **Resumen** y
  **Documentos**. Ver `docs/admin/SRI_MONITOR.md`.
- Resumen: KPIs (total, autorizados +% éxito, en proceso, con problemas, tiempo
  a autorización), emisiones por día, problemas por tipo y salud de Key49.
- Documentos: bandeja filtrable (estado, tipo de problema, búsqueda, rango) con
  **export PDF/Excel**.
- Taxonomía de problemas: `NEVER_SENT`, `PENDING_SENT`, `KEY49_FAILED`,
  `INVALID_DATA`, `REJECTED`, `IN_PROGRESS`, `OK`.
- **Feature flag `sri_monitor_enabled`** (default **off**) → el módulo no ejecuta
  consultas hasta activarlo. Activar con
  `PUT /api/admin/system-config/sri_monitor_enabled` `{"value":"true"}`.
- **No invasivo**: 100% aditivo, no toca el flujo de venta ni el POS.
- Tests: **445 passed** (13 nuevos). `admin npm run check` y `build` OK.
- **Fases 2/3 pendientes**: acciones (sync/reproceso en lote, jobs+auditoría) y
  scheduler automático opt-in. Reproceso con cambio de fecha: solo ADMIN, caso
  por caso. `KEY49_FAILED` sigue siendo manual en Key49.

---

## Estado anterior (2026-09-11) — v0.35.7

### 🔴 Incidente Key49 PLAN_EXPIRED (03→11 sep) — RESUELTO
- **Síntoma reportado:** "los Campos Adicionales no llegan" en producción.
- **Realidad:** NO se emitía ninguna factura nueva desde **2026-09-03 15:37**.
- **Causa raíz:** Key49 respondía `HTTP 402` con body
  `{"error":{"code":"PLAN_EXPIRED","message":"Plan expirado"}}`.
  El backend **descartaba el body** y guardaba solo `"Key49 HTTP 402"`, ocultando
  la causa (1.427 despachos afectados).
- **Diagnóstico:** `/tmp/k49_probe.py` arma el payload real con
  `_build_invoice_payload` (BD prod, solo lectura) y hace POST directo a Key49
  mostrando status + headers + body. Probado **con y sin** `RUC Proveedor` → mismo
  `402 PLAN_EXPIRED`. El campo nunca fue el problema.
- **Resolución:** Key49 renovó el plan. Reenvío real del despacho `20458` vía
  `emitir_factura` → `NOTIFIED` (key49_invoice_id `054239f8-…`). XML del SRI confirma:
  `<campoAdicional nombre="RUC Proveedor">0190411826001</campoAdicional>`.
- **Fix:** `_key49_error_message()` captura `code` + `message` + `details`
  (cap 500 chars, columna `sri_messages`) en `emitir_factura` y
  `emitir_factura_global`. 6 tests nuevos en `test_key49_error_message.py`.

### ⏳ Pendiente: recuperación de facturas PENDING (clasificadas)
El conjunto PENDING **no es homogéneo**. Clasificación real (excluye `CANCELLED` y
`PENDING_BULK_INVOICE`):
- **588 ya están en Key49** (`key49_invoice_id` presente) → el estado en nuestra BD
  está desactualizado. **Solo sincronizar** (NO reemitir: duplicaría).
- **1.441 sin factura** → reemitir. Desglose: `2026-07`: 7, `2026-08`: 3,
  `2026-09`: 1.431 (la cola del PLAN_EXPIRED).
- **140 `PENDING_BULK_INVOICE`** (julio, sector público/GAD) → van por factura
  **global**, no individual. Excluidos del script.

Herramienta: `pos_backend/scripts/recover_pending_invoices.py` (DRY-RUN por defecto,
reconciliación contra Key49 por `key49_invoice_id` y `?access_key=`, lotes con
`--limit`, ritmo con `--delay`, modos `--classify-only` / `--sync-existing`).
Regenera el `access_key` con fecha de HOY porque el SRI rechaza fechas pasadas.

Flujo recomendado: `--classify-only` → `--limit 5` (dry-run) → `--limit 5 --execute`
→ `--sync-existing --execute` → crecer lotes.

⚠️ **Requiere aprobación explícita antes de ejecutar en prod** (decisión fiscal:
facturas de ventas de días anteriores quedarían emitidas con fecha de hoy).

---

## Estado anterior (2026-08-20) — v0.35.6

### ✅ Logros de la sesión (20-ago-2026)

#### Fix: reimpresión de ticket respeta fecha/hora del despacho ✅
- Bug: al reimprimir desde Historial, el ticket usaba la fecha/hora del momento de reimprimir
  (`new Date()`) en vez de la fecha/hora original del despacho.
- Fix: `handleReprint()` usa `order.created_at` (el mismo valor que muestra el historial),
  con fallback a hora actual si viniera vacío.
- Mismo patrón corregido en `reprintClose()`: usa `raw.closed_at` (fecha real del cierre).
- Archivo: `pos/src/routes/(pos)/history/+page.svelte`
- Validación: `npm run check` 0 errores + tests 41/41 ✅
- Deploy: `./scripts/deploy-to-server.sh frontend` + `powerfin-gas deploy-frontend`

#### Deploy: 2 IPs de acceso (Tailscale + LAN oficina) ✅
- `deploy-to-server.sh`: default Tailscale `app@100.97.47.123`;
  `./scripts/deploy-to-server.sh <target> local` → LAN `app@192.168.1.25`
- Check de conectividad previo con hint claro si Tailscale está caído
- `docs/DEPLOY_QUICK.md` actualizado con ambas rutas

---

### ✅ Logros de la sesión (05-ago-2026)

#### Fix: SaleWizard — rebote en pantalla de cobro ✅
- Bug: al cobrar con tarjeta/transferencia (requiere comprobante), el botón "Grabar"
  causaba un rebote visual — `confirmed = true` antes del API, luego `false` si fallaba.
- Fix: nuevo estado `collecting` con spinner "⏳ Procesando...", `confirmed` solo tras éxito.
- Botones deshabilitados durante `collecting` para prevenir doble-click.
- Archivo: `pos/src/lib/components/SaleWizard.svelte`
- Deploy: `./scripts/deploy-to-server.sh frontend` + `powerfin-gas deploy-frontend`

#### SRI/Key49 — reconciliación manual ✅
- 34 despachos NOTIFIED verificados uno por uno contra API Key49: todos presentes
- 4 PENDING (polling timeout) actualizados a NOTIFIED con fechas reales
- Resultado: 42 cobrados, 100% enviados a Key49, 0 perdidos

#### Intervenciones manuales en PROD ✅
- Despacho #12450: $62.04 DIESEL recreado (MINERA PIRINCAY) — perdido por corte de energía + cleanup
- Pagos corregidos: #12440 ($26.00) y #12427 ($100.00) de EFECTIVO → TARJETA CREDITO/DEBITO
- 4 PENDING → NOTIFIED sincronizados con Key49

#### Nuevo: Medidores mecánicos (mechanical meters) ✅
- Modelo, API admin CRUD, lecturas vinculadas a turnos
- Páginas POS: captura de lecturas al abrir/cerrar turno
- 2 migraciones Alembic, tests dedicados

#### CODE_REVIEW_FINDINGS.md generado ✅
- Revisión por 4 módulos (pos_backend, fusion-bridge, pos/, admin/)
- 26 hallazgos: 8🔴 alta, 9🟡 media, 9🟢 baja
- Ver documento para detalle completo

---

### ✅ Logros de la sesión (20-jul-2026)

#### Fix: Admin Dashboard — gráficas mensuales sin datos de otros meses ✅
- Bug: pestaña "Mensual", gráficas "Ventas por Día" y "Galones por Día"
  solo mostraban el mes seleccionado; previous/next no aparecían
- Causa: `ComparisonChart.svelte` comparaba etiquetas con nombre de mes
  (`"17 Jun"` vs `"17 Jul"` → null)
- Fix: en modo `monthly`, alineación por número de día; `allLabels` desde
  cualquier dataset (no solo `current`)
- Archivo: `admin/src/lib/components/dashboard/ComparisonChart.svelte`
- Pendiente: deploy a PROD (`./scripts/deploy-to-server.sh admin`)

#### DB_ACCESS.md — IPs duales ✅
- IP principal: `100.97.47.123` (Tailscale, siempre disponible)
- IP respaldo: `192.168.1.25` (LAN, solo oficina)

#### Limpieza: docs/NEXT_SESION.md ✅
- Eliminado — duplicado con typo, desactualizado (v0.23.1)

---

### ✅ Logros de la sesión (19-jul-2026)

#### Fix: close shift guard para despachos sin cobrar ✅
- Bug: turno #130 (Alex Chiriap) cerrado con despacho #7949 sin cobrar → dispensador 2-B bloqueado
- Causa: `close_shift` no validaba despachos COMPLETED pendientes
- Fix: guard en `pos_backend/app/api/shifts.py` — bloquea cierre si hay ≥1 COMPLETED
- Intervención manual: despacho #7949 movido a turno 131 + payment insertado
- Tests: 16/16 ✅

---

### ✅ Logros de la sesión anterior (14-jul-2026)

#### SRI/Key49 — limpieza masiva de facturas electrónicas ✅
- 268 despachos regularizados (polling timeout + Key49 offline + datos inválidos)
- $6,249 en facturas ahora autorizadas por el SRI
- 43 cédulas corregidas (dígito verificador) + búsqueda vía API Sercobaco
- 16 RUCs corregidos con datos reales de clientes
- 4 REJECTED reasignados a GRISBI y enviados
- 1 CONSUMIDOR FINAL → eliminado (no aplica en gasolineras)
- Resultado final: 381 problemas → 0 accionables

#### Fix: PENDING_BULK_INVOICE no consume secuenciales ✅
- Bug: despachos de contratos NO_INDEFINIDO consumían secuenciales al crearse
- Causa: credit_status no se seteaba sin product_id → guard no funcionaba
- Fix: resolver contract_type antes del sequential guard
- 53 secuenciales quemados → vueltos a NULL

#### POS: Resumen de Turno en módulo Caja ✅
- Nueva página `/cash/summary` con desglose completo
- Efectivo, tarjeta, crédito, movimientos, resultado neto
- Botón "📊 Resumen de Turno" en pantalla de Caja
- Backend: `CashSummaryResponse.non_cash_sales` agregado

#### 🔥 Hotfix: dispatch cleanup race condition — incidente MINERA PIRINCAY ✅
- Despacho fantasma localizado en logs FusionBridge: 168.425 gal DIESEL = $539.63
- Despacho #6749 reconstruido en BD (CANCELLED → COMPLETED, $539.63)
- **Fix #1**: cleanup verifica pump status vía FusionBridge antes de cancelar
- **Fix #2**: threshold progresivo — FULL=1800s (30min), MONEY/VOLUME=900s (15min)
- **Fix #3**: completeDispatch reactiva CANCELLED con fuel real + guard anti-colisión
- Auditoría completa: `docs/DISPATCH_AUDIT.md` — 40 guardias mapeadas
- Tests: 404/404 ✅ (7 cleanup tests, 2 nuevos para FULL preset)
- Deploy a producción exitoso

#### Despachos a crédito — sector público + contratos ✅
- `PENDING_BULK_INVOICE` credit_status para contratos NO_INDEFINIDO
- Factura global / liquidación para sector público
- Migraciones: plate 15 chars, PENDING_BULK_INVOICE constraint
- Admin: módulo contracts (listado + liquidación)
- 48 despachos GAD PAUTE vinculados al contrato IC-GADMCP-00049-2026

#### Cleanup automático de despachos huérfanos ✅ (v0.35.0)
- Servicio `dispatch_cleanup.py`: cada 60s cancela AUTHORIZED + $0.00
- Endpoints: `GET /orphans`, `POST /cleanup-orphans`
- 5 tests dedicados
- ⚠️ v0.35.1: thresholds progresivos + verificación pump status

#### Ticket de crédito con firma ✅
- `contractCode` en receipt data (backend → FusionBridge)
- Bloque condicional `{#credit}` en template ESC/POS
- Línea de firma: FIRMA / RECIBIDO POR / CEDULA
- Reimpresión desde Historial incluye `contract_code`

#### Admin Reportes — mejoras ✅
- Columna **Efectivo Actual** en turnos (fórmula: apertura + ventas + ingresos − egresos − depósitos)
- Columnas **Turno**, **Usuario**, **Contrato** en reporte de ventas
- **Galones** en export de ventas
- Formato de fechas corregido (zona horaria Ecuador, UTC-5)
- Formato de moneda en DataTable

#### Bugfixes ✅
- `powerfin-gas`: auto-run alembic migrations on backend deploy
- `powerfin-gas`: chown preventivo antes de builds
- Método de pago crédito: buscar por prefijo `CREDIT` en vez de hardcodear `CREDITO`
- DB: plate VARCHAR(15), credit_status constraint actualizado
- Zona horaria Ecuador en exports (`.astimezone(ECUADOR_TZ)`)

#### Intervenciones manuales en BD
- 48 despachos GAD PAUTE → contrato #3, PENDING_BULK_INVOICE
- #6447: COMPLETED $10.00 → CANCELLED (turno cerrado)
- #6517: restaurado COMPLETED $102.28 (cancelado durante carga)
- #6573: restaurado COMPLETED $57.00 (cancelado por cleanup)
- #6623: cobrado manual (payment_method_id=0 bug)

### 🆕 Próximas tareas

```
🔴 ☐ 0. CODE_REVIEW — Revisar y resolver CODE_REVIEW_FINDINGS.md
   · 26 hallazgos: 8 alta prioridad, 9 media, 9 baja
   · Revisar uno por uno, marcar [x] al resolver o documentar decisión
   · Prioridad #1: posible doble conexión TCP en FusionBridge
   · Prioridad #2: secuencial fiscal se pierde en silencio
   · Prioridad #3: facturación SRI en background sin logging
   · Prioridad #4: token/credenciales hardcodeadas en identity_service.py
   · Prioridad #5: lógica de reactivación duplicada en dispatches.py
   · Prioridad #6: SaleWizard.svelte con lógica de negocio (refactorizar)
   · Ver documento completo: CODE_REVIEW_FINDINGS.md

✅ 1. DEPLOY — al día en **v0.39.2** (frontend + backend). Ver docs/DEPLOY_QUICK.md.
   · Pendiente real de infra: Nginx rate limiting en login + prueba E2E admin → POS.

☐ 2. POS — Mejorar UI del flujo de crédito
   · Pantalla de búsqueda: simplificar botones (muchos causan confusión)
   · Indicador visual persistente de "modo crédito" durante todo el flujo
   · El despachador debe saber en cada paso si está en venta normal o crédito
   · Revisar: botón "Usar crédito del contrato", "No, venta normal", etc.

☐ 2. Admin — sección "Despachos con problemas"
   · Listar despachos en estados anómalos (AUTHORIZED $0.00, COMPLETED sin cobrar)
   · Botones de acción: Cancelar huérfano, Restaurar, Forzar completado
   · Solo ADMIN/SUPERVISOR — evitar intervención SQL manual

☐ 4. Admin — modificar precios de Lista de Precios
   · Pantalla price-lists/[id]: editar unit_price inline en la tabla de items

☐ 5. credit_contracts — agregar payment_method_id
   · Cada contrato sabe con qué método se cobra (sin buscar por código)

☐ 6. Precios programados — cambio automático a las 00:00 horas

☐ 7. Pago mixto (efectivo + tarjeta)
☐ 8. identity_service.py — mover URL y token a system_config
☐ 9. Nginx rate limiting login
```

---

## Configuración del sitio

| Dato | Valor |
|------|-------|
| Estación | NEOGAS |
| Surtidores | 4: 1 SUPER-ECO, 2 ECO, 3 DIESEL, 4 DIESEL |
| ATO Wayne | 180s (próximo cambio a 300s) |
| Cleanup FULL | 1800s (30 min) |
| Cleanup MONEY/VOLUME | 900s (15 min) |
| Cleanup IDLE (empty tank) | 120s (2 min) |
| Contratos | INDEFINIDO (GRISBI), NO_INDEFINIDO (GAD PAUTE) |

## Base de datos

| Dato | Valor |
|------|-------|
| Host (Tailscale) | 100.97.47.123:5432 |
| Host (LAN) | 192.168.1.25:5432 |
| Database | powerfin_gas |
| User (lectura) | agent_llm / AgentLLM123 |
| Ver | docs/DB_ACCESS.md |

## Lecciones aprendidas

- **NUNCA poner `confirmed = true` antes de que el API responda.** Usar un estado
  intermedio (`collecting`, `loading`) para feedback visual. El rebote `true→false`
  confunde al usuario y oculta el mensaje de error.
- **NUNCA cancelar AUTHORIZED $0.00 sin verificar si el surtidor está cargando.**
- **El cleanup service ahora verifica el pump status vía FusionBridge** antes de cancelar.
- **FULL presets (tanqueros) tienen 30 min de threshold** — no 15 min como antes.
- **completeDispatch/reactivate protege contra pérdida de datos** si un cleanup cancela prematuramente.
- **Siempre verificar logs de FusionBridge** (`journalctl -u fusion-bridge`) ante despachos sospechosos.
- **payment_method codes cambian entre entornos** — no hardcodear.
- **Las migraciones Alembic requieren `powerfin-gas migrate-db`** si no se usa auto.
- **`.svelte-kit/output` y `build/` pueden quedar con permisos de root`** — chown preventivo.
