# <EMPRESA> <SUCURSAL> — topología de dispensadores

> La parte de **configuración** sale del `RES_FCRT_PUMPS_CONFIG` del equipo.
> La parte **física** (armario / lado / isla) sale del levantamiento en isla.
> **Nunca copiar de otra sucursal.**

## Resumen

| | |
|---|---|
| Armarios (`dispensers`) | `TODO` |
| Pumps (`fusion_pump_id`) | `TODO` |
| Pistolas (`hoses`) | `TODO` |
| Grados | `TODO` |

## Mapeo (configuración, medido)

| `fusion_pump_id` | `fusion_hose_id` | Grado | Precio |
|:--:|:--:|:--|--:|
| | | | |

## Levantamiento físico (pendiente)

| `fusion_pump_id` | Armario | Lado A/B | Isla | Impresora |
|:--:|:--|:--:|:--:|:--|
| | | | | |

**Cómo confirmarlo**: autorizar un preset de prueba por pistola y leer `PM`/`HO` del evento
`EVT_PUMP_NEW_TRANSACTION`.

## Catálogo de grados

| `grades.code` | `name` | producto | `base_price` |
|---|---|---|---|
| | | | |

⚠️ `hoses.grade_id` es `VARCHAR` con el **código** del grado, **no** una FK: no hay integridad
referencial.

## Verificación

```sql
SELECT d.dispenser_id, d.code, h.side, h.fusion_pump_id, h.fusion_hose_id, h.grade_id
FROM dispensers d JOIN hoses h USING (dispenser_id)
ORDER BY d.dispenser_id, h.side, h.fusion_hose_id;
```
