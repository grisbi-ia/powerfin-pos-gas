# AGENTS.md — Powerfin POS

## Architecture (4 systems, each with ONE job)

```
PowerFin ERP  — do NOT modify core. Only add /api/pos/* endpoints.
  OpenXava / Java 8 / PostgreSQL / :8080
  Source of truth for all business data.

POS Backend   — standalone POS business logic (replaces mock).
  Python 3.11+ / FastAPI / SQLAlchemy 2.0 / asyncpg / :8080
  Dir: pos_backend/
  Own PostgreSQL database (powerfin_gas, powerfin_gas_test).
  Handles: users, clients, shifts, dispatches, cash, credit contracts,
           pricing, tributary info, identity lookup (Sercobaco/SRI).

FusionBridge  — bridge between software and hardware.
  Quarkus 3.x / Java 21 / :8090
  Dir: fusion-bridge/

Powerfin POS   — dispatcher touch UI (PWA).
  SvelteKit 2.x / TypeScript / Tailwind CSS
  Dir: pos/
```

**Rule: none duplicates another's responsibility.** FusionBridge and Powerfin POS
have NO business database of their own. The POS Backend has its own PostgreSQL
but is independent from the ERP — it can work with any ERP via accounting exports.

## Hardware (validated against real Wayne Synergy)

```
Wayne Synergy:    <ip-dispensador>:3011  (Firmware Rel-5.19.1)
Printer Island 1: <ip-impresora-1>:9100  (ESC/POS, raw TCP socket, no CUPS/drivers)
Printer Island 2: <ip-impresora-2>:9100
Server:           <ip-servidor>          (Debian 12, direct install, NO Docker)
```

> Las IPs reales se configuran en la tabla `dispensers` (printer_ip, printer_port)
> y en `system_config`. NO hardcodear IPs en código ni docs.

## Fusion Protocol (critical — easy to get wrong)

- Plain text, pipe-delimited, `^` terminator
- Format: `<len>|<crypt>|<version>|<user_id>|<msg_type>|<event>|<dest>|<origin>|<params>|^`
- `crypt=5` means no encryption
- `len` = 5-digit length from `<version>` to `^` **inclusive** — this is the most common bug
- Keep-alive: ECHO every 120s (Timeout: 360s)
- Single persistent TCP connection to Fusion
- Event params format: `KEY=VALUE|KEY=VALUE`
- `dispatch_order_id` travels in `PAY_IN` field for recovery: `OV=orderId~CLI=...`

## Key architecture decisions (do NOT reverse)

1. No Docker — FusionBridge needs direct LAN TCP access
2. SSE (not WebSockets) for FusionBridge → Powerfin POS events
3. FusionBridge maintains one single TCP connection to Synergy
4. Printing is FusionBridge's responsibility, not the browser's
5. `accounting_date` ≠ shift date — turns can cross midnight
6. **NO silent fallbacks** — errors must be visible, never swallowed. No automatic Plan B (e.g. AUTH when PRESET fails). Fallbacks require explicit manual activation and developer approval.

## Language rules

- Documentation (docs/\*.md): Spanish
- Source code (Java, TypeScript, SQL, comments): English
- Commit messages: English, conventional commits format

## Commit conventions

```
feat(fusion-bridge): ...
fix(pos): ...
test(fusion-bridge): ...
docs: ...
chore: ...
```

Branches: `main` (stable — rama activa real, todo el trabajo aterriza aquí),
`feature/*`, `fix/*` (short-lived opcionales). Tags por fase: v0.1.0 ... v0.35.6, ..., v1.0.0

> Nota: aunque el flujo original contemplaba `develop` como WIP, en la práctica el
> proyecto trabaja directo sobre `main` con tags por versión. Deploy desde `main` tras tests.

## Git versioning — mandatory after every phase

Three-level versioning: **MAJOR.MINOR.PATCH**

```
MAJOR (X.0.0)  — breaking change, breaks backward compatibility
MINOR (0.X.0)  — new feature, no breaking changes
PATCH (0.0.X)  — bug fix or minor improvement
```

**Every phase MUST be versioned.** The flow at end of each phase:

```
1. Run all tests → must pass 100%
   FusionBridge:  ./mvnw test
   POS Backend:   cd pos_backend && source venv/bin/activate && pytest
   Powerfin POS:  npm run test && npm run check
   Powerfin Admin: cd admin && npm run check (y npm run build si toca frontend admin)
2. Update ROADMAP.md → mark completed tasks with [x], advance phase
3. Update AGENTS.md → if changed conventions, new rules, or phase status
4. **Update the living documentation affected by the change** → see the table below
5. Commit all changes
6. Tag the version:
   git tag -a v0.1.0 -m "Phase 1: FusionBridge TCP connection"
   git push origin main --tags
```

**If any test fails → do NOT version, fix first.**
Nunca se versiona código roto.

### Documentación viva — qué se actualiza con cada cambio

Un cambio de comportamiento **sin su documento actualizado no está terminado**. La doc describe la
realidad; si el código cambia, se actualiza en el **mismo commit**, no después.

| Si el cambio toca… | Actualizar |
|---|---|
| Cuadre, movimientos de caja, cierre de turno, ticket de cierre | `docs/CUADRE_CAJA.md` + `docs/MANUAL_OPERACIONES_CAJA.md` (§1, §2.4–§2.6, Anexo E) |
| Formas de pago, `is_counter_payment`, `credit_contract_type`, crédito | `docs/FORMAS_DE_PAGO.md` + manual §2.3 |
| Sesión, PIN, login/logout, `shifts` (abrir/cerrar), `users.token_version` | `docs/CONTROL_SESION_TURNOS.md` (+ manual §2.1, §2.6, §3.5, §7 **cuando el código esté en `main`**) |
| Caja fuerte, depósitos al banco, reportes del admin | manual §3.2, §3.6, §4.7 + `docs/admin/` |
| Roles, permisos, `require_permission` | manual §3.5 + `docs/API_CONTRACT.md` |
| Conteo ciego (`cash_blind_mode`) | `NEXT_SESSION.md` (propuesta) + manual Anexo F + `docs/CONTROL_SESION_TURNOS.md` §10 |
| Cierre de cualquier fase | `docs/ROADMAP.md` + `NEXT_SESSION.md` + `AGENTS.md` |

> **Regla de coherencia:** el manual operativo **nunca** describe una capacidad que el sistema no tiene.
> Si se documenta una mejora propuesta, va marcada como propuesta en `NEXT_SESSION.md` y en su spec,
> **jamás** en el manual del personal.

## Repo layout — where to find things

```
powerfin_pos_gas/
├── NEXT_SESSION.md              ← Estado vivo de la sesión (fuente #1 del día a día)
├── CODE_REVIEW_FINDINGS.md      ← 26 hallazgos de revisión por módulo (8🔴/9🟡/9🟢)
├── docs/                        ← authoritative reference (read before coding)
│   ├── admin/                   ← Admin docs
│   │   ├── ADMIN_UI.md          ← Admin interface architecture
│   │   ├── ADMIN_ROADMAP.md     ← Admin progress tracker (checklist vivo, fases 12-17 ✅)
│   │   ├── UX_STANDARDS.md      ← UI/UX standards (PRESCRIPTIVO para admin/)
│   │   ├── CLOUDFLARE_TUNNEL.md ← Túnel Cloudflare + DNS + WAF en producción
│   │   └── DASHBOARD_DIARIO.md  ← Dashboard Diario: 3 modos + comparación multi-período
│   ├── FUSION_PROTOCOL.md       ← TCP protocol (validated real data)
│   ├── FUSION_BRIDGE.md         ← Quarkus architecture + code sketches
│   ├── POWERFIN_POS.md          ← SvelteKit architecture + code sketches
│   ├── API_CONTRACT.md          ← endpoint contracts between all systems
│   ├── ROADMAP.md               ← 17-phase development plan
│   ├── POS_BACKEND.md           ← POS Backend schema, APIs, business rules
│   ├── IDENTITY_API.md          ← External identity lookup (Sercobaco/SRI)
│   ├── DEPLOY.md / DEPLOY_QUICK.md  ← Deploy dual IP (Tailscale + LAN)
│   ├── DB_ACCESS.md             ← Acceso BD producción (lectura agent_llm)
│   ├── DISPATCH_AUDIT.md        ← Auditoría: 40 guardias del flujo de despacho
│   ├── MANUAL_OPERACIONES_CAJA.md ← Manual operativo por rol (despachador/admin/contador) + anexos
│   ├── CONTROL_SESION_TURNOS.md ← Spec de sesión y turnos (M1–M7, fases F1–F4) + conteo ciego
│   ├── KEY49-INTEGRATION-GUIDE.md / SOP_REENVIO_SRI_KEY49.md ← SRI electrónico
│   └── (más: CUADRE_CAJA, TOPOLOGIA_DISPENSADORES, SISTEMA_PRUEBAS, SOP_*, ...)
│       SOP_DESTRABAR_SURTIDOR_PAUSED.md · SOP_DESTRABAR_SURTIDOR_CALLING.md
├── pos_backend/                 ← Python FastAPI backend (+ /api/admin/*)
├── fusion-bridge/               ← Quarkus sub-project (Java 21)
├── pos/                         ← SvelteKit sub-project — Powerfin POS
├── admin/                       ← SvelteKit sub-project — Powerfin Admin (independiente)
└── scripts/                     ← deploy-to-server.sh (frontend/backend/admin/all)
```

> 📌 **Estado vivo:** NEXT_SESSION.md y docs/admin/ADMIN_ROADMAP.md se actualizan en cada
> sesión. AGENTS.md documenta convenciones y el resumen de fases — si hay conflicto,
> manda el documento más reciente.

## Current state

**Phase 1 — Foundation (completed).** FusionBridge project compiles, 35 unit tests
passing. All core classes implemented. Hardware validated with real Synergy.

**Phase 2 — APIs documented (completed).** 21 endpoints specified in API_CONTRACT.md.

**Phase 3 — Powerfin POS base (completed).** SvelteKit 2.x + TypeScript + Tailwind CSS.
Login, shifts, dispensers screen with SSE. 15 tests.

**Phase 4 — Sales flow (completed).** End-to-end flow with mock APIs. 31 tests.

**Phase 5 — Printing (completed).** ESC/POS thermal printing, multi-island config,
editable templates. Tests: 69 (bridge) + 41 (POS).

**Phase 6 — Cash + History + Users (completed).** Cash module, shift refactor,
online users dashboard, history with reprint.

**Phase 7 — Hardware validation (completed).** Real Synergy tested. Multi-device
sync, cancel button, billing change, Consumidor Final removal.

**Phase 8 — POS Backend (completed).** Standalone FastAPI backend with PostgreSQL.
26 tables, 38 endpoints, 71 tests. Identity API integration. Replaces Python mock.
Ready for production integration with POS frontend.

**Phase 9 — Integration & hardening (completed — v0.12.0).**
- [x] POS Backend built and tested (71/71 tests passing)
- [x] Identity API integration (Sercobaco CED + SRI RUC)
- [x] Credit contracts with cupo disponible
- [x] Decimal→float middleware for POS compatibility
- [x] start.sh updated for pos_backend
- [x] Map new dispensers (pumps 3, 4, 7, 8) to POS Backend
- [x] End-to-end test: POS → pos_backend → FusionBridge → Synergy
- [x] POS integration: persons/lookup endpoint in customer search flow
- [x] Billing preferencial por vehículo + auto-save Sercobaco/SRI
- [x] Validación CED=10/RUC=13 + registro mejorado
- [x] Cuadre de caja completo (transfers + safe drops)

**Phase 10a — Edge cases (completed — v0.13.0).**
- [x] Gap D: rollback dispatch si authorizeDispatch falla + auto-cancel > 5 min
- [x] Gap A: STOP durante FUELLING con doble barrera anti-bolsillo
- [x] Celular apagado/offline: completeDispatch en FusionBridge (3 retries)
- [x] CLEAR_STOP automático antes de PRESET + después de STOP (2s delay)
- [x] FusionBridge HttpClient para llamadas HTTP al backend

**Phase 10b — Impresión y clave de acceso SRI (completed — v0.14.0).**
- [x] DB: 10 columnas nuevas (company_info +6, products +1, dispatch_details +2, dispatches +1)
- [x] Clave de acceso SRI: 49 dígitos con módulo 11 (17 tests)
- [x] Ticket completo: empresa, cliente, subsidio, IVA 15%, factura, clave
- [x] Font B (ESC/POS compacto) + espaciado mínimo + sin líneas en blanco
- [x] Impresora configurada desde BD (printer_ip + printer_port en dispensers)
- [x] printer_policy desde system_config
- [x] Template con condicionales anidados, preview mode
- [x] Config API: LocationResponse, HoseResponse, DispenserConfig extendidos
- [x] Backend respuestas enriquecidas: customer_id, plate, address, phone, subsidy, access_key

**Phase 10c through 11e (completed — v0.15.0 through v0.19.4).**
- [x] Subtotal/IVA fix, random access key, print spacing, negative balance prevention
- [x] Key49 SRI electronic invoicing (fire-and-forget, polling, retries)
- [x] Zona horaria Ecuador, clave Key49, IPs impresora, reimpresión
- [x] Cierre de turno completo: cuadre, surplus/shortage, depósito, template
- [x] RecoveryService: reconexión FusionBridge durante despacho activo
- [x] Phase 11: UX, refactors, bugfixes (dashboard visual, IDs vs strings, SRI column, name search)
- [x] Recovery despacho AUTHORIZED sin PAY_IN (phone-off bug)
- [x] Doble autorización mismo dispensador → 409 Conflict
- [x] preset_value persistido + bloqueo cobro $0.00 (cross-page race)
- [x] Migración Alembic completa (15+ columnas en 6 tablas)
- [x] Despachos en $0.00: carrera AM=0, collect exige COMPLETED, cancel limpia SRI
- [x] Auto-cancel eliminado (redundante con ATO=180s del Wayne)
- [x] Frontend muestra mensajes de error reales del backend

**Vehículos predeterminados + Deploy (v0.23.0).**
- [x] GET /api/pos/vehicles/predefined/next — balanceo por despachos del día
- [x] Botón "🧉 Pedir Vehículo Interno" en SaleWizard + PlateInput
- [x] Sin autobúsqueda: llena placa, despachador pulsa Buscar
- [x] scripts/deploy-to-server.sh + powerfin-gas (CLI servidor)
- [x] Deploy en 2 etapas con pre-deploy, exclusiones de .env/caché
- [x] powerfin-gas backup-db con pg_dump y auto-limpieza
- [x] 7 tests backend + 41 frontend (0 regresiones)

**Phase 12 — Admin Backend CRUD + Auth (completed — v0.25.0).** 11 módulos CRUD,
51 endpoints admin, 238 tests. Detalle vivo en docs/admin/ADMIN_ROADMAP.md.
- [x] POST /api/admin/auth/login — login admin (username+password, JWT 4h)
- [x] Admin auth guard + require_permission(resource, action) + convención {'all': true}
- [x] Users CRUD (search/paginate/sort, bcrypt, soft-delete)
- [x] Roles CRUD (code inmutable ^[A-Z_]+$, permissions_json)
- [x] Products CRUD (soft-delete, FK validation) + Grades CRUD
- [x] Price-lists CRUD + items · Dispensers + hoses CRUD
- [x] Emission-points CRUD · Payment-methods CRUD
- [x] GET/PUT company-info + system-config (por key)
- [x] Paginación obligatoria + búsqueda en todos los endpoints admin

**Phase 13 — Admin Backend Dashboard + Reportes (completed — v0.26.0).**
- [x] Dashboard: summary, sales-by-day/product/payment, top-customers, top-products
- [x] Evolution (daily/monthly/annual) + compare + top-periods + gallons-by-product
- [x] Reports: sales, dispatches, shifts, cash-summary (con export xlsx/pdf)
- [x] Export engine: PDF (reportlab) + Excel (openpyxl); Response (no StreamingResponse)

**Phase 14 — Admin Frontend Layout + CRUD (completed — v0.27.0/0.29.0, SvelteKit 5).**
- [x] Proyecto SvelteKit independiente en admin/ (no comparte nada con pos/)
- [x] Layout responsive: AdminShell + Sidebar + Topbar · login + JWT interceptor + guards
- [x] DataTable con sort/paginate/search, responsive → DataCard
- [x] Pantallas CRUD completas (users, roles, products, grades, prices, dispensers, etc.)
- [x] Compat Svelte 5: $effect en vez de onMount, toast nativo (sin svelte-sonner)
- [x] Rebrand "Powerfin GAS — Admin" (nombre empresa en sidebar/topbar)

**Phase 15 — Admin Frontend Dashboard (completed — v0.28.0/0.33.0).**
- [x] KPI cards + date range picker (default "Hoy")
- [x] Chart.js: sales-by-day (línea), products (donut), payment (pie)
- [x] Dashboard Diario: 3 modos (Hoy/Semana/Mes) + comparación multi-período
- [x] Top customers, top products, responsive charts

**Phase 16 — Admin Frontend Reportes + Export (completed — v0.30.0).**
- [x] Pantallas de reportes con filtros avanzados
- [x] ExportButton → PDF / Excel (POST) con feedback de descarga
- [x] Columnas Turno/Usuario/Contrato/Galones en ventas; Efectivo Actual en turnos
- [x] Fechas en zona horaria Ecuador (UTC-5) en tablas y exports

**Phase 17 — Cloudflare + Deploy + Go-live (completed — v0.32.0).** 🎉 En producción.
- [x] Deploy script (deploy-to-server.sh + powerfin-gas) con soporte admin
- [x] Admin en producción (NEOGAS, :5174) · Alembic migrations en git + auto-run al deployar
- [x] Cloudflare Tunnel + DNS + WAF · Deploy dual IP (Tailscale default / LAN con `local`)
- [x] Documentación (docs/admin/CLOUDFLARE_TUNNEL.md, DEPLOY_QUICK.md)
- [ ] Nginx rate limiting en login — pendiente
- [ ] Prueba E2E formal: admin → POS — pendiente

**Post-Phase 17 — Operación y hardening (v0.33.0 → v0.35.6).**
- [x] v0.34.0: crédito sector público (GAD PAUTE, PENDING_BULK_INVOICE), cleanup de
      huérfanos, ticket de crédito con firma + contract_code
- [x] v0.35.0: reportes admin con Turno/Usuario/Contrato, Efectivo Actual, timezone UTC-5
- [x] v0.35.1: fix race cleanup (verifica pump vía FusionBridge, thresholds progresivos
      FULL=30min / MONEY|VOLUME=15min / IDLE=2min)
- [x] v0.35.2: limpieza SRI/Key49 (381 → 0 accionables), fix PENDING_BULK_INVOICE,
      cash summary, idle cancel
- [x] v0.35.3: close_shift guard — bloquea cierre si hay COMPLETED sin cobrar
- [x] v0.35.4: fix gráficas mensuales (comparación por día del mes)
- [x] v0.35.5: fix rebote cobro (estado `collecting`), reconciliación SRI, medidores mecánicos
- [x] v0.35.6: reimpresión respeta fecha/hora original del despacho · deploy dual IP
- [x] v0.36.0: Módulo Monitoreo SRI/Key49 en Admin (Fase 1, solo lectura, feature flag
      `sri_monitor_enabled` off por defecto) — ver docs/admin/SRI_MONITOR.md
- [x] v0.37.0/v0.37.1: reconciler SRI de fondo (`sri_sync_service`), export Excel de
      despachos sin factura, monitor SRI distingue "En Key49" vs "no llegaron"
- [x] v0.37.2: incidente Key49 (tenant en ambiente PRUEBAS → error SRI 35) diagnosticado
      y recuperado por sync; reconciler ahora cubre **todos** los estados no-finales
      (con cooldown para `REJECTED`/`FAILED`). No toca el flujo de venta.
- [x] v0.37.3: se exige cliente en `SALE` (`requires_customer` ahora se valida) y se
      persiste `dispatches.plate_raw` para no perder la placa cuando el vehículo no
      está registrado. Errores explícitos (422/404), sin fallbacks silenciosos.
- [x] v0.38.0: validación de cédula/RUC (módulo 10 en cédula; el módulo 11 del RUC
      NO es confiable → estructura + registro del SRI) en backend y POS, y **el POS
      obliga a re-pedir la identificación**: `persons.id_number` nulable, guardias en
      lookup/registro/despacho/cobro/facturación, paso de re-captura en el POS,
      “no existe en el registro” separado de “proveedor caído”, y script de limpieza
      de IDs inválidos con respaldo. Motivo: 7 facturas perdidas el 09-13.
- [x] v0.39.0: reintento automático de facturas PENDING sin `key49_invoice_id`
      (`run_sri_retry_loop`), regeneración de la clave de acceso al cruzar medianoche,
      cutoff configurable `sri_retry_max_age_hours` (default 72 h) y fix del filtro
      `credit_status` con `IS DISTINCT FROM`.
- [x] v0.39.1: el retry exige `status='COLLECTED'` (antes podía facturar ventas en
      curso: un despacho recién `AUTHORIZED` nace con `sri_status='PENDING'`) y una edad
      mínima de 120 s. Kill switch `sri_retry_enabled`.
- [x] v0.39.2: el monitor SRI (`sri_monitor_service`) también exige `COLLECTED` —
      las ventas en curso (`AUTHORIZED` con `sri_status='PENDING'`) y los `CANCELLED`
      ya no se cuentan como problemas.

- [x] v0.40.0: **Utilidad por Hora / Día / Mes en el Dashboard Admin** — historial de
      costos de compra con vigencia (`product_cost_history`, costo neto sin IVA), costo
      congelado por despacho (`dispatch_details.unit_cost`), gráfica de ventas netas, costo y utilidad (3 líneas) en las
      tres vistas, etiquetas “con IVA”/“sin IVA” y CRUD de vigencias en Admin → Productos. Los datos de ejemplo se
      marcan `source='EXAMPLE'`; se reemplazan con el CSV del ERP
      (`scripts/import_product_costs.py` + `scripts/backfill_dispatch_costs.py`).
      Backend: **560 tests**.
- [x] v0.40.1: etiquetas **“con IVA”** en las gráficas de ventas (KPI, evolución,
      productos, pagos, top) y **“sin IVA”** en la gráfica de margen. La gráfica de
      margen pasó a **3 líneas**: ventas netas, costo de ventas y utilidad.
- [x] v0.40.2: la gráfica de margen muestra **una línea de utilidad por producto**
      (Diesel, Súper, Eco País) sin IVA, sin mezclar compra/venta, y se agregó la tabla
      **Utilidad por Día y Producto** en la vista mensual. `gallons-by-period` devuelve
      `net_sales`, `cost`, `utility` y `utility_complete` por producto.
- [x] v0.40.3/v0.40.4: importador de costos con `PRODUCT_ID` y promedio de dobles
      compras; backfill corregido y ejecutado en producción (**59 vigencias ERP**,
      **19.625 detalles** con costo). Los 12.383 despachos anteriores al 05-ago quedan
      sin costo (utilidad parcial).
- [x] v0.40.5: la tabla de utilidad muestra **utilidad total y $/galón** por producto
      (totales ponderados) y el tooltip de la gráfica muestra utilidad, galones y
      $/galón.
- [x] v0.40.7: **KPI “Utilidad del Día / del Mes / del Año (sin IVA)”** en el Dashboard,
      adaptado a la vista seleccionada, con margen % o aviso de utilidad parcial.
- [x] v0.40.8: fix de reactividad del dashboard (datos en `$state`; la utilidad ya
      cambia con la vista) y limpieza de charts al desmontar (evita el error de
      Chart.js al cambiar de período).
- [x] v0.40.9: **Admin v0.40.8 desplegado en producción** (2026-10-26); dashboard en
      revisión con el gerente/directivo. Solo documentación y estado de operación.
- [x] v0.40.10: **fix de la fuga SSE que tumbó el bridge** (2026-11-21). `SseEventResource`
      suscribía cada cliente al `BroadcastProcessor` sin cancelar nunca → **35.516** contextos
      HTTP retenidos, heap al 100 %, `OutOfMemoryError` y JVM vivo con el event loop muerto
      (por eso `Restart=always` no actuó y el POS dejó de autorizar ~25 min). Ahora hay registro
      de clientes vivos con cancelación al desconectarse + heartbeat `PING` cada 30 s. Se agregó
      además **watchdog de salud** cada 60 s (`scripts/fusion-bridge-watchdog.sh` +
      `scripts/systemd/`) y `MemoryMax=1200M` en el unit. Desplegado 2026-11-21 18:41.

- [x] v0.41.0: **DATAGO parametrizado** (identidad Sercobaco/SRI). La URL y el JWT
      hardcodeados en `identity_service.py` pasaron a `system_config`:
      `datago_enabled` · `datago_api_key` · `datago_base_url` ·
      `datago_endpoint_profile` (`BASIC`) · `datago_timeout_seconds`. Autenticación nueva
      **`X-API-Key`** (el Bearer JWT fue revocado por el proveedor: devolvía 401). Con
      `datago_enabled=false` **no se hace ninguna petición** (1.7 ms medidos) y el POS pasa a
      registro manual con aviso explícito. `401/403` se reporta como fallo de credencial, nunca
      como “identificación inexistente”. 9 tests nuevos (`test_identity_datago.py`) → **569**.
      ⚠️ Antes de desplegar este backend en PAUTE hay que insertar las 5 filas
      `datago_*`: sin `datago_enabled=true` la consulta queda deshabilitada. Ver
      `docs/IDENTITY_API.md`.
- [x] v0.42.0 → v0.42.3: instalación por estación (`ESTACION.env` + `scripts/estacion.sh`),
      runbook `docs/ACTUALIZACION.md`, referencia de pago topada a 100 caracteres y **decimales
      negativos** serializados como número (la regex del `DecimalFixMiddleware` no aceptaba `-`,
      y `-0.0` como string rompía el Resumen de Turno y salía impreso como `-0.00`).
- [x] v0.42.4: `GET /api/pos/shifts/{id}/receipt-data` con turno **abierto** devuelve **409**
      explícito («el turno sigue abierto») en vez de **500** (`closed_at` nulo contra un schema
      `datetime`), y también cubre `status=CLOSED` con `closed_at=NULL`. El POS muestra el `detail`
      real del backend. Era un bug **latente de API** (la UI solo ofrece reimpresión de turnos
      `CLOSED`). 5 tests nuevos (`test_api_shift_receipt.py`) → **623** backend.
- [x] v0.42.5: higiene de repo — `comercial/` y `pos/.svelte-kit/` fuera de git (untrack,
      archivos conservados en disco) + hardening de scripts que solo vivía en el equipo:
      `powerfin-gas` sin la contraseña de PostgreSQL hardcodeada (lee `backend/.env`) y con
      soporte root/sin `sudo`; watchdog del bridge tratando **503 como DEGRADED** (no cuelgue;
      solo `000` cuenta); `psycopg2-binary` (driver sync de Alembic); volcado inicial de Naranjal.
- [x] **2026-12-06 (v0.46.2)**: **el bucle de reconexión del bridge moría para siempre.** El
      backoff hacía `(long) Math.pow(2, attempts) * 5_000L`, que **desborda un `long`** en el
      intento ~55 → delay **negativo** → `vertx.setTimer()` lanza
      `Cannot schedule a timer with delay < 1 ms` y el `catch` no existe: **el bridge dejó de
      intentar reconectar**. En Naranjal estuvo 18 h `DEGRADED` con el Wayne encendido y
      alcanzable (`nc -zv 192.168.0.20 3011` OK) y el POS mostrando *“Sin conexión con Fusion
      Bridge”*. Fix: `reconnectDelayMs(int)` con saturación (exponente ≤ 20, tope 60 s, mínimo
      1 ms) + `FusionTcpClientBackoffTest`. **Síntoma para reconocerlo**: `/health` DEGRADED, el
      surtidor responde al TCP y en el log del bridge **no hay intentos nuevos**. Tests bridge:
      **88**. Ver `docs/FUSION_BRIDGE.md`.
- [x] **2026-12-06 (v0.46.1)**: **cuadre de caja: la transferencia recibida ya no se cuenta dos
      veces.** `_compute_shift_summary` sumaba `INCOME + TRANSFER_IN` en `income` y además
      reportaba `transfers_recv_amount` aparte → el *Resumen de Caja* mostraba el monto en
      INGRESOS y en TRANSFERENCIAS RECIBIDAS, y el POS, al imprimir el cierre, sumaba
      `cash_income + cash_transfers_in` → **TOTAL EFECTIVO del ticket inflado**. Ahora `income`
      es solo `INCOME`, las transferencias entran **una vez** en el nuevo `total_cash`
      (calculado en el backend, fuente única para ticket, reimpresión y sobrante/faltante) y el
      POS ya no recalcula el total. `receipt-data` también devuelve `total_cash` (antes la
      reimpresión imprimía `$0.00`). Misma corrección en `reports.py` y en `scripts/ventas_turno.sql`.
      Tests: **660** backend (4 nuevos en `test_api_cash.py`). Ver `docs/CUADRE_CAJA.md`.
- [x] **2026-12-06 (v0.46.0)**: **formas de pago con semántica propia**. `is_active` hacía dos
      trabajos (vigente vs. elegible en caja) y eso costó dos incidentes: una venta en efectivo
      se pudo marcar como “CRÉDITO SERCOP” (no entra a caja → cierre con sobrante) y en PAUTE
      **35 facturas de sector público quedaron como TARJETA** y 1 como EFECTIVO. Se agregaron
      `payment_methods.is_counter_payment` y `credit_contract_type` (migración `c9d0e1f2a3b4`),
      el POS filtra los botones y resuelve el crédito **por tipo de contrato sin fallback**
      (`pos/src/lib/utils/credit-method.ts`), y `POST /collect` valida método ↔ contrato (422).
      `/api/pos/dispatches/active` devuelve `contract_type` para el multi-dispositivo.
      Admin: campos nuevos en el formulario. **PAUTE requiere activar `CREDITPU`/`CREDITPR`**
      en su ventana (`docs/ACTUALIZACION.md`, Paso 6b). Tests: **656** backend, **97** POS.
      Ver `docs/FORMAS_DE_PAGO.md`.
- [x] v0.45.0: **crédito de sector público: forma de pago correcta + N° de despacho en el ticket**.
      El POS resolvía el método del crédito público por **nombre** (`includes('CREDITO')`), lo que
      hacía match con *"TARJETA CREDITO/DEBITO"*: la venta quedaba grabada (y **impresa**) como
      tarjeta. Ahora se resuelve por **código** (`CREDITPU` = CREDITO SERCOP, `CREDITPR` de respaldo)
      y sin fallback por nombre. En Naranjal los métodos de crédito existían pero estaban
      **inactivos** (el POS solo recibe `is_active`), por eso la venta caía en la tarjeta. El ticket
      ahora imprime **`DESPACHO: {{order_id}}`** (condicional `{#order}` en `TemplateRenderer`; el
      dato ya viajaba en `fuelData.orderId`). Tests: FusionBridge **74** (3 nuevos), POS **90**.
- [x] v0.44.1: **hosts permitidos por los dev servers (Vite) sin editar código en el servidor**.
      El Admin de Naranjal devolvía *"Blocked request. This host is not allowed."* porque
      `admin/vite.config.ts` tenía la lista **hardcodeada con los hosts de PAUTE**. Ahora la lista =
      valores de PAUTE (respaldo) + **`VITE_ALLOWED_HOSTS`** (coma-separada), igual en el POS.
      Nueva acción `scripts/estacion.sh <estacion> hosts`: escribe el drop-in
      `/etc/systemd/system/{pos,admin}-frontend.service.d/allowed-hosts.conf` desde la ficha
      (`PUBLIC_HOST` + `SERVER_LAN`), recarga systemd y reinicia ambos. `deploy frontend` ahora
      también copia `vite.config.ts` / `svelte.config.js` a la **raíz** del proyecto. De paso:
      `apply_file` ya no dice "aplicado" cuando `tee` falla.
- [x] v0.44.0: **colores fijos por producto** en las tarjetas de selección del POS —
      Eco **verde**, Diésel **naranja**, Súper **beige/blanco hueso** (el resto queda gris).
      Utilidad `pos/src/lib/utils/grade-theme.ts` (`gradeTheme(chave, nombre)`): clasifica por
      código **y** nombre, sin acentos ni mayúsculas, porque cada estación los nombra distinto
      (`ECO_PAIS` en PAUTE vs `EXTRA-ECO` en Naranjal). El nombre del grado siempre va impreso:
      el color nunca es la única señal. Tests: POS **90** vitest. Incluye el fix de
      `scripts/estacion.sh` que descartaba la env `TARGETS` y redesplegaba los 4 componentes.
- [x] v0.43.0: **clientes del exterior**. Cuatro tipos de identificación — `CED` (05),
      `RUC` (04), `PAS` (06) y `EXT` (08, genérico para DNI de Perú / CPF / RUC extranjero).
      PAS/EXT son **solo formato** (3-20 / 1-20 alfanuméricos): sin dígito verificador y **sin
      consulta a DATAGO** (`external_lookup_skipped`, distinto de caída o de config apagada).
      Se eliminó el **fallback silencioso a `05`** en `_sri_id_type`: un tipo desconocido lanza
      `UnsupportedIdTypeError`, deja el despacho `FAILED` con mensaje y no envía nada.
      Migración `b7c8d9e0f1a2` (`persons.id_number` 13→20). POS: componente `IdTypeTabs`
      reusado en las 4 pantallas + registro en línea al cambiar facturación. Tests: **644**
      backend, **85** vitest, `svelte-check` 0 errores.
      **Decisión explícita**: `license_plate` (ANEXO 12) y `X-Idempotency-Key` quedan para otra
      fase; `ZZZ9999` se resuelve con un vehículo creado a mano; factura global y NC son del ERP.

**Próximas tareas (fuente viva: NEXT_SESSION.md).**
- [x] **v0.46.6 (2026-12-08) — clave de acceso SRI correcta y Key49 activado.** `_modulo_11`
      devolvía `0` cuando `11 − (suma mod 11) == 10` (el SRI mapea ese caso a **`1`**): 10,6 % de las
      claves de Naranjal y 8,9 % de PAUTE salían inválidas. Ahora: DV correcto (validado contra 296
      claves reales), **código numérico determinista** (sha256 de `estab|punto|secuencial`, nunca
      `random`) y **`issue_date` leída de la clave** (no “hoy”). Key49 activó su validación a las
      **10:41** y desde entonces `access_key == key49_access_key` en las dos estaciones, 0 rechazos.
      Detalle: `docs/key49/CASO_CLAVE_ACCESO.md`.
- [x] **v0.46.7 — cierre de turno bloqueado con despachos `AUTHORIZED`** (una venta en curso podía
      quedar fuera del cuadre; caso real de **46 min** por la **pistola mal asentada**) y **logging de
      los tres loops de fondo** (uvicorn dejaba el root logger en `WARNING` y sus `logger.info` se
      perdían). Tests: 705.
- [x] **v0.46.8 — deploy sin romper el servicio**: `chown` + limpieza de `__pycache__` después de
      `alembic` y después de cada `npm run build` (ver la regla de deploy).
- [x] **v0.46.11 — ticket de cierre de turno: USUARIO, APERTURA, CIERRE y hora correcta.** El
      ticket recién cerrado salía con `USUARIO:` y `APERTURA:` **en blanco** (leía
      `$shift.user_name` de un store que la página ya había limpiado con `shift.clear()`, y
      `openedAt` iba hardcodeado `''`), y `FECHA`/`HORA` eran el **momento de imprimir**, no el del
      cierre. La reimpresión iba por otro camino y mandaba `opened_at`/`closed_at` como **ISO
      crudo** y `surplus: "0"` (que se colaba al `{#surplus}` del bridge → imprimía
      `SOBRANTE: $ 0`). Ahora hay **un solo constructor**
      (`pos/src/lib/utils/shift-close-ticket.ts` → `buildShiftCloseTicketData`) usado por cierre e
      historial, con fechas en `America/Guayaquil` (`ticket-datetime.ts`), `USUARIO` desde
      `CloseShiftResponse.cashier_name` (campo nuevo; `accounting_cash_code` vuelve a ser solo el
      código contable — antes `/close` mandaba el código y `/receipt-data` el nombre en el mismo
      campo). Tests: backend **706**, POS **108**, bridge **89**. Ver `docs/CUADRE_CAJA.md` §6.6 y
      manual §2.6.5.
- [x] **v0.46.12 — `scripts/fix_payment_method.py` + PAUTE igual que Naranjal.** Nueva herramienta
      para corregir la forma de pago de un despacho ya cobrado (`dispatch_payments`: efectivo →
      transferencia con referencia; dry-run por defecto, `--apply` con respaldo CSV e idempotente;
      mueve el efectivo esperado del turno; **no** reemite la factura SRI — avisa). PAUTE pasó a
      `app ALL=(ALL:ALL) NOPASSWD: ALL` + fuera del grupo `sudo` → deploy automatizado con
      `estacion.sh` en las dos estaciones (medido: Naranjal 33 s, PAUTE 28,7 s). Ambas en
      `v0.46.11`; se borraron 2 archivos sueltos e inútiles en `pos/src` de PAUTE. Bitácoras de las
      dos estaciones al día (la de PAUTE es nueva). Ver `docs/FORMAS_DE_PAGO.md` §6.
- [x] **PAUTE actualizado `v0.40.10` → `v0.46.7`**: migraciones `b7c8d9e0f1a2` y `c9d0e1f2a3b4`,
      `CREDITPU`/`CREDITPR` activos con su `credit_contract_type`, `CAJ000003` corregido a
      `sri_code 19`, contratos 1/2/4 con los 3 combustibles.
- [ ] **23 facturas de jun/jul ($418,76)**: están en el **tenant viejo** de Key49 (anterior al
      5-ago) y no se pueden reconciliar con la API key actual. Decisión fiscal pendiente.
- [ ] PAUTE: 37 ventas CNT EP ($1.206,14) esperando liquidación, 101 `FAILED` ($1.473,06) que no se
      reintentan solos, venta de prueba con TARJETA (`sri_code 19`), rate limiting del login.
- [ ] Naranjal: `CHECK` tiene `sri_code 20` y debería ser `21`.
- [x] **2026-09-13**: `scripts/limpiar_ids_invalidos.py --apply` ejecutado → **198 clientes**
      con `id_number = NULL` (respaldo CSV en `/tmp/ids_invalidos_backup_20260914_023929.csv`).
      El POS ahora pedirá la cédula en su próximo despacho. Backlog de 23 facturas jun/jul
      ($418.76) pendiente de decisión fiscal.
- [ ] **Extranjeros sin cédula ni RUC: no tienen dónde pasar** — el POS solo ofrece Cédula y
      RUC; evaluar tipo Pasaporte (SRI 06) o Consumidor Final (SRI 07). Detalle en NEXT_SESSION.md
- [ ] Auditoría de cambios de facturación: hoy `dispatches.person_id` se sobreescribe al cambiar
      el titular (se pierde el cliente original). Evaluar tabla `dispatch_billing_changes`
- [x] **Reintento automático de facturas “nunca enviadas”** (v0.39.0): loop de fondo
      `run_sri_retry_loop` + regeneración de la clave de acceso al cruzar medianoche
      (Key49 exige `issue_date = hoy`) + cutoff configurable (`sri_retry_max_age_hours`,
      default 72 h). Corregido además el filtro SQL que descartaba ventas con
      `credit_status NULL`. Queda el backlog de **23 facturas jun/jul, $418.76** para
      decisión fiscal (fuera de la ventana de 72 h). Detalle en NEXT_SESSION.md
- [ ] Sercobaco (broker de cédulas) caído: `No existe un contrato activo` → escalar contrato
- [ ] Resolver CODE_REVIEW_FINDINGS.md (26 hallazgos; 🔴 #1 doble conexión TCP
      FusionBridge, 🔴 #2 secuencial fiscal perdido en silencio, 🔴 #4 credenciales
      hardcodeadas en identity_service.py)
- [ ] UI flujo de crédito POS: simplificar botones + indicador persistente "modo crédito"
- [ ] Admin: sección "Despachos con problemas" (cancelar/restaurar sin SQL manual)
- [ ] Admin: editar precios inline en price-lists
- [ ] credit_contracts: agregar payment_method_id (sin buscar por código)
- [ ] Precios programados — cambio automático a las 00:00
- [ ] Pago mixto (efectivo + tarjeta)
- [ ] identity_service.py — mover URL y token a system_config
- [ ] Nginx rate limiting login + prueba E2E admin → POS

## When building

### POS Backend (Python)
- Stack: FastAPI + SQLAlchemy 2.0 (async) + asyncpg + Alembic
- Virtual env: `pos_backend/venv/`
- Run: `source venv/bin/activate && uvicorn app.main:app --reload --port 8080`
- Test: `pytest` (644 tests — endpoints POS + admin /api/admin/*)
- DB dev: `localhost:5433/powerfin_gas` (user: postgres, pass: 1234abcd)
- Test DB: `localhost:5433/powerfin_gas_test`
- DB prod (lectura): `100.97.47.123:5432` (Tailscale) / `192.168.1.25:5432` (LAN)
  — user: agent_llm, ver docs/DB_ACCESS.md
- Medidores mecánicos: modelo + lecturas vinculadas a turnos (abrir/cerrar turno POS)
- **Identificación — cuatro tipos, sin excepciones**: `CED` (SRI 05) · `RUC` (04) ·
  `PAS` (06) · `EXT` (08, genérico para todo documento extranjero que no sea pasaporte).
  `PAS`/`EXT` son **solo formato** (3-20 / 1-20 alfanuméricos), sin dígito verificador y
  **nunca** consultan DATAGO (`requires_external_lookup()`); el POS responde
  `external_lookup_skipped`, que no es una caída del proveedor. `key49_service` **no tiene
  default**: un tipo desconocido lanza `UnsupportedIdTypeError` y no se factura — jamás
  mandar un documento extranjero como `05`.
- **Clave de acceso SRI — tres reglas que no se tocan** (`app/services/access_key_service.py`):
  1. **Dígito verificador**: módulo 11 sobre los primeros 48 dígitos, `11 → 0` y **`10 → 1`**
     (devolver `0` cuando toca `1` invalida ~9 % de las claves — pasó hasta v0.46.5).
  2. **Código numérico determinista**: `SHA-256("powerfin-pos/sri/codigo-numerico/v1|estab|punto|secuencial")`.
     **Nunca `random`**: un reintento o una reimpresión deben reproducir la clave ya impresa. El
     namespace es fijo; cambiarlo cambia la identidad de todos los comprobantes futuros.
  3. **`issue_date` se lee de la clave** (`access_key_issue_date`), no de “hoy”: la fecha viaja dentro
     de la clave y Key49 valida que coincidan (`DATE_MISMATCH`).
  `access_key_mismatches()` replica localmente esas validaciones (DV, fecha, serie, secuencial, RUC,
  ambiente, tipo de emisión) y se registra en el log antes de cada envío.
- **Cuadre de caja — un solo lugar para la fórmula**: `_compute_shift_summary` devuelve
  `total_cash` (efectivo esperado) y de ahí salen el ticket, la reimpresión y
  `surplus`/`shortage`. **Nunca recalcular el total en el POS.** `INCOME` y `TRANSFER_IN` son
  rubros **separados**: si se suman juntos en `income` y además se muestran aparte, la
  transferencia recibida aparece dos veces (pasó hasta v0.46.0) → `docs/CUADRE_CAJA.md`.
- **Formas de pago — dos preguntas, dos campos** (`docs/FORMAS_DE_PAGO.md`):
  `is_counter_payment` = ¿se elige a mano en caja? · `credit_contract_type` =
  `INDEFINIDO` | `NO_INDEFINIDO` | NULL. Los métodos de crédito (`CREDITPU`/`CREDITPR`) van
  **`is_active = true`** (el POS los resuelve por tipo de contrato, **sin fallback**) pero
  **`is_counter_payment = false`** (no son botones). Un método con `credit_contract_type`
  nunca es de mostrador (el admin lo rechaza con 422). `POST /collect` valida
  método ↔ contrato y responde 422 si no cuadran: sin eso, una venta en efectivo marcada
  como “crédito” no entra a la caja, y un despacho a crédito cobrado con tarjeta no descuenta
  cupo (pasó en Naranjal y en PAUTE).

### FusionBridge (Java)
- Java package base: `com.powerfin.pos.bridge.*`
- Quarkus annotations: `@ApplicationScoped`, `@RunOnVirtualThread` (I/O), `@Scheduled`, `@ConfigProperty`
- Logging: `io.quarkus.logging.Log` — never `System.out.println`
- Rescate de surtidor: `POST /api/dispatch/reauth` → `REQ_PUMP_REAUTH_ID_XXX` es el **único**
  comando que saca un surtidor de `PAUSED` → `docs/SOP_DESTRABAR_SURTIDOR_PAUSED.md`
- Surtidor en `CALLING` ("LLAMANDO"): **no es un bloqueo**, es el switch de pistola. En `CALLING`
  se puede vender; el corte de energía al armario limpia el latch de la placa y un pump sin
  eventos nuevos se resincroniza reiniciando el **bridge** (no el Fusion)
  → `docs/SOP_DESTRABAR_SURTIDOR_CALLING.md`
- **SSE (`/api/events`): toda suscripción al `StationEventBus` debe cancelarse** cuando el
  cliente se va. Una suscripción viva retiene el `RoutingContext` completo (~30 KB) y el
  `EventSource` del POS reconecta cada ~3 s → fuga de ~1.000 objetos/día que termina en
  `OutOfMemoryError` (pasó el 2026-11-21). Patrón vigente en `sse/SseEventResource.java`:
  `Map<SseEventSink, Client>` + `unregister(sink)` al cerrar/fallar + barrido con heartbeat
  → `docs/FUSION_BRIDGE.md`
- **`Restart=always` NO cubre un JVM colgado** (el proceso no termina). Un bridge que acepta
  TCP y no responde a `/health` en 5 s se detecta con `curl -m 5 :8090/health` desde el
  servidor; la recuperación automática depende del watchdog + `MemoryMax` del cgroup, que
  **viven en el servidor y no viajan en el JAR**
- **Versión**: el string de `/health` debe espejar el tag del proyecto, no es un contador
  propio (quedó congelado en `0.19.5` durante ~4 meses). Hoy el literal dice `0.39.4`
  (`BridgeHealthResource.java:36`) y el proyecto va en `v0.40.10`: está desfasado y hay que
  derivarlo de la versión del build, no hardcodearlo (pendiente en `NEXT_SESSION.md`)
- Test: `./mvnw test` (71 tests)

### Powerfin POS (SvelteKit)
- Svelte components: PascalCase (e.g. `DispenserCard.svelte`), TS files: kebab-case
- No business logic in Svelte components — use `$lib/api/` and stores
- **Ticket de cierre de turno**: un solo constructor (`src/lib/utils/shift-close-ticket.ts`)
  para el cierre y la reimpresión. Fechas/horas del ticket **siempre** en `America/Guayaquil`
  (`src/lib/utils/ticket-datetime.ts`), nunca `toLocaleString('es-EC')` suelto: la tablet puede
  estar en UTC. El `USUARIO` sale de `cashier_name` (el store `$shift` ya está limpio al imprimir).
- Print policy config: `PRINTER_POLICY` env var (ALWAYS | ASK | NEVER)
- ESC/POS library: `escpos-coffee` 4.1.0
- **Interlineado del ticket**: **`ESC 2`** (default del equipo), constante `LINE_SPACING` en
  `TemplateRenderer` (v0.45.3). Medido en una **3nStar RPT004** real con hoja de calibración:
  `ESC 3 0`, `ESC 3 24` y `ESC 3 30` imprimen **idéntico** (la firmware **ignora `ESC 3`** para
  líneas de texto → letras montadas); `ESC 2` **sí se obedece** y es legible; Font A (`ESC M 0`)
  también se obedece pero la letra queda demasiado grande para el ticket. Por eso **no se impone
  un pitch**: se le pide al equipo el suyo (varía por modelo, ~30 puntos). Aplica a los 3
  documentos (combustible, movimiento de caja, cierre de turno). **Sin línea en blanco antes de
  las separadoras** (v0.45.4): con el pitch por defecto el salto natural ya deja aire y el `LF`
  extra duplicaba el hueco. Las líneas de relleno `.` del bloque de firma también se quitaron: eran
  para fingir aire cuando el interlineado era 0. El espacio para la firma se hace con el tag
  **`[FEED n]`** (`ESC d n`: imprime y avanza n líneas) → `[FEED 3]` antes de `FIRMA:`.
  ⚠️ **Cada etiqueta de cierre `{/xxx}` va sola en su línea**: `skipConditional` arrastra lo que
  comparta línea con el cierre (ya causó dos bugs: `{/subsidy_amount}` se tragaba
  `DOCUMENTO CON VALIDEZ TRIBUTARIA`).
- Test: `npm run test && npm run check` (85 vitest tests, 0 TS errors)

### Powerfin Admin (SvelteKit) — proyecto independiente
- Admin es un proyecto SvelteKit **separado** en `admin/`
- NO comparte build, package.json, ni dependencias con `pos/`
- Para estándares visuales, colores, componentes, y patrones UI: `docs/admin/UX_STANDARDS.md`
  ⚠️ UX_STANDARDS.md es PRESCRIPTIVO para admin/ y DESCRIPTIVO para pos/.
  NUNCA refactorizar pos/ solo por estética o consistencia con admin/.
- Responsive: mobile-first con Tailwind (sm/md/lg/xl/2xl)
- Charts: Chart.js 4.x + svelte-chartjs (ligero wrapper)
- Export: PDF (reportlab) + Excel (openpyxl) — generación en backend
- Auth: username + password (no PIN), JWT 4h, role-based permissions
- Roles: ADMIN (full), SUPERVISOR (read+export), DISPATCHER (sin acceso)
- Soft-delete para entidades con integridad referencial (users, products, grades)
- Paginación obligatoria en todos los endpoints admin
- Sin tests unitarios frontend por ahora (lógica admin cubierta por pytest 560)
- Deploy: Nginx location /admin → SPA estática, independiente de /pos

## Deploy (resumen — ver docs/DEPLOY_QUICK.md)

### Regla: **ningún deploy sin orden explícita del humano**

Un deploy a producción se hace **solo cuando el usuario lo ordena**, con la estación **sin clientes**
y con todo preparado de antemano, para que el corte sea mínimo (~1 s). El objetivo es no perder un
despacho de combustible en curso.

**Fuera de la ventana — preparar, sin tocar producción**

1. Código cerrado y **suite completa de tests en verde**.
2. `git commit` + `git tag` hechos (el repo es el respaldo).
3. Resumen al usuario: qué cambia y qué riesgo tiene.
4. **Esperar la orden.** No desplegar “para terminar bien” una tarea ni como paso de verificación.
   Tampoco editar archivos por iniciativa propia: las mejoras se proponen.

**Ventana — solo con la orden dada**

5. Verificar y **reportar antes de ejecutar**:
   - `0` despachos en curso (`status IN ('AUTHORIZED','COMPLETED')`)
   - surtidores en `IDLE` (`curl -s http://<servidor>:8090/api/dispensers`)
   - el usuario confirma que **no hay clientes en patio**
6. Desplegar (**medido 2026-12-15**: ~30 s con el `npm run build` del POS; corte **~1 s backend +
   ~3 s POS**; solo backend ~3-5 s):

   ```bash
   ./scripts/estacion.sh naranjal deploy backend frontend --host remote   # Naranjal
   ./scripts/estacion.sh paute   deploy backend frontend --host remote   # PAUTE (igual desde 2026-12-15)
   ```

   `deploy-to-server.sh` queda como legado; la vía vigente en las dos estaciones es `estacion.sh`.

7. Verificar **sin esperar ventas**: `systemctl is-active pos-backend`, `/health`, 0 tracebacks en
   `journalctl`, `md5sum` servidor vs local y (desde v0.46.7) los tres loops en el journal
   (`pos.cleanup`, `pos.sri_sync`, `pos.key49`).
8. Si algo falla: **rollback** re-desplegando el tag anterior (~3 s). `/opt/powerfin/pos` **no** es
   repo git, así que no existe `git checkout` en el servidor.

> **`alembic` corre como root y deja `__pycache__` de root.** El unit de `pos-backend` trae un
> `ExecStartPre` que borra `__pycache__` **como `app`**: con directorios de root ese `rm` devuelve 1,
> el `ExecStartPre` falla y **el servicio no arranca** (PAUTE, 2026-12-08: migraciones aplicadas y
> backend caído). Desde **v0.46.8** el script hace `chown -R app:app` + limpia el caché después de
> migrar; y después de cada `npm run build` devuelve `.svelte-kit`, `build` y `node_modules/.vite`
> a `app`. Si alguna vez se toca el script, **no quitar esos `chown`**.

> **`sudo` por estación**: **ambas** tienen `app ALL=(ALL:ALL) NOPASSWD: ALL` en
> `/etc/sudoers.d/powerfin` y `app` fuera del grupo `sudo` (Naranjal desde siempre; PAUTE desde
> **2026-12-15**). El deploy se automatiza igual en las dos:
> `./scripts/estacion.sh <estacion> deploy backend frontend --host remote`.
> Si alguna vez `sudo -n true` falla, el humano crea el drop-in y valida con `sudo visudo -c`
> (ver `docs/DEPLOY_QUICK.md` → Trampas conocidas).

> **SSH por estación (desde 2026-12-16)**: cada servidor tiene su propia llave en la máquina de
> desarrollo, con nombre descriptivo y alias en `~/.ssh/config`:
> `ssh neoguayas-paute` → `~/.ssh/NEOGUAYAS_PAUTE` (`100.97.47.123`);
> `ssh neoguayas-naranjal` → `~/.ssh/NEOGUAYAS_NARANJAL` (`100.100.51.22`).
> No usar `~/.ssh/id_rsa` (corrupto). Si falla la autenticación:
> `ssh-copy-id -i ~/.ssh/<LLAVE_ESTACION>.pub app@<IP>` y verificar con `ssh -o BatchMode=yes <alias> true`.

> El deploy **no** compila el backend ni instala dependencias. Si cambia `requirements.txt` o
> `package.json`, hay pasos manuales extra: eso ya **no** es una ventana de segundos y necesita su
> propia autorización.

```bash
# Desde la máquina dev (2 rutas según red)
./scripts/deploy-to-server.sh all          # → Tailscale app@100.97.47.123 (default)
./scripts/deploy-to-server.sh all local    # → LAN app@192.168.1.25 (solo oficina)

# En el servidor
powerfin-gas deploy-all        # backend + frontend + admin (auto-run alembic)
powerfin-gas status            # servicios + health :8080 :8090 :5173 :5174
powerfin-gas backup-db         # pg_dump + auto-limpieza
powerfin-gas migrate-db        # migraciones Alembic manuales si no hay auto
```

## Reenviar facturas a Key49 (procedimiento)

> Fuente autoritativa: `docs/SOP_REENVIO_SRI_KEY49.md`. Resumen operativo:

**Diagnóstico previo** (siempre, antes de tocar nada):

```sql
-- PENDING sin factura = nunca llegó a Key49 (no lo toca el reconciler)
SELECT d.dispatch_id, d.order_id, d.sequential_number, d.total, d.created_at::date,
       p.id_type, p.id_number, p.name, d.sri_messages
FROM dispatches d LEFT JOIN persons p ON p.person_id = d.person_id
WHERE d.sri_status = 'PENDING' AND d.key49_invoice_id IS NULL
  AND d.status <> 'CANCELLED'
  AND d.credit_status IS DISTINCT FROM 'PENDING_BULK_INVOICE'
ORDER BY d.created_at;
```

**Ojo**: el reconciler de fondo (cada 120 s) **solo lee** Key49 y **solo** filas que
ya tienen `key49_invoice_id`. Un `PENDING` sin ese id **no se envía solo**: el reenvío
es **siempre manual**. Y el `retry-sri` HTTP **no recalcula la clave** → solo sirve el
mismo día de emisión.

### Factura del mismo día

```bash
# en el servidor
TOKEN=$(curl -s -X POST http://localhost:8080/api/admin/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"ADMIN","password":"CLAVE"}' | jq -r .access_token)

curl -s -X POST "http://localhost:8080/api/pos/dispatches/<ORDER_ID>/retry-sri" \
  -H "Authorization: Bearer $TOKEN"
```

### Factura de días anteriores (o “referencia fantasma” 404) — el método usado el 2026-09-13

Único camino que **regenera la clave de acceso con la fecha de hoy**. Corre **desde la
máquina de desarrollo** contra la BD de producción (no requiere SSH ni token):

```bash
cd pos_backend && source venv/bin/activate

# 1. clasificar (sin llamadas a Key49)
python scripts/recover_pending_invoices.py --classify-only

# 2. dry-run (reconcilia contra Key49 por access_key → no duplica)
DATABASE_HOST=100.97.47.123 DATABASE_PORT=5432 DATABASE_NAME=powerfin_gas \
DATABASE_USER=agent_llm DATABASE_PASSWORD=... PYTHONPATH=. \
  python scripts/recover_pending_invoices.py --dispatch-id <ID> --min-age-hours 0 --limit 1

# 3. ejecutar (agregar --execute)
DATABASE_HOST=100.97.47.123 DATABASE_PORT=5432 DATABASE_NAME=powerfin_gas \
DATABASE_USER=agent_llm DATABASE_PASSWORD=... PYTHONPATH=. \
  python scripts/recover_pending_invoices.py --dispatch-id <ID> --min-age-hours 0 --limit 1 --execute
```

- `--min-age-hours` por defecto es **24** → una factura del mismo día se omitiría:
pasar `--min-age-hours 0`.
- Otras opciones: `--month 2026-06`, `--limit N`, `--sync-existing` (solo refresca
desde Key49 sin reemitir), `--shard i/N`.
- Reporte JSON en `/tmp/k49_recovery.json`.
- **Verificar después**: `sri_status` debe quedar `NOTIFIED` o `AUTHORIZED` y
`key49_invoice_id` no nulo. Si queda `CREATED/SENT`, el reconciler lo pasa a
`NOTIFIED` en ~2 min.
- **Efecto en el ticket**: la clave impresa deja de coincidir (el código numérico se
regenera). Una **reimpresión** desde historial sale con la clave correcta.

## Connectivity tests (from server)

```bash
# Test Synergy
echo -n "00012|5|2||ECHO||||^" | nc -v 192.168.1.20 3011

# Test printer
nc -zv 192.168.1.31 9100

# Health check
curl -s http://localhost:8080/health   # POS Backend
curl -s http://localhost:8090/health   # FusionBridge

# Start all
./start.sh stop && ./start.sh backend && ./start.sh bridge && ./start.sh pos

# Build admin (independiente)
cd admin && npm run build
```

> ⚠️ Las IPs de los ejemplos son de la LAN de oficina (192.168.1.x). Las reales se
> configuran en BD (dispensers.printer_ip/printer_port, system_config). No hardcodear.
