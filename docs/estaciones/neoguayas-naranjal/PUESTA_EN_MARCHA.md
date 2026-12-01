# NEOGUAYAS NARANJAL — puesta en marcha

Checklist de instalación, en el orden en que se puede ejecutar sin bloquearse.
Actualizar `[ ]` → `[x]` con fecha al completar.

---

## Fase 1 — Consola Wayne Synergy

- [x] **Red**: `192.168.10.20` con `192.168.10.0/24`, ping 1.4 ms, TTL 128 (2026-11-24)
- [x] **IP fija reasignada**: **`192.168.0.20`** en la **LAN DEFINITIVA `192.168.0.0/24`** (2026-11-26), `.20` reservada en el DHCP — ping 3/3,
      misma MAC, protocolo Fusion y configuración intactos; la IP anterior ya no responde
- [x] **Protocolo Fusion** en `:3011`: `ECHO` + `RES_FCRT_*` OK (2026-11-24)
- [x] **Identidad registrada**: MAC `68:1d:ef:4f:ea:cc`, `Rel-5.21.1`, HWV V2
- [x] **`ATO` = 300 s** (venía en `0` = sin timeout) — *2026-11-25*
- [x] **Precios reales** de los 3 grados (SUPER 5.517 · EXTRA-ECO 3.124 · DIESEL 3.063) — *2026-11-25*
- [x] **Actualización de precio SUPER**: `5.517` → **`5.489`** (verificado por protocolo en las dos
      pistolas de SUPER) — *2026-11-26*
- [x] **`Retries = 4`** en `Forecourt Manager → Pumps → Pump N → Transaction Engine` — *confirmado por el usuario 2026-11-25*
- [x] **`ZeroSale = NO`** en la misma pantalla — *confirmado por el usuario 2026-11-25*
- [ ] **`SPN`** (site name) — decidir si se configura
- [ ] **`MXAM`** — decidir tope por monto (hoy `0` = sin tope)
- [ ] **Niveles de tanque** ajustados a la operación (hoy los de fábrica)
- [ ] Cerrar **SMB (445)** en el Windows del Synergy cuando no se use

> ⚠️ `Retries` / `ZeroSale` / `ATO` son parámetros del Transaction Engine: **no se aplican hasta
> reinicializar cada bomba**. Método B = desconectar el cable serial ~10 s y reconectar
> (`docs/CONFIGURACION_WAYNE.md`, Paso 2). Hacerlo **una bomba a la vez**, verificando antes de
> pasar a la siguiente.

## Fase 2 — Dispensadores

- [x] Cablear los 6 pumps — **3 de 3 armarios verificados en `ST=IDLE`**: `COM40` (pumps 1-2, diésel),
      `COM41` (pumps 3-4, gasolina), `COM42` (pumps 5-6, EXTRA-ECO+DIESEL) — *2026-11-26*
- [x] Verificar `ST = IDLE` en el armario #3 tras reconexión — *2026-11-26*
- [x] Verificar `ST = IDLE` en pumps 1-2 (diésel) y 3-4 (gasolina) — *2026-11-26*
- [ ] Reinicializar Transaction Engine por Método B tras los cambios de la Fase 1
- [x] **Transaction Engine inicializado — NO requiere Método B**: las 4 pistolas del armario #3
      aceptaron preset (`ST=AUTHORIZED`) → `ATO=300`, `Retries=4` y `ZeroSale=NO` ya están activos — *2026-11-25*
- [x] **Prueba de preset por pistola — 10 de 10**: pumps 5-6 (2026-11-25) + pumps 1-2 y 3-4
      (2026-11-26), todas `ST=AUTHORIZED` con `PR=1.000` y cancelación limpia a `IDLE`.
      Corridas con [`preset_test.py`](preset_test.py)
- [x] **Confirmar el producto físico de cada pistola** del armario de diésel (pumps 1-2): levantando
      la pistola se leyó `ST=CALLING` con `HO=1` y `GR=3` → DIESEL en ambos lados — *2026-11-26*
- [ ] **Confirmar `HO → GR` en los armarios de GASOLINA** (pumps 3-4 y 5-6): son los críticos,
      porque tienen dos grados por lado y un cruce cobra EXTRA a precio de SUPER
- [x] **Levantamiento físico**: armarios **#1** (`COM40`, pumps 1-2 diésel), **#2** (`COM41`,
      pumps 3-4 gasolina) y **#3** (`COM42`, pumps 5-6) — numeración confirmada por el usuario — *2026-11-26*
- [x] **Lados A/B** de los **tres** armarios verificados levantando pistolas — *2026-11-26*
- [x] **Grados por pistola** de los tres armarios verificados (10/10 coinciden con la config del
      Fusion, sin cruce de productos) — *2026-11-26*
- [ ] `printer_ip` de cada isla y `emission_point_id` de cada armario

## Fase 3 — Impresoras de isla

- [ ] Instalar y conectar las impresoras ESC/POS (socket TCP `:9100`, **sin CUPS**)
- [ ] Asignar IP fija a cada una (reservar en el DHCP del router)
- [ ] Probar `nc -zv <ip> 9100`
- [ ] Definir política: `printer_policy` = `ALWAYS` / `ASK` / `NEVER` (PAUTE usa `ASK`)

## Fase 4 — Servidor

- [x] **Debian 13** (Trixie, kernel 6.12), instalación directa, **sin Docker** — *2026-11-30*
- [x] Servidor en **`192.168.0.25`** (16 GB RAM, 221 GB disco) — *2026-11-30*
- [x] `powerfin-gas` instalado en `/usr/local/bin` + `app` con `sudo` sin contraseña — *2026-11-30*
- [x] Java 21.0.13 · Python 3.13.5 · **PostgreSQL 17.12** · Node 22.23.5 · nginx — *2026-11-30*

## Fase 5 — Base de datos (propia, no compartida)

> El backend es **single-station**: no existe tabla/columna `station`. Naranjal necesita su propia
> instancia de PostgreSQL y su propio backend.

- [x] BD `powerfin_gas` + `powerfin_gas_test` creadas — *2026-11-30*
- [x] `alembic upgrade head` → `a1b2c3d4e5f6`, 30 tablas — *2026-11-30*
- [ ] Cargar catálogo: `company_info`, `products`, `grades`, `tax_types`, `product_categories`
      → con el precio **vigente al día de la carga**, leído de esta consola (**SUPER `5.489` al
      2026-11-26**). ⚠️ Los precios **no se comparan ni se copian** de otra sucursal: cambian mes a mes
- [ ] Cargar `emission_points` (establecimiento + puntos de emisión con su secuencial SRI)
- [ ] Cargar `dispensers` (código, nombre, `printer_ip`, `printer_port`, `sort_order`)
- [ ] Cargar `hoses` **desde el levantamiento físico** (nunca clonando PAUTE)
- [ ] Cargar `payment_methods`, `price_lists` + items
- [ ] Crear usuarios y roles (`ADMIN`, `SUPERVISOR`, `DISPATCHER`)
- [ ] `system_config`: `fusion_bridge_url`, `printer_policy`, `accounting_branch_code`, etc.
- [ ] Credenciales de SRI / Key49 (definir si se usa el mismo tenant u otro)

## Fase 6 — Backend, bridge y frontends

- [x] POS Backend (`:8080`, solo `127.0.0.1`) — *2026-11-30*
- [x] FusionBridge (`:8090`) con **`FUSION_IP=192.168.0.20`** + `MemoryMax=1200M` — *2026-11-30*
- [x] POS (`:5173`) y Admin (`:5174`) como `app` — *2026-11-30*
- [x] nginx: POS en `https://192.168.0.25/`, **Admin en `:8443`** (el proyecto admin no tiene
      `paths.base`, publicarlo en `/admin` da 404) — *2026-11-30*
- [x] `/health` → `{"status":"UP","fusionConnected":true}` contra `192.168.0.20` — *2026-11-30*

## Fase 7 — Acceso remoto y operación

- [x] Nodo Tailscale `neoguayas-narnajal` = `100.100.51.22` — *2026-11-30*
      ⚠️ **pendiente**: `ufw` no aplica a la tailnet (`ts-input` corre antes) → definir ACLs
- [x] Firewall con perímetro = LAN: `443`/`8443` desde `192.168.0.0/24`; debug (`5173`/`5174`/`8090`)
      solo por IP de soporte — *2026-12-01* · script `/opt/powerfin/bin/ufw-naranjal.sh`
      (origen: `scripts/ufw-naranjal.sh`) · detalle en [RED_Y_ACCESOS.md](RED_Y_ACCESOS.md)
- [ ] Cloudflare Tunnel + dominio propio (PAUTE usa `neoguayas-paute.apx5.com`)
- [ ] `powerfin-gas backup-db` programado
- [x] Watchdog del bridge cada 60 s (trata `503` como vivo) + `MemoryMax=1200M` — *2026-11-30*
- [ ] Turno de prueba completo: apertura → 3 despachos (uno por grado) → factura → cierre

## Fase 8 — Validación antes de operar en real

- [ ] Preset por MONTO y por VOLUMEN en cada pistola
- [ ] Despacho cancelado / preset huérfano: verificar que a los **300 s (ATO)** la bomba vuelve a `IDLE`
      y que `dispatch_cleanup` no deja basura
- [ ] Reimpresión de ticket
- [ ] Factura electrónica aceptada por el SRI
- [ ] Cierre de turno con cuadre de caja
- [ ] Prueba E2E formal Admin → POS (pendiente también en PAUTE)

---

## Bloqueos actuales (2026-11-30)

| Bloqueo | Impacto |
|---|---|
| **Los 6 surtidores reportan `CLOSED`** (2026-11-30) | el POS no puede autorizar despachos. El bridge está OK (`connected: true`); revisar energía/cable de `COM40/41/42` |
| Sin impresoras en la red | no se puede probar impresión |
| `ufw` no cubre la tailnet | `:8090` (API del bridge sin token) alcanzable desde cualquier nodo del tailnet → definir ACLs. **Ojo**: para la tailnet y el túnel futuro quien corta es **nginx** (`deny all` fuera de `192.168.0.0/24`), no `ufw` |

> **Transacciones heredadas de fábrica (pumps 5-6, `AM=1.00` y `AM=25.00`)**: **quedaron en 0.00**
> durante las pruebas de preset del 2026-11-25 (`REQ_PUMP_CLEAR_PRESET` las limpió). Ya no hay nada
> pendiente por liquidar ni ruido que esperar al conectar el POS.
