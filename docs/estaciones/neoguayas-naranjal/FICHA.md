# NEOGUAYAS NARANJAL — ficha

**Segunda estación.** Instalación nueva, en curso. Sucesora de PAUTE como referencia de puesta en
marcha multi-sucursal.

| | |
|---|---|
| Empresa | NEOGUAYAS *(confirmar si la razón social / RUC del establecimiento es la misma que PAUTE o es otra)* |
| Sucursal | NARANJAL |
| Estado | 🟡 **En instalación** |
| Fecha de inicio | 2026-11-24 |

## Estado real al 2026-11-25

| Etapa | Estado | Evidencia |
|---|---|---|
| Red del Synergy | ✅ | **`192.168.0.20`** (IP fija nueva, 2026-11-26) en la **LAN definitiva `192.168.0.0/24`**, `.20` reservada en DHCP: ping 3/3, misma MAC, protocolo OK. Antes `192.168.10.20` |
| Protocolo Fusion | ✅ | `ECHO` responde con longitud correcta; `RES_FCRT_*` completos |
| `ATO` | ✅ **300 s** (venía en 0) | leído por protocolo (ver EQUIPOS.md) |
| `Retries=4` / `ZeroSale=NO` | ✅ | confirmado por el usuario en la GUI |
| Precios de los 3 grados | ✅ cargados | **SUPER $5.489** (actualizado 2026-11-26) · EXTRA-ECO $3.124 · DIESEL $3.063 |
| Límites de venta | ✅ sin límite | `MXAM=0` · `MXVO=40000` (igual que PAUTE) |
| Dispensadores cableados | ✅ **3 de 3** | **pumps 1-2** (diésel, `COM40`) · **pumps 3-4** (gasolina, `COM41`) · **pumps 5-6** (EXTRA-ECO+DIESEL, `COM42`), los tres verificados en `ST=IDLE`. ⚠️ `AM` = ventas del sistema anterior |
| Prueba de preset | ✅ 4/4 pistolas | `pump 5/6 × HO=1/2` → `ST=AUTHORIZED`, vuelta limpia a `IDLE` |
| Mapeo producto↔pistola | ✅ **10/10** | levantando cada pistola se leyó `ST=CALLING` con `HO` y `GR`, comparado con el display: **sin cruce** en ningún armario |
| Prueba con Synergy real | ✅ **3 de 4 despachos** | 1 ECO $5.00 + 2 DIESEL $1.00 cobrados correctos. El 4.º quedó atascado en `FUELLING` (bug 1 del proyecto) |
| Caja | 🟡 | egreso $5.00 + depósito $200 probados; el saldo negativo destapó el bug del "Resumen de Turno" |
| Impresoras de isla | ❌ | escaneo de `9100` en todo el /24 → 0 resultados |
| Servidor / backend / bridge | ❌ | no existe todavía en esta red |
| BD propia (PostgreSQL) | ❌ | pendiente de crear |
| Tailscale de la sucursal | ❌ | sin nodo |
| Cloudflare / dominio | ❌ | sin túnel |

Detalle cronológico: [BITACORA.md](BITACORA.md) · Plan: [PUESTA_EN_MARCHA.md](PUESTA_EN_MARCHA.md).

## Datos del equipo (leídos por protocolo, 2026-11-24/25)

| Campo | Valor |
|---|---|
| IP | **`192.168.0.20`** (desde 2026-11-26) |
| IP anterior | `192.168.10.20` (hasta 2026-11-25) |
| MAC | `68:1d:ef:4f:ea:cc` (OUI Wayne/Dover) |
| Hardware / SO | V2 / Windows |
| Firmware | **`Rel-5.21.1`** — build `2026-01-28 16:51:51`, commit `148dd0b6…` |
| Site name | `SNA = NEOGUAYAS`, `SNR = 1`, `SPN` vacío |
| Moneda / país | `USD` (`$`) / `EC` |
| Autorización externa | `EBA` y `CES` = `SSF_TRANS_ENABLED` ✅ |
| Dispensadores | **6 pumps · 10 pistolas · 3 grados · 3 tanques** |

## Diferencias con PAUTE que importan

| | PAUTE | **NARANJAL** |
|---|---|---|
| Firmware | Rel-5.19.1 | **Rel-5.21.1** (2 versiones más nueva) |
| Pumps / pistolas | 8 / 10 | **6 / 10** |
| Armarios | 4 | **? (levantamiento físico pendiente)** |
| Pistolas en gasolineras | H1=EXTRA, H2=SUPER | **H1=SUPER, H2=EXTRA-ECO (invertido)** |
| Pumps 5-6 | gasolina | **EXTRA-ECO + DIESEL** |
| Nombre del grado 2 | `ECO_PAIS` | consola dice **`EXTRA-ECO`** → definir código en BD (viaja al SRI) |

## Pendiente de decisión (no técnico)

- Código del grado 2 en el catálogo (`ECO_PAIS` como PAUTE vs `EXTRA` vs otro): afecta la
  **factura electrónica**, no solo la pantalla.
- ~~Tope por monto en las bombas~~ → **RESUELTO 2026-11-25: sin límite**, igual que PAUTE.
  Se mantiene `MXAM = 0` y `MXVO = 40.000 gal`. Evidencia de que `0` significa *sin límite* y no
  *venta inválida*: PAUTE opera con el mismo esquema y tiene 39.686 despachos. Riesgo asumido:
  ni el Fusion ni nuestro POS/backend aplican tope (verificado por código).
- `SPN` (site name) vacío en la consola.
- `SPN` (site name) vacío en la consola.

## Archivos relacionados

- [BITACORA.md](BITACORA.md) — registro cronológico de lo ejecutado en campo
- [RED_Y_ACCESOS.md](RED_Y_ACCESOS.md) · [EQUIPOS.md](EQUIPOS.md) · [TOPOLOGIA_DISPENSADORES.md](TOPOLOGIA_DISPENSADORES.md) · [PUESTA_EN_MARCHA.md](PUESTA_EN_MARCHA.md)
- [preset_test.py](preset_test.py) — herramienta de pruebas (`--status`, `--watch`, `--debug`)
