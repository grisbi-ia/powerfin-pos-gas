# NEOGUAYAS PAUTE — ficha

**Primera estación** donde se instaló Powerfin POS-GAS. Es la referencia de producción.

| | |
|---|---|
| Razón social | **NEOGUAYAS SA** |
| RUC | `0993230839001` |
| Nombre comercial | NEOGUAYAS |
| Dirección | VÍA A PAUTE |
| Ciudad / provincia | PAUTE / AZUAY |
| Teléfono | `0984892781` |
| Correo en ficha | `dmarin@efc-consultores.com.ec` |
| Régimen | OBLIGADO A LLEVAR CONTABILIDAD |
| Ambiente SRI | `sri_environment = 2` → **PRODUCCIÓN** |
| Tipo de emisión | `emission_type = 1` → **Normal** |

*Origen: tabla `company_info` de la BD de producción. Verificado: 2026-11-25.*

---

## Estado

| | |
|---|---|
| Estado | 🟢 **En producción** |
| Versión del repo | `v0.40.10` — commit `2585ad1` (2026-11-21) |
| Último despliegue conocido | 2026-11-21 18:41 (fix fuga SSE + watchdog) |
| Bridge desplegado declara | `0.39.4` — **literal hardcodeado, se sabe desfasado** (`BridgeHealthResource.java`) |
| `fusionConnected` | `true` (verificado 2026-11-25) |

## URLs

| Servicio | URL |
|---|---|
| Admin (SPA) | `https://neoguayas-paute.apx5.com/` |
| POS | mismo host, ruta `/pos/` |
| Backend API | **sin exposición directa** — solo nginx local + Cloudflare Tunnel |
| Cloudflare Tunnel | `admin-neoguayas` → Ubuntu/Debian `neoguayas2` |

Los puertos 80/443 del servidor están **cerrados desde fuera**: todo el HTTP público entra por
Cloudflare Tunnel. Ver [RED_Y_ACCESOS.md](RED_Y_ACCESOS.md).

## Volumen operado

Datos reales de la BD al 2026-11-25:

| Métrica | Valor |
|---|---|
| Despachos históricos | **39.686** |
| Turnos cerrados | 486 |
| Usuarios | 13 |
| Contratos de crédito | 5 |
| Formas de pago activas | 8 |

## Módulos activos

| `system_config` | Valor | Nota |
|---|---|---|
| `accounting_branch_code` | `001` | |
| `default_currency` | `USD` | |
| `fusion_bridge_url` | `http://127.0.0.1:8090` | backend y bridge en el mismo servidor |
| `printer_policy` | `ASK` | |
| `max_cash_in_hand` | `300` | |
| `key49_enabled` | `true` | facturación electrónica SRI |
| `sri_monitor_enabled` | `true` | |
| `sri_retry_enabled` | `true` | |
| `sri_sync_enabled` | `true` | |
| `powerfin_system_provider_ruc` | `0190411826001` | |

## Puntos de emisión

4 puntos: `001-003-501` … `001-003-504` (establecimiento `003`), tipo FACTURA, vigentes desde
2026-08-04.

## Pendientes conocidos de esta estación

- Nginx sin rate limiting en login.
- Prueba E2E formal Admin → POS.
- Backlog fiscal: 23 facturas jun/jul ($418.76) para decisión fiscal.
- `docs/DB_ACCESS.md` versiona la contraseña de producción → rotar y mover a `CREDENCIALES.md`.

## Archivos relacionados

- **[ESTACION.env](ESTACION.env)** — configuración que consumen los scripts (`scripts/estacion.sh`)
- [RED_Y_ACCESOS.md](RED_Y_ACCESOS.md) · [EQUIPOS.md](EQUIPOS.md) · [TOPOLOGIA_DISPENSADORES.md](TOPOLOGIA_DISPENSADORES.md)
- `CREDENCIALES.md` (local, no versionado)

> ⏭ **Actualización pendiente** (de `v0.40.10` a la versión vigente): ver
> **[docs/ACTUALIZACION.md → PAUTE](../../ACTUALIZACION.md#paute--pendientes-para-la-próxima-ventana)**.
> Es solo backend, y lo bloqueante es insertar las 5 filas `datago_*` en `system_config`
> antes de desplegar.
