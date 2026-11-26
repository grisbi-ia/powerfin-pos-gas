# NEOGUAYAS NARANJAL — inventario de equipos

> Todos los datos de la consola fueron **leídos por protocolo Fusion** (puerto 3011) el
> **2026-11-24/25**. No se copiaron de PAUTE.

## 1. Consola Wayne Synergy

| Campo | Valor |
|---|---|
| Modelo | Wayne Synergy / Fusion FCC, **Hardware V2** (`HWV=V2`) |
| Sistema | **Windows** (`OS=Windows`) |
| IP / puerto | **`192.168.0.20`** : `3011` — IP fija desde 2026-11-26 (antes `192.168.10.20`) |
| MAC | `68:1d:ef:4f:ea:cc` |
| Firmware | **`Rel-5.21.1`** · build `2026-01-28 16:51:51.94` · commit `148dd0b63ab9a8f8d493200c9500b51ae9616e8c` |
| GUI web | `http(s)://192.168.0.20` |
| Cifrado protocolo | ninguno (`crypt = 5`) |

### Configuración general (`RES_FCRT_GET_GRAL_CONFIG`)

| Campo | Valor | Nota |
|---|---|---|
| `SPN` | *(vacío)* | nombre de sitio sin configurar |
| `SNR` / `SNA` | `1` / `NEOGUAYAS` | |
| `CNY` / `MUD` / `MUA` | `EC` / `DOLLARS` / `$` | |
| `DF` | `dd/mm/yyyy` | |
| `EBA` / `CES` | `1-SSF_TRANS_ENABLED` | autorización externa **habilitada** ✅ |
| `CID` | `12` | |
| `PUD` / `PCD` | `4` / `1.00000` | |
| **`ATO`** | **`300` s** | venía en **0** (sin timeout); ajustado 2026-11-25 |
| `Retries` / `ZeroSale` | **por verificar en GUI** | van en `Forecourt Manager → Pumps → Pump N → Transaction Engine` |

### Parámetros por bomba (`RES_FCRT_PUMPS_CONFIG`)

Todas iguales: `SM = Self Service`, `PAY = SSF_TRANS_PAY_TYPE_AUTOMATIC`,
`PRCLV = 1`, `LVL = 1`, `MXVO = 40.000 gal`, **`MXAM = 0` (sin tope por monto)**.

**Decisión (2026-11-25): sin límites de venta**, igual que PAUTE. `MXVO`/`MXAM` no se modifican.
Interpretación confirmada: `MXAM = 0` = *sin límite*, **no** *venta inválida* (PAUTE vende con el mismo
valor). Consecuencia asumida: no hay tope por monto ni por volumen operativo, y nuestro POS/backend
tampoco lo aplica (no existe `max_preset`/`max_amount` en el código).

| Pump | Loop serial | Pistolas | Grados |
|:--:|:--|:--:|:--|
| 1 | `Serial_COM40_loop` | 1 | DIESEL (G3) |
| 2 | `Serial_COM40_loop` | 1 | DIESEL (G3) |
| 3 | `Serial_COM41_loop` | 2 | H1 SUPER (G1) · H2 EXTRA-ECO (G2) |
| 4 | `Serial_COM41_loop` | 2 | H1 SUPER (G1) · H2 EXTRA-ECO (G2) |
| 5 | `Serial_COM42_loop` | 2 | H1 EXTRA-ECO (G2) · H2 DIESEL (G3) |
| 6 | `Serial_COM42_loop` | 2 | H1 EXTRA-ECO (G2) · H2 DIESEL (G3) |

**3 loops seriales** (COM40/41/42) → probablemente 3 tarjetas / 3 ramales físicos.

### Estado de las bombas

**2026-11-26 — tercer armario probado: DIÉSEL (pumps 1-2, ramal `COM40`).** Los tres ramales ya
fueron validados con su armario conectado:

| Pump | Estado | `AM` | `HN` | Ramal | Armario |
|:--:|:--|--:|:--:|:--|:--|
| 1, 2 | `CLOSED` | 0.00 | 1 | `COM40` | **diésel** (1 pistola por lado) |
| **3** | **`IDLE`** ✅ | 0.00 | 2 | `COM41` | **gasolina** (conectado ahora) |
| **4** | **`IDLE`** ✅ | 0.00 | 2 | `COM41` | gasolina |
| 5 | `CLOSED` | 5.00 | 2 | `COM42` | #3 |
| 6 | `CLOSED` | 10.02 | 2 | `COM42` | #3 |

Solo se sondea el ramal que tiene armario conectado; los demás pumps quedan en `CLOSED` y
**conservan el último `AM`**. `HN` coincide con la configuración en los tres casos (1 / 2 / 2).

### Estructura: 3 armarios · 6 pumps · 10 pistolas

**Numeración confirmada por el usuario (2026-11-26)**: `COM40` → armario **1**, `COM41` → armario
**2**, `COM42` → armario **3**. Cada armario = **2 pumps (un lado cada uno)**.

| Armario | Ramal | Pumps | Contenido | Pistolas/lado | Total |
|:--:|:--|:--:|:--|:--:|:--:|
| **1** | `COM40` | 1, 2 | diésel | 1 | **2** |
| **2** | `COM41` | 3, 4 | SUPER + EXTRA-ECO | 2 | **4** |
| **3** | `COM42` | 5, 6 | EXTRA-ECO + DIESEL | 2 | **4** |
| | | | | | **10** ✅ |

→ En la BD serán **3 filas en `dispensers`** y **10 en `hoses`**. Ver el mapeo listo en
[TOPOLOGIA_DISPENSADORES.md](TOPOLOGIA_DISPENSADORES.md).

---

### `AM` — montos que pertenecen a ventas del sistema anterior

⚠️ **Los `AM` que aparecen en los pumps NO son nuestros**: el usuario confirmó (2026-11-26) que
son **despachos reales hechos en el sistema anterior**. El Fusion **relee y presenta los montos
acumulados en la placa del surtidor cada vez que el equipo se conecta**, con `PR=0`, `RT=0` y `SU`
vacío.

Conclusión: el Fusion **relee y presenta los montos almacenados en la placa del surtidor cada vez
que el equipo se conecta**. Los valores cambian entre conexiones (1.00/25.00 → 10.02/27.52 →
10.00/3.00/5.00/10.02) porque son **acumulados de ventas reales del sistema anterior**, no un valor
fijo de fábrica.

**Decisión**: no se limpian ni se marcan ahora. **Cuando empiecen las ventas de prueba u oficiales**
se empiezan a marcar esas ventas. `REQ_PUMP_CLEAR_PRESET` los deja en `0.00` si en algún momento se
quiere partir de cero (probado el 2026-11-25 y otra vez el 26: los `AM` de pumps 3 y 4 —3.00 y
15.00— quedaron en `0.00` tras las pruebas de preset).

> Nota técnica: `REQ_GET_PUMP_SALES` (para leer el histórico y el `SA`) responde
> `RC=ERROR MSG=SSF_TRANS_ERR_SALE_PARAMETERS` con `PM=n|QT=5`, tanto con destino `Forecourt` como
> sin él → la sintaxis documentada en `docs/FUSION_PROTOCOL.md` **no basta en `Rel-5.21.1`**.

### `AM` — qué significa (para no confundirlo con un parámetro)

`AM` = **Amount**, el **monto en $** de la transacción. Es un dato de lectura, **no se parametriza**.

| Dónde | Significado |
|---|---|
| `EVT_PUMP_NEW_TRANSACTION` | monto cobrado de la venta |
| `EVT_PUMP_DELIVERY_PROGRESS` | monto acumulado durante el despacho |
| `EVT_PUMP_STATUS_CHANGE` | monto de la transacción presentada |

Los parámetros de configuración son los otros: `MXVO` (**Maximum sale volume**) y `MXAM`
(**Maximum sale amount**). `PR` en el evento de estado = monto del preset (0 = sin preset).

## 2. Grados y precios (`RES_FCRT_GRADES_CONFIG`)

Unidad: **galones** (`SSF_TRANS_GRADE_UNIT_GALLONS_ABBR`), un solo nivel de precio.
`PR00 = 0.000` (nivel 0 sin usar).

| Grade | `GID` | Nombre | Precio L01 | Antes |
|:--:|:--:|:--|--:|--:|
| G001 | `P1` | **SUPER** | **$5.489** | 9.999 → 5.517 → **5.489** |
| G002 | `P2` | **EXTRA-ECO** | **$3.124** | 9.999 |
| G003 | `P3` | **DIESEL** | **$3.063** | 9.999 |

Las 10 pistolas reportan exactamente el precio de su grado.

> ⚠️ **Los precios no son comparables entre empresas ni entre sucursales, y cambian mes a mes.**
> Los de arriba son los **vigentes al 2026-11-26** y se capturaron **del equipo de Naranjal**, no de
> otra estación. Nunca cargar `products.base_price` ni `price_lists` copiando otra sucursal: se toma el
> valor de **esta** consola en la fecha de la carga.
>
> Referencia de que cambian: el 2026-11-24 el equipo traía el placeholder `9.999`; el 25 se cargó
> `SUPER 5.517` y el **26 el usuario lo cambió a `5.489`**. Tres valores distintos en tres días.
>
> → Al cargar la BD de Naranjal: `SUPER 5.489` · `EXTRA-ECO 3.124` · `DIESEL 3.063` **(al 2026-11-26)**.
> → Y hay que prever **actualización mensual** de precios (ver pendiente "Precios programados").

## 3. Tanques (`RES_FCRT_TANK_CONFIG`)

| Tanque | Producto | Capacidad | Niveles (HIGH / LOW / OVERFILL / HIGH W) |
|:--:|:--|--:|:--|
| T1 | SUPER | 20.000 gal | 18.000 / 6.000 / 19.000 / 400 |
| T2 | EXTRA-ECO | 20.000 gal | ídem |
| T3 | DIESEL | 20.000 gal | ídem |

Niveles **de fábrica** — falta ajustarlos a la operación real (y decidir telemedición).

## 4. Impresoras de isla

❌ **Ninguna detectada** (escaneo `9100`/`515`/`631` en la red Cudy `192.168.10.0/24` el 2026-11-25 → 0 resultados;
la red actual `192.168.0.0/24` no se escaneó para impresoras de isla).
Cuando se instalen, sus IPs van en `dispensers.printer_ip` / `printer_port`.

## 5. Servidor

❌ **No existe todavía.** Pendiente: Debian 12 (instalación directa, **sin Docker**), con
POS Backend + FusionBridge + PostgreSQL + POS + Admin, igual que PAUTE.

## 6. Base de datos

❌ **No existe todavía.** El backend es **single-station** (no hay tabla ni columna `station`), así
que Naranjal necesita su **propia** base PostgreSQL e instancia — no se comparte la de PAUTE.
