# NEOGUAYAS NARANJAL — topología de dispensadores

> **Estado: borrador.** La parte de configuración está **leída del equipo** (protocolo, 2026-11-25).
> La parte física (qué armario es qué pump, y qué lado es A/B) requiere **levantamiento en isla** —
> la consola no la entrega.

## Lo que sí sabemos (medido)

| | |
|---|---|
| Pumps (`fusion_pump_id`) | **6** (1-6) |
| Pistolas | **10** |
| Grados | 3 → `G1 SUPER` · `G2 EXTRA-ECO` · `G3 DIESEL` |
| Loops seriales | COM40 (pumps 1-2) · COM41 (pumps 3-4) · COM42 (pumps 5-6) |

### Mapeo de pistolas (exacto, del `RES_FCRT_PUMPS_CONFIG`)

| `fusion_pump_id` | `fusion_hose_id` | Grado de la consola | Precio |
|:--:|:--:|:--|--:|
| 1 | 1 | G3 `DIESEL` | $3.063 |
| 2 | 1 | G3 `DIESEL` | $3.063 |
| 3 | 1 | G1 `SUPER` | $5.489 |
| 3 | 2 | G2 `EXTRA-ECO` | $3.124 |
| 4 | 1 | G1 `SUPER` | $5.489 |
| 4 | 2 | G2 `EXTRA-ECO` | $3.124 |
| 5 | 1 | G2 `EXTRA-ECO` | $3.124 |
| 5 | 2 | G3 `DIESEL` | $3.063 |
| 6 | 1 | G2 `EXTRA-ECO` | $3.124 |
| 6 | 2 | G3 `DIESEL` | $3.063 |

## Levantamiento físico — estado

Armarios, pumps, ramales, lados y grados **completamente confirmados**. Lo único que resta marcar
en isla es la **isla** y la **impresora** de cada armario:

| `fusion_pump_id` | Armario físico | Ramal | ¿Lado A o B? | ¿Isla? | Impresora | Pistolas visibles |
|:--:|:--:|:--|:--:|:--:|:--|:--|
| 1 | **#1** ✅ | `COM40` | **A** (izquierda) ✅ | `TODO` | `TODO` | 1 → DIESEL (verificado) |
| 2 | **#1** ✅ | `COM40` | **B** (derecha) ✅ | `TODO` | `TODO` | 1 → DIESEL (verificado) |
| 3 | **#2** ✅ | `COM41` | **A** (izquierda) ✅ | `TODO` | `TODO` | arriba SUPER · abajo EXTRA-ECO (verificado) |
| 4 | **#2** ✅ | `COM41` | **B** (derecha) ✅ | `TODO` | `TODO` | arriba SUPER · abajo EXTRA-ECO (verificado) |
| 5 | **#3** ✅ | `COM42` | **A** (izquierda) ✅ | `TODO` | `TODO` | arriba EXTRA-ECO · abajo DIESEL (verificado) |
| 6 | **#3** ✅ | `COM42` | **B** (derecha) ✅ | `TODO` | `TODO` | arriba EXTRA-ECO · abajo DIESEL (verificado) |

### Numeración de armarios (confirmada por el usuario, 2026-11-26)

Numeración **secuencial por ramal serial**:

| Ramal | Armario físico | Pumps lógicos | Contenido | Pistolas |
|:--|:--:|:--:|:--|:--:|
| `COM40` | **1** | 1 y 2 | diésel (1 pistola por lado) | 2 |
| `COM41` | **2** | 3 y 4 | gasolina: SUPER + EXTRA-ECO | 4 |
| `COM42` | **3** | 5 y 6 | EXTRA-ECO + DIESEL | 4 |
| | | | | **10** |

### Confirmado en campo (2026-11-25 / 2026-11-26)

- **Armario físico #3 = pumps 5 y 6**, cada uno con **2 pistolas**. Cableado en el ramal
  `Serial_COM42_loop`. Pasó de `ERROR` (`CommError[1]-Timeout[1000]`) a **`ST=IDLE`**.
- **Armario de GASOLINA = pumps 3 y 4** (ramal `Serial_COM41_loop`), con **2 pistolas por lado**.
  Conectado el **2026-11-26** → ambos en **`ST=IDLE`** sin intervención. Número físico del armario
  **pendiente de confirmar** (la consola no lo informa).
- **Armario de DIÉSEL = pumps 1 y 2** (ramal `Serial_COM40_loop`), con **1 pistola por lado**
  (`HN=1`). Conectado el **2026-11-26** → ambos en **`ST=IDLE`**, `AM=0.00`. Con esto quedan los
  **tres ramales validados** (COM40, COM41, COM42) y la estructura cierra: **3 armarios · 6 pumps ·
  10 pistolas**.
- Los errores previos en `COM42` eran de comunicación: el puerto abría y escribía, pero el surtidor
  no respondía. Se resolvió cableando/direccionando el armario en ese ramal.
- Al **desconectar** un armario sus pumps pasan a `CLOSED` y **conservan el último `AM`**.
- **Pendiente**: qué lado (A/B) es cada pump — se confirma levantando la pistola y leyendo
  `ST=CALLING` con `HO` y `GR`.

### Convención de lados y método de verificación

**Convención adoptada**: mirando el armario **desde la isla** (donde está el despachador),
**A = lado izquierdo**, **B = lado derecho** — el mismo criterio que usa el operador en el POS.

**Método para identificar un lado y su grado, sin despachar combustible:**

1. Levantar la pistola y **dejarla fuera del colgadero** (sin apretar el gatillo).
2. El Fusion emite `EVT_PUMP_STATUS_CHANGE_ID_00N` con **`ST=CALLING`**, `HO` (pistola) y
   **`GR` (grado)** → dice qué pump y qué grado se levantó.
3. Comparar con lo que muestra la pantalla del surtidor (producto + precio/galón).
4. Colgar la pistola → vuelve a `IDLE`.

```bash
python3 docs/estaciones/neoguayas-naranjal/preset_test.py --status   # pistola levantada
python3 docs/estaciones/neoguayas-naranjal/preset_test.py --watch 90 # varios levantamientos
```

### Resultado — armario #3 (pumps 5-6), verificado 2026-11-26

| Lado físico | Posición | Pump | Pistola | `GR` | Grado | Precio | `side` en BD |
|:--|:--|:--:|:--:|:--:|:--|--:|:--:|
| izquierda | arriba | **5** | `HO=1` | 2 | EXTRA-ECO | $3.124 | `A` |
| izquierda | abajo | **5** | `HO=2` | 3 | DIESEL | $3.063 | `A` |
| derecha | arriba | **6** | `HO=1` | 2 | EXTRA-ECO | $3.124 | `B` |
| derecha | abajo | **6** | `HO=2` | 3 | DIESEL | $3.063 | `B` |

**4 de 4 coinciden con la config del Fusion → sin cruce.** Orden físico: **arriba = EXTRA-ECO
($3.124)**, **abajo = DIESEL ($3.063)** en ambos lados.

> Era el caso más fácil de pasar por alto: los dos precios están a **6 centavos**, así que un cruce
> no se nota a simple vista. Se verificó con el evento (`GR=2` vs `GR=3`) **y** con el display del
> surtidor en cada levantamiento.

### Resultado — armario de gasolina (pumps 3-4), verificado 2026-11-26

| Lado físico | Posición | Pump | Pistola | `GR` | Grado | Precio | `side` en BD |
|:--|:--|:--:|:--:|:--:|:--|--:|:--:|
| izquierda | arriba | **3** | `HO=1` | 1 | SUPER | $5.489 | `A` |
| izquierda | abajo | **3** | `HO=2` | 2 | EXTRA-ECO | $3.124 | `A` |
| derecha | arriba | **4** | `HO=1` | 1 | SUPER | $5.489 | `B` |
| derecha | abajo | **4** | `HO=2` | 2 | EXTRA-ECO | $3.124 | `B` |

**Todos coinciden con la configuración del Fusion** → sin cruce de productos. El orden físico es
arriba = SUPER, abajo = EXTRA-ECO en ambos lados, y las 4 pistolas reportaron el `GR` esperado.

### Resultado — armario de diésel (pumps 1-2), verificado 2026-11-26

| Lado físico | Pump | Pistola | `GR` | Grado | Precio | `side` en BD |
|:--|:--:|:--:|:--:|:--|--:|:--:|
| izquierda | **1** | `HO=1` | 3 | DIESEL | $3.063 | `A` |
| derecha | **2** | `HO=1` | 3 | DIESEL | $3.063 | `B` |

→ El número de lado coincide con el número de pump en este armario. Al colgar, cada pump volvió a
`IDLE` limpio (sin preset ni estado residual).

### Pruebas de preset ejecutadas (2026-11-25 / 26)

Preset de **1 galón** (`TY=VOLUME|VA=1.00`), cancelado al terminar con `REQ_PUMP_CLEAR_PRESET`.
**El preset no despacha combustible**: solo habilita el surtidor.

| Pump | Pistola | Resultado | `PR` | `PR_HO` | Vuelta a `IDLE` |
|:--:|:--:|:--|--:|:--:|:--:|
| 5 | `HO=1` | `ST=AUTHORIZED` ✅ | 1.000 | 1 | ✅ |
| 5 | `HO=2` | `ST=AUTHORIZED` ✅ | 1.000 | 2 | ✅ |
| 6 | `HO=1` | `ST=AUTHORIZED` ✅ | 1.000 | 1 | ✅ |
| 6 | `HO=2` | `ST=AUTHORIZED` ✅ | 1.000 | 2 | ✅ |

**2026-11-26 — armario de diésel (pumps 1-2):**

| Pump | Pistola | Resultado | `PR` | `PR_HO` | Vuelta a `IDLE` |
|:--:|:--:|:--|--:|:--:|:--:|
| 1 | `HO=1` | `ST=AUTHORIZED` ✅ | 1.000 | 1 | ✅ |
| 2 | `HO=1` | `ST=AUTHORIZED` ✅ | 1.000 | 1 | ✅ |

**2026-11-26 — armario de gasolina (pumps 3-4):**

| Pump | Pistola | Resultado | `PR` | `PR_HO` | Vuelta a `IDLE` |
|:--:|:--:|:--|--:|:--:|:--:|
| 3 | `HO=1` | `ST=AUTHORIZED` ✅ | 1.000 | 1 | ✅ |
| 3 | `HO=2` | `ST=AUTHORIZED` ✅ | 1.000 | 2 | ✅ |
| 4 | `HO=1` | `ST=AUTHORIZED` ✅ | 1.000 | 1 | ✅ |
| 4 | `HO=2` | `ST=AUTHORIZED` ✅ | 1.000 | 2 | ✅ |

➡ **10 de 10 pistolas probadas aceptan preset** (pumps 5-6: 4 · 1-2: 2 · 3-4: 4).
Ninguna respondió `SSF_TRANS_ERR_PRESET_EMPTY` → **los tres Transaction Engine están
inicializados** con `ATO=300` / `Retries=4` / `ZeroSale=NO`. Falta solo el mapeo de grados del
armario 5-6.

Conclusiones:

1. **Transaction Engine inicializado** con `ATO=300`, `Retries=4`, `ZeroSale=NO` → **no hizo falta
   Método B** (el armario se energizó después del cambio de parámetros).
2. Las **4 pistolas existen y aceptan preset**; ninguna dio `SSF_TRANS_ERR_PRESET_EMPTY`.
3. Efecto colateral útil: `REQ_PUMP_CLEAR_PRESET` **limpió los `AM` heredados** (1.00 → 0.00 y
   25.00 → 0.00).
4. **Lo que estas pruebas NO prueban**: el `PR_HO` del evento es el eco de lo que pedimos, no la
   confirmación de qué producto físico es. El mapeo `HO → grado` se confirma levantando cada
   pistola y leyendo `ST=CALLING` con `HO` y `GR` (no despacha combustible).

> Nota de operación: el Fusion emite eventos **solo a clientes suscritos** (`SUBSCRIBE|ALL`; las
> suscripciones individuales no emiten bien en este firmware). Con `ALL` también se ve el tráfico de
> otros módulos del propio Fusion (`REQ_FCRT_DEVICES_STATUS`, `REQ_GET_POS_CONNECTIONS`).

**Cómo confirmarlo sin adivinar**: autorizar una pistola con preset de prueba y ver el evento
`EVT_PUMP_NEW_TRANSACTION` con su `PM` (pump) y `HO` (hose). Si en la isla suena/late la pistola
equivocada, el mapeo está cruzado. Ver `docs/FUSION_PROTOCOL.md`.

## Mapeo para la BD (borrador listo, **no ejecutar**)

Los `hose_id` los asigna la BD al insertar. `dispensers` = **3 filas**. Ramal → armario físico →
pumps lógicos está confirmado.

### `dispensers`

| `dispenser_id` | `code` (sugerido) | `name` (sugerido) | Armario físico | Pumps | Ramal | `printer_ip` |
|:--:|:--|:--|:--:|:--:|:--|:--|
| 1 | `SURT-01` | 1 Diésel | **1** | 1-2 | `COM40` | `TODO` |
| 2 | `SURT-02` | 2 Súper / Eco | **2** | 3-4 | `COM41` | `TODO` |
| 3 | `SURT-03` | 3 Eco / Diésel | **3** | 5-6 | `COM42` | `TODO` |

### `hoses` (10 filas)

| `hoses.hose_id` | `dispenser_id` | `side` | `fusion_pump_id` | `fusion_hose_id` | `grade_id` |
|:--:|:--:|:--:|:--:|:--:|:--|
| 1 | 1 | **`A`** ✅ | 1 | 1 | `DIESEL` |
| 2 | 1 | **`B`** ✅ | 2 | 1 | `DIESEL` |
| 3 | 2 | **`A`** ✅ | 3 | 1 | `SUPER` |
| 4 | 2 | **`A`** ✅ | 3 | 2 | `ECO_PAIS` * |
| 5 | 2 | **`B`** ✅ | 4 | 1 | `SUPER` |
| 6 | 2 | **`B`** ✅ | 4 | 2 | `ECO_PAIS` * |
| 7 | 3 | **`A`** ✅ | 5 | 1 | `ECO_PAIS` * |
| 8 | 3 | **`A`** ✅ | 5 | 2 | `DIESEL` |
| 9 | 3 | **`B`** ✅ | 6 | 1 | `ECO_PAIS` * |
| 10 | 3 | **`B`** ✅ | 6 | 2 | `DIESEL` |

✅ **las 10 filas verificadas en campo** (armario, lado, pump, pistola y grado).

\* El código `ECO_PAIS` es el que usa PAUTE. La consola de Naranjal llama al grado **`EXTRA-ECO`** →
**decidir el código definitivo antes de cargar**: ese código viaja a la factura electrónica (SRI), no
solo a la pantalla. Ver [FICHA.md](FICHA.md).

**Falta para ejecutar**: `printer_ip` de cada isla, `emission_point_id`, `sort_order` (el orden que
quiera el despachador en pantalla) y el código definitivo del grado 2.

## ⚠️ Por qué no se puede clonar el mapeo de PAUTE

| | PAUTE | NARANJAL |
|---|---|---|
| Pumps | 8 | **6** |
| Gasolineras: pistola 1 / 2 | EXTRA / SUPER | **SUPER / EXTRA-ECO** (invertido) |
| Pumps 5-6 | gasolina | **EXTRA-ECO + DIESEL** |

Copiar las filas de PAUTE haría que el POS cobre **EXTRA al precio de SUPER** y **DIESEL en una
pistola que es EXTRA-ECO**.
