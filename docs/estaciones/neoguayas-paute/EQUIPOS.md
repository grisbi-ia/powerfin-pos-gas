# NEOGUAYAS PAUTE — inventario de equipos

## 1. Consola Wayne Synergy (controlador de patio)

| Campo | Valor | Origen |
|---|---|---|
| Modelo | Wayne Synergy / Fusion FCC, **Hardware V2** | docs (`FUSION_PROTOCOL.md`) |
| Sistema | **Windows** | docs + confirmado por TTL 128 |
| IP / puerto | `192.168.1.20` : `3011` | docs + bridge |
| MAC | `68:1d:ef:31:53:86` (OUI Wayne/Dover) | docs |
| Firmware | **Rel-5.19.1** | docs (validado 2026-05) — **no re-verificado hoy**: el servidor no anuncia subred por Tailscale y no hay acceso SSH desde la laptop |
| Cifrado | ninguno (`crypt = 5`) | docs |
| Keep-alive | `ECHO` cada 120 s, timeout 360 s | docs |
| **ATO** | **300 s** (el doc dice 180 — la consola manda) | verificado por el usuario, 2026-11-25 |
| Retries / ZeroSale | `4` / `NO` | docs (histórico de validación) |

Configuración del site: `SNA = NEOGUAYAS`, moneda USD, formato de fecha `dd/mm/yyyy`,
autorización externa habilitada (`EBA`/`CES` = `SSF_TRANS_ENABLED`).

## 2. Servidor de aplicación

| Campo | Valor |
|---|---|
| Hostname | `neoguayas2` |
| SO | Debian 12, instalación directa (**sin Docker**) |
| Usuario de despliegue | `app` |
| IP LAN | `192.168.1.25` |
| IP Tailscale | `100.97.47.123` |
| CLI de operación | `powerfin-gas` (`status`, `deploy-all`, `backup-db`, `migrate-db`) |
| Servicios | POS Backend (FastAPI `:8080` local), FusionBridge (Quarkus `:8090`), POS (`:5173`), Admin (`:5174`), nginx, PostgreSQL 5432, `cloudflared` |

Detalle de puertos y accesos: [RED_Y_ACCESOS.md](RED_Y_ACCESOS.md).

## 3. Impresoras de isla (ESC/POS, socket TCP crudo, sin CUPS)

| IP | Puerto | Atiende |
|---|---|---|
| `192.168.1.21` | 9100 | SURT-02 (isla 2) y SURT-04 (islas 4) |
| `192.168.1.22` | 9100 | SURT-01 (isla 1) y SURT-03 (isla 3) |

Configuradas **en la tabla `dispensers`** (`printer_ip` / `printer_port`), no en código.
`printer_policy = ASK`.

## 4. Dispensadores

**4 armarios · 8 pumps · 10 pistolas.** Mapeo completo en
[TOPOLOGIA_DISPENSADORES.md](TOPOLOGIA_DISPENSADORES.md).

## 5. Base de datos

`powerfin_gas` en PostgreSQL del mismo servidor.

| | |
|---|---|
| Usuario de lectura/escritura | `agent_llm` |
| Acceso | `100.97.47.123:5432` (Tailscale) · `192.168.1.25:5432` (LAN) |
| Contraseña | ver `CREDENCIALES.md` (⚠️ hoy también está en `docs/DB_ACCESS.md`, versionado) |

## No inventariado (pendiente)

- Cámaras / NVR de la estación.
- PCs de caja o de oficina.
- Switch / router reales (marca, modelo, VLANs).
- UPS y protecciones eléctricas.
