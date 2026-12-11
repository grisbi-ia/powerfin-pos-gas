# Control de sesión y turnos — especificación de implementación

**Estado:** PROPUESTA APROBADA EN SUS DECISIONES · **no implementada** · sin rama.
**Decidido:** 2026-12-10. **A ejecutar en la siguiente sesión de desarrollo.**
**Origen:** incidente del 2026-12-09/10 en NEOGUAYAS NARANJAL (turno fantasma de `opastor`).
**Relacionado:** `docs/MANUAL_OPERACIONES_CAJA.md` (§2.1, §2.6, §3.5, §7, Anexo F) ·
`NEXT_SESSION.md` (entradas del 2026-12-10).

> **Mantenimiento:** este documento se actualiza en el **mismo commit** de cada fase que implemente
> (F1–F4). Al cerrar una fase: marcar lo hecho, mover las decisiones nuevas y actualizar el manual en
> las secciones listadas en §12. Si el código cambia y esto no, el spec miente.

> **Esto no cambia el modelo de caja.** No se toca el cuadre, ni el conteo, ni Key49.
> Cierra un hueco distinto: **la identidad de quien opera el POS**.

---

## 1. Decisiones tomadas (2026-12-10)

| # | Pregunta | Decisión |
|---|---|---|
| 1 | ¿M1 (PIN al abrir turno) activado por defecto? | **SÍ**, en las dos estaciones |
| 2 | Inactividad y turno zombi | **20 min** de inactividad · aviso a las **4 h** · cierre de vacíos a las **12 h** |
| 3 | ¿Cierre automático de turnos vacíos? | **SÍ**, con la guarda «vacío» verificada dentro de la transacción |
| 4 | Terminales por estación | **Hasta el número de islas** (la mayoría de estaciones en Ecuador tiene **4**) → la identidad de terminal (F4) **deja de ser opcional** |
| 5 | ¿PIN por persona o compartido? | **Por persona** |
| 6 | Auditoría: tabla o log | **Solo LOG** (`access_event` en el journal; sin tabla) |
| 7 | ¿M7 (invalidación en servidor) al salir? | **SÍ** |
| 8 | ¿Quién puede forzar un cierre? | **ADMIN y SUPERVISOR**, con motivo obligatorio |

---

## 2. Reglas del proyecto que aplican sin excepción

- **Sin fallbacks silenciosos**: si falta el PIN, si el flag está mal, si el turno no está vacío → error
  visible, nunca «seguir como si nada».
- **Tests en verde antes de versionar** (backend `pytest` + POS `vitest` + `svelte-check`), tag por fase.
- **Deploy solo con orden explícita** del humano, estación sin clientes en patio.
- **Todo mensaje de UI en español.**
- La documentación (`docs/*.md`) en español; código y commits en inglés.

---

## 3. Modelo de datos (migraciones)

| Migración (id propuesto) | Cambio | Fase |
|---|---|---|
| `d1e2f3a4b5c6_shifts_close_reason_notes` | `shifts.close_reason VARCHAR(20)` NULL · `shifts.close_notes VARCHAR(300)` NULL | F2 |
| `e2f3a4b5c6d7_users_token_version` | `users.token_version INTEGER NOT NULL DEFAULT 0` | F3 |
| `f3a4b5c6d7e8_shifts_terminal_code` | `shifts.terminal_code VARCHAR(20)` NULL (se llena al abrir desde F4) | F4 |

**`close_reason`** valores válidos: `MANUAL` (cierre normal), `FORCED` (M3 con `force`), `AUTO_EMPTY`
(M5). Sin `CHECK` en BD para no bloquear valores futuros; validar en el servicio.

**Nota**: hoy `CloseShiftRequest.notes` se acepta y **se descarta** (no existe columna). Esta migración
arregla eso: `close_notes` persiste el motivo.

---

## 4. Flags de configuración (`system_config`)

| Clave | Tipo | Default en código | Valor operativo | Fase |
|---|---|---|---|---|
| `pos_require_pin_on_open` | bool | **`false`** (ver §7.1) | **`true`** | F1 |
| `pos_pin_max_attempts` | int | `5` | `5` | F1 |
| `pos_pin_lock_minutes` | int | `15` | `15` | F1 |
| `pos_idle_logout_minutes` | int | `20` | `20` (`0` = desactivado) | F2 |
| `shift_zombie_warn_hours` | int | `4` | `4` | F2 |
| `shift_zombie_autoclose_hours` | int | `12` | `12` | F2 |

Todos se exponen en `GET /api/pos/config` (mismo patrón que `max_cash_in_hand`,
`pos_backend/app/api/config.py:220-250`). Los del backend (`shift_zombie_*`) los lee el servicio.

> **Por qué el default en código es `false` y el operativo `true`:** si el backend sale primero y el
> valor por defecto fuera `true`, **nadie puede abrir turno** hasta que llegue el frontend. El código
> arranca permisivo y la activación es un paso explícito del runbook (§8).

---

## 5. Contratos de API

### 5.1 `POST /api/pos/shifts/open` (modificado)

```jsonc
{
  "opening_cash": 0,
  "notes": "",
  "meter_readings": [],
  "pin": "1234",            // nuevo, opcional en el esquema
  "force": false,           // nuevo
  "force_reason": null,     // obligatorio si force=true
  "terminal_code": null     // desde F4
}
```

| Caso | Código | `detail` |
|---|---|---|
| OK | `201` | — (como hoy) |
| Ya hay turno abierto | **`409`** | `"Ya tienes un turno abierto (#24, desde el 09/12 21:59). Ciérralo antes de abrir otro."` |
| Flag ON y falta PIN | **`422`** | `"PIN requerido para abrir turno"` |
| PIN incorrecto | **`401`** | `"PIN incorrecto"` |
| Demasiados intentos | **`429`** | `"Demasiados intentos. Reintente en 15 minutos."` |
| `force` sin motivo | **`422`** | `"El cierre forzado exige un motivo"` |
| `force` sin rol | **`403`** | `"Solo un administrador o supervisor puede forzar el cierre"` |

**`detail` es string** (no objeto) para no tocar `errorDetail()` del POS
(`pos/src/lib/api/powerfin.ts:21-33`), que hoy resuelve string y array de validación.
El POS sabe si puede ofrecer «forzar» por `auth.user.role`.

### 5.2 `POST /api/pos/auth/logout` (nuevo, F3)

`204`. Incrementa `users.token_version`. Requiere token válido. Idempotente.
El POS lo llama en el logout y **no** bloquea la salida si falla (limpia el cliente igual).

### 5.3 `GET /api/admin/shifts/anomalies` (nuevo, F2)

Requiere `require_permission("reports", "read")`. Devuelve turnos `OPEN` con
`last_activity_at`, `age_hours`, `is_zombie`, `can_autoclose` (vacío + antigüedad), `dispatch_count`,
`cash_movement_count`, `user_name`, `terminal_code`.

### 5.4 `POST /api/admin/shifts/{id}/close` (nuevo, F2)

Cierre auditado (ADMIN/SUPERVISOR). **Recalcula el cuadre** con `_compute_shift_summary` y aplica la
misma regla del modelo (`shortage = total_cash` si esperado > 0). Nunca pone los ceros en silencio.
Guarda `close_reason='FORCED'` + `close_notes` + quién lo hizo.

---

## 6. Las medidas

### M1 · Abrir turno exige PIN

**Comportamiento.** Con el flag ON, `open_shift` verifica `pin` contra `users.pin_hash` con
`verify_pin()` (`app/services/auth_service.py:20`) **antes** de crear nada. Con el flag OFF se ignora
(el campo puede venir o no).

**Archivos.** `app/schemas/__init__.py:236` (`OpenShiftRequest`) · `app/api/shifts.py:239` (handler) ·
`pos/src/routes/shift/open/+page.svelte` (modal con `PinKeyboard.svelte`; el botón queda deshabilitado
hasta 4 dígitos) · `pos/src/lib/api/powerfin.ts` (`openShift` += `pin`).

**Tocar solo `shift/open`.** `(pos)/+page.svelte:75` (`handleOpenShift`) es **código muerto**: no tiene
`on:click`. No perder tiempo ahí.

**Límite de intentos (rate limiting).** Helper `auth_throttle` **en memoria** (uvicorn de un solo
proceso): clave `user_id` + `ip`, ventana `pos_pin_lock_minutes`, máximo `pos_pin_max_attempts`;
se resetea al éxito. Se aplica **también al login** (`/auth/login`), que hoy no tiene límite.
*Limitación aceptada*: el contador vive en memoria y se reinicia al reiniciar el backend; el límite en
nginx para el Admin publicado sigue pendiente (ver `NEXT_SESSION.md`).

**Aceptación.**
- Flag OFF → comportamiento idéntico al actual.
- Flag ON + sin PIN → `422`, **no se crea turno**.
- Flag ON + PIN malo → `401`, sin turno y sin efectos laterales (ni medidores guardados).
- Flag ON + PIN correcto → `201`.
- El PIN **no** aparece en logs ni en la respuesta (ver §7.2).
- 5 intentos fallidos → `429`.

**Riesgo.** Con PIN compartido perdería fuerza; **decisión 5 = PIN por persona**, así que aplica.

### M2 · Cerrar turno cierra la sesión

**Comportamiento.** En el bloque post-cierre (`closed && result`) el botón **«Ir al inicio»** pasa a
**«Terminar»** y hace, en este orden: `auth.logout()` → `shift.clear()` → `pendingOrders` clear →
`POST /auth/logout` (fire-and-forget, F3) → `goto('/login')`.

**Orden obligatorio: imprimir primero.** El botón «Imprimir / Reimprimir» queda **encima** y el
«Terminar» no aparece hasta que se imprimió o el usuario confirma «cerrar sin imprimir» (confirmación
explícita, no silenciosa). Con conteo ciego activo, esta pantalla es el **único** lugar donde se ve el
efectivo esperado y la diferencia.

**Archivos.** `pos/src/routes/shift/close/+page.svelte` (botón del bloque `closed && result`, ~línea
383) · `pos/src/lib/stores/auth.ts` (`logout()` ya existe) · `pos/src/lib/stores/shift.ts`.

**No** se toca el botón «Ir al inicio» del caso «no hay turno abierto» (~línea 220): no hay nada que
cerrar.

**Aceptación.** Al pulsar «Terminar»: `localStorage.auth` y `localStorage.shift` vacíos,
`pendingOrders` limpio, POS en `/login`. El ticket se pudo imprimir antes. Con `cash_blind_mode` ON, el
esperado y la diferencia siguen visibles hasta ese momento.

### M2b · El turno local solo vale para el usuario de la sesión

**Comportamiento.** Al montar la app (y al cambiar `auth`), si `$shift && $auth.user &&
$shift.user_id !== $auth.user.user_id` → `shift.clear()`.

**Por qué.** `stores/shift.ts` guarda el turno en `localStorage` sin atarlo al usuario, y la
reconciliación solo ocurre al montar el **home**: un deep link a `/cash` no reconcilia. Hoy una sesión
nueva puede ver el turno del anterior y registrar movimientos con un `shift_id` ajeno.

**Archivos.** `pos/src/lib/stores/shift.ts` · `pos/src/routes/+layout.svelte`.

**Aceptación.** Login de A con turno de B en storage → el turno se limpia, ninguna pantalla muestra
datos del turno de B, y `POST /cash-movements` no puede referenciar el turno de B.

### M3 · `409`: no abrir un turno si ya hay uno abierto

**Comportamiento.** Si el usuario tiene un turno `OPEN` → `409` y **el turno anterior no se toca**
(hoy `shifts.py:246-253` lo cierra sin calcular sobrante/faltante, borrando la unidad de custodia).

**Escape auditado.** `force=true` + `force_reason` (≥ 10 caracteres) para **ADMIN y SUPERVISOR**
(decisión 8): cierra el turno anterior **recalculando el cuadre** con `_compute_shift_summary` y
`close_reason='FORCED'`. **Nunca** pone `surplus/shortage` en cero.

**Archivos.** `app/api/shifts.py:239` · `app/api/admin/shifts.py` (cierre auditado, §5.4).

**Aceptación.**
- Con turno abierto → `409`, y el turno anterior conserva `status`, `closed_at`, `surplus`, `shortage`.
- `force` sin rol → `403`; sin motivo → `422`.
- `force` con rol y motivo → el turno anterior queda `CLOSED` con su cuadre calculado y `close_reason='FORCED'`.
- Los tests actuales que dependían del auto-cierre se ajustan **explícitamente** (no «arreglando» el test).

**Dependencia dura.** Sin M5, un despachador bloqueado por el turno fantasma de un compañero no tiene
salida: el `force` del supervisor es la válvula, y M5 la automatiza.

### M4 · Expiración por inactividad

**Comportamiento.** `IdleGuard` mide **interacción del usuario**: `pointerdown`, `keydown`,
`touchstart`, y el regreso a la pestaña (`visibilitychange`). **El polling no cuenta** (2 s surtidores,
3 s reconciliación, 30 s caja) **ni el SSE**.

- Al llegar a `pos_idle_logout_minutes − 1` → aviso: «Tu sesión se cerrará por inactividad» con
  botón **«Seguir»** (reinicia el contador).
- Al vencer → `auth.logout()` + `shift.clear()` + `/login`.
- `0` = desactivado (comportamiento actual).
- **No** dispara durante una impresión en curso (los segundos del ticket no cuentan como inactividad).

**Archivos.** `pos/src/lib/components/IdleGuard.svelte` (nuevo) · `pos/src/routes/+layout.svelte` ·
`/api/pos/config` (flag).

**Aceptación.** Con `0`, idéntico a hoy. Con `20`, a los 20 min sin interacción → login; el polling y
el SSE no reinician el temporizador; un despacho `AUTHORIZED` en el surtidor **no se pierde** (se
retoma al volver a entrar vía `getActiveDispatches` + `pendingOrders`).

**Riesgo aceptado.** Un logout por inactividad en medio de un cobro: el POS ya reconcilia el estado
desde el servidor. **Test manual obligatorio** de ese caso en la ventana de pruebas.

### M5 · Turno zombi: alerta y cierre seguro de vacíos

**Comportamiento.** Job cada 10 minutos (mismo patrón que `run_cleanup_loop`,
`app/services/dispatch_cleanup.py:212`, arrancado en `app/main.py:130`).

- **Última actividad** = `max(opened_at, último dispatch, último cash_movement)`. Sin migración.
- `> 4 h` sin actividad → línea `WARN` en el journal + aparece en el admin (§5.3).
- **Cierre automático** solo si: `> 12 h` **y** turno **vacío** → 0 despachos no cancelados **y**
  0 movimientos de caja. El chequeo de «vacío» se hace **dentro de la transacción**
  (`SELECT … FOR UPDATE` sobre el turno) para no cerrar un turno que acaba de recibir una venta.
- Se cierra con `closed_at=now`, `surplus=shortage=0`, `close_reason='AUTO_EMPTY'`,
  `close_notes='cierre automático: turno vacío > 12 h'`.
- **Si hay plata o ventas: no se toca.** Queda para cierre auditado por una persona.
- `/api/pos/users/online` (`app/api/cash.py:391`) suma `last_activity_at` e `is_stale` para que el
  fantasma no siga apareciendo como cajero conectado sin más.

**Archivos.** `app/services/shift_watchdog.py` (nuevo) · `app/main.py` (lifespan) ·
`app/api/admin/shifts.py` + pantalla Admin «Turnos con problemas» (solo lectura + cierre auditado) ·
`app/api/cash.py:391`.

**Aceptación.**
- Un turno con **1** despacho (o 1 movimiento) **nunca** se cierra solo, ni a las 48 h.
- El turno vacío se cierra y el journal dice **por qué** y con qué regla.
- El admin ve los dos casos (avisar / cerrar) con antigüedad y última actividad.
- Un turno con `AUTHORIZED` en el surtidor **no** es «vacío»: no tiene despachos completados pero sí
  uno abierto → **excluir turnos con despachos en cualquier estado no cancelado** de «vacío».

**Riesgo.** Es la única pieza que **escribe sola** en producción: se implementa con la guarda dentro de
la transacción y con tests que demuestren que **se niega** a cerrar todo lo demás.

### M6 · Auditoría de accesos (IP y equipo) — solo log

**Comportamiento.** Helper `log_access_event()` que emite **una línea estructurada** en el logger de la
app (ya va al journal) en: `login` (ok/fallo), `shifts/open` (ok/409/401) y `shifts/close` (ok/forzado).

Campos: `event`, `result`, `user_id`, `username`, `ip` (primer valor de `X-Forwarded-For`, si no
`request.client.host`), `user_agent` (truncado a 200), `shift_id`, `terminal_code` (desde F4).
**Nunca**: PIN, token, montos ni datos del cliente.

**Aceptación.** `journalctl -u pos-backend | grep access_event` muestra IP y agente en login y apertura.
Sin datos personales más allá de lo necesario.

**Limitación aceptada (decisión 6).** No hay histórico consultable en BD: la reconstrucción de un
incidente se hace con `journalctl` y con el rango de fechas del incidente.

### M7 · Invalidación de sesión en el servidor

**Comportamiento.** `users.token_version` se incluye como claim `tv` en el JWT. `get_current_user`
(`app/api/deps.py`) compara `tv` con el de la BD; si no coincide → `401` «Sesión cerrada».
`POST /auth/logout` incrementa `token_version`.

**Cierra lo que M2 y M4 no pueden**: un token **copiado o robado** deja de servir al cerrar sesión.
Además, **cambiar el PIN** de un usuario incrementa `token_version` → sus sesiones mueren (cierra el
caso «compartió el PIN»).

**Aceptación.** Token de A, `logout` → cualquier request con el token viejo da `401`. Cambio de PIN por
el admin → el usuario debe volver a entrar.

**Riesgo aceptado (decisión 7).** Al hacer logout se cierran **todas** las sesiones de ese usuario. Con
PIN por persona y un turno por persona (M3) no hay escenario operativo donde necesite dos sesiones
simultáneas. **Si alguna vez se necesita**, cambiar a revocación por token (`jti`), no a «no invalidar».

---

## 7. Notas de seguridad de implementación

### 7.1 Activación del flag (evitar el bloqueo de estación)

1. Deploy de **backend + frontend juntos** (misma ventana).
2. Verificar que el POS pide el PIN.
3. **Insertar/actualizar** `pos_require_pin_on_open = true`.
4. Probar una apertura real.

Si el backend saliera solo con el flag en `true` y el frontend viejo, **ningún despachador podría abrir
turno**. Por eso el default en código es `false` y la activación es el paso 3.

### 7.2 El PIN no debe filtrarse en un 422

`pin` se declara como `str | None` **sin validadores** (`min_length`, `pattern`, etc.): FastAPI incluye
el valor recibido en el `detail` de un error de validación, y eso escribiría el PIN en la respuesta y en
los logs. La validación (largo, dígitos) se hace **a mano** en el handler.

### 7.3 Multi-terminal (decisión 4)

Hasta **4 terminales** por estación (una por isla). Consecuencias que ya están en el plan:

- La identidad de terminal (**F4**) **no es opcional**: hay que saber desde cuál de las 4 se abrió un
  turno.
- `terminal_code` se guarda **en el dispositivo** (`localStorage`), se configura una vez por pantalla
  (pantalla de setup del admin) y se envía en `open`/`close` y en `access_event`.
- Sin `terminal_code`: **no hay fallback silencioso** — banner bloqueante «Configure el terminal» hasta
  que se defina.
- M7 cierra todas las sesiones del usuario: es correcto porque **una persona no debe estar en dos
  terminales a la vez** (M3 lo garantiza con un solo turno abierto).

---

## 8. Fases, versiones y orden

| Fase | Contenido | Migración | Riesgo | Versión |
|---|---|---|---|---|
| **F1** | M1 + M2 + M2b + M3 + rate limiting (PIN y login) | No | Bajo | **v0.47.0** |
| **F2** | M4 + M5 + admin «Turnos con problemas» + `close_reason`/`close_notes` | Sí (1) | Medio | **v0.48.0** |
| **F3** | M6 (log) + M7 (`token_version`) + `POST /auth/logout` | Sí (1) | Bajo | **v0.49.0** |
| **F4** | Identidad de terminal (hasta 4 islas) + `terminal_code` | Sí (1) | Medio | **v0.50.0** |

**Orden interno de F1:** M3 → M1 → M2 → M2b (M3 primero porque es el que protege el cuadre; M1 y M2
son la misma pantalla y se prueban juntos).

---

## 9. Tests por fase

**F1 (backend).** PIN ok / mal / ausente / flag OFF · 409 sin efectos sobre el turno previo · `force`
sin rol, sin motivo, con rol y motivo (verificar cuadre calculado) · 429 tras N intentos ·
`token_version` intacto.

**F1 (POS).** Botón de abrir deshabilitado sin 4 dígitos · error «PIN incorrecto» visible · «Terminar»
limpia `auth`, `shift`, `pendingOrders` y navega a `/login` · turno de otro usuario en storage se limpia
al montar.

**F2.** Watchdog: turno vacío + 12 h → cierra con `AUTO_EMPTY`; turno con 1 despacho → **no** cierra;
turno con 1 movimiento → **no** cierra; turno con `AUTHORIZED` → **no** cierra; carrera (movimiento
insertado durante el cierre) → no cierra · anomalías: lista y `can_autoclose` correctos · POS: idle
logout con polling activo (no se reinicia) · print en curso no dispara logout.

**F3.** Logout invalida el token · login emite `tv` · cambio de PIN invalida sesiones · `access_event`
en el log con IP y UA, **sin PIN** (test que greppea el log capturado).

**F4.** `terminal_code` viaja en `open`/`close` y en `access_event` · sin código → banner bloqueante
(no hay fallback).

---

## 10. Coordinación con el conteo ciego (`NEXT_SESSION.md`, 2026-12-10)

| Punto | Acuerdo |
|---|---|
| Qué cubre cada uno | El ciego cierra el **sobrante no declarado**; estas medidas cierran la **suplantación de sesión** (el manual §8.F.7 lo dice explícitamente) |
| **Orden global** | **Sesión primero (F1–F3), conteo ciego después.** El ciego depende de la pantalla de cierre, que F1 modifica |
| Archivos compartidos | `shift/close/+page.svelte` (M2 + ciego) · `(pos)/+page.svelte` (alerta del ciego + M2b/M4) · `types.ts` |
| Sin cruces | El ciego no toca `auth.ts`; M2 no toca `cash.py` |
| Flags | Independientes: `cash_blind_mode` vs los de §4. **No acoplar** |
| Ramas / tags | Un PR y un tag por fase. Nunca ciego y sesión en el mismo commit |

---

## 11. Métricas (2 semanas después de F2)

```sql
-- 1) Turnos abiertos sin actividad (debe tender a 0)
SELECT shift_id, user_id, opened_at FROM shifts
WHERE status='OPEN' AND opened_at < now() - interval '4 hours';

-- 2) Aperturas sin login previo (requiere M6): firma exacta del incidente
--    open sin POST /auth/login del mismo usuario en los 30 min anteriores → journalctl

-- 3) Revisar A MANO (no es anomalía por sí solo: cobrar por otro es legítimo, manual §1.7)
SELECT d.shift_id, s.user_id AS dueno, d.authorized_by_user_id AS autorizo, count(*)
FROM dispatches d JOIN shifts s ON s.shift_id = d.shift_id
GROUP BY 1,2,3 HAVING s.user_id IS DISTINCT FROM d.authorized_by_user_id;
-- Baseline 2026-12-10: 7 despachos (turnos 12, 22, 27, 28)
```

Además: `close_reason='AUTO_EMPTY'` revisados uno por uno, y sobrantes/faltantes por 100 turnos
(métrica compartida con el conteo ciego).

---

## 12. Documentación a actualizar **cuando el código esté en `main`**

hoy el manual describe la realidad; **no se adelanta**.

| Sección | Cambio | Fase |
|---|---|---|
| `MANUAL_OPERACIONES_CAJA.md` §2.1 | El PIN se pide al abrir turno | F1 |
| §2.6 | «Terminar» cierra la sesión (ya no es responsabilidad de la memoria) | F1 |
| §3.5 | La inactividad y el cierre forzado ya no son solo humanos | F2 |
| §3.5 / §7 | Quitar las filas que dejen de ser ciertas (bloqueo de PIN, inactividad, invalidación al salir, auditoría de accesos) | F1–F3 |
| §8.F (conteo ciego) | Nada: sigue igual (F interacciona solo en la pantalla de cierre) | — |
| `AGENTS.md` | Reglas nuevas: PIN al abrir, logout en el cierre, 409, `token_version` | F1–F3 |

---

## Anexo · El incidente (hechos verificados, 2026-12-09/10)

| Hora local | Evento |
|---|---|
| 09-dic 10:33:21 | Turno 22 abierto (`opastor`) |
| 09-dic 18:51:45 | Turno 22 cerrado; 18:51:59 ticket impreso |
| **09-dic 21:59:15** | **Turno 24 abierto con la cuenta de `opastor` — sin login previo** (el último era 14:47, válido hasta ~22:47) |
| 09-dic 22:00:09 | `POST /auth/login` (54 s después) |
| 09-dic 22:03:27 | Turno 25 abierto por user 16, con las mismas 10 lecturas de medidores que el turno 24 |
| 10-dic 14:24:14 | Venta $10 autorizada por user 8 → cae en el turno 24 |
| 10-dic 14:28:09 | Turno 24 cerrado (faltante $10 por el modelo «entregar todo» — **no es un bug**) |
| 10-dic 14:42 | Fix de datos aplicado: dispatch 1433 → turno 29; turno 24 `surplus=shortage=0`. Respaldo en `backups/shift24_fix_20261210_144212.txt` |

**Diagnóstico:** sesión heredada en equipo compartido, **no** un fallo del cierre.
El turno 22 y su ticket son correctos.

**Verificación de las referencias del brief (2026-12-10):** todas correctas.
`shifts.py:246-253` cierra en silencio · `(pos)/+page.svelte:75` es código muerto ·
`shift/close/+page.svelte:137` `handleBack() → '/'` · `jwt_expire_minutes=480` (`config.py:22`) ·
`PinKeyboard.svelte` y `verify_pin()` existen · `/users/online` deriva de turnos `OPEN`
(`cash.py:391`) · `run_cleanup_loop` en `dispatch_cleanup.py:212`, arrancado en `main.py:130`.
