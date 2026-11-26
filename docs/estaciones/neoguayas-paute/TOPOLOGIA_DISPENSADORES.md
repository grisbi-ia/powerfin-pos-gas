# NEOGUAYAS PAUTE — topología de dispensadores

> **Fuente: la BD de producción** (tablas `dispensers` y `hoses`), consultada el **2026-11-25**.
> No es una interpretación del manual.

## Resumen

| | |
|---|---|
| Armarios (`dispensers`) | **4** |
| Lados / pumps (`fusion_pump_id`) | **8** (1-8) |
| Pistolas (`hoses`) | **10** |
| Grados | 3 → `DIESEL`, `SUPER`, `ECO_PAIS` |

## Mapeo real

| dispenser | code | nombre | lado | `fusion_pump_id` | `fusion_hose_id` | grado | `hose_id` | impresora |
|:--:|:--|:--|:--:|:--:|:--:|:--|:--:|:--|
| 1 | SURT-01 | 1 SUPER - ECO | A | 1 | 1 | `SUPER` | 1 | 192.168.1.22 |
| 1 | SURT-01 | 1 SUPER - ECO | A | 1 | 2 | `ECO_PAIS` | 2 | 192.168.1.22 |
| 1 | SURT-01 | 1 SUPER - ECO | B | 2 | 1 | `SUPER` | 3 | 192.168.1.22 |
| 1 | SURT-01 | 1 SUPER - ECO | B | 2 | 2 | `ECO_PAIS` | 4 | 192.168.1.22 |
| 2 | SURT-02 | 2 ECO | A | 3 | 1 | `ECO_PAIS` | 5 | 192.168.1.21 |
| 2 | SURT-02 | 2 ECO | B | 4 | 1 | `ECO_PAIS` | 6 | 192.168.1.21 |
| 3 | SURT-03 | 3 DIESEL | A | 5 | 1 | `DIESEL` | 7 | 192.168.1.22 |
| 3 | SURT-03 | 3 DIESEL | B | 6 | 1 | `DIESEL` | 8 | 192.168.1.22 |
| 4 | SURT-04 | 4 DIESEL | A | 7 | 1 | `DIESEL` | 9 | 192.168.1.21 |
| 4 | SURT-04 | 4 DIESEL | B | 8 | 1 | `DIESEL` | 10 | 192.168.1.21 |

Puntos de emisión: `dispenser 1 → ep 1`, `2 → 2`, `3 → 3`, `4 → 4`.

## Catálogo de grados y productos

| `grades.grade_id` | `code` | `name` | producto | código ERP | `base_price` |
|:--:|:--|:--|:--:|:--|--:|
| 1 | `DIESEL` | Diesel | 1 | `INV000007` | **$3.0630** |
| 2 | `SUPER` | Gasolina Super | 2 | `INV000002` | **$5.5170** |
| 3 | `ECO_PAIS` | Eco País | 3 | `INV000026` | **$3.1240** |

> ⚠️ **Precios vigentes al 2026-11-25, capturados de la BD de PAUTE.** No son comparables con otra
> sucursal (Naranjal ya tiene `SUPER 5.489`) ni sirven para cargar otra estación, y **cambian mes a
> mes** → antes de usar este dato, confirmar el valor vigente en la consola de PAUTE.

⚠️ **`hoses.grade_id` es `VARCHAR(20)` con el `code` del grado, no una FK.** No hay integridad
referencial: un typo (`ECOPAIS` vs `ECO_PAIS`) no lo detecta la BD, revienta en el despacho.

## ⚠️ Este mapeo NO coincide con `docs/TOPOLOGIA_DISPENSADORES.md`

El doc del producto describe otra distribución (diésel en los armarios 1 y 3, gasolina en 2 y 4,
islas 1 y 2 con 2 pistolas de gasolina). **La realidad de la BD es otra**: el armario 1 tiene
SUPER+ECO (4 pistolas), el 2 solo ECO (2 pistolas), y los armarios 3 y 4 son diésel.

Como `hoses` y `dispensers` se editaron desde el Admin después de escribir ese doc, la ficha de
acá es la que vale. **No reconcilié el doc del producto** (ver `AGENTS.md`: la ficha de la
estación manda para datos de la estación).

## Cómo se verifica en 30 segundos

```bash
PGPASSWORD=<ver CREDENCIALES.md> psql -h 100.97.47.123 -U agent_llm -d powerfin_gas -c "
SELECT d.dispenser_id, d.code, h.side, h.fusion_pump_id, h.fusion_hose_id, h.grade_id
FROM dispensers d JOIN hoses h USING (dispenser_id)
ORDER BY d.dispenser_id, h.side, h.fusion_hose_id;"
```

Y contra el equipo real (solo lectura, con el bridge detenido):

```bash
python3 docs/scripts_fusion_bridge/info_fusion.py   # ojo: FUSION_IP hardcodeado
```
