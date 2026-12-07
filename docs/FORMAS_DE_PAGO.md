# Formas de pago — modelo y reglas

> **Desde v0.46.0.** Antes de esta versión, `payment_methods.is_active` respondía a dos
> preguntas distintas al mismo tiempo, y eso produjo dos incidentes reales en producción
> (ver §4). Este documento explica el modelo vigente y qué hacer en cada estación.

---

## 1. Las tres preguntas (tres campos)

| Campo | Tipo | Pregunta que responde | Quién lo usa |
|---|---|---|---|
| `is_active` | `bool` | ¿Está **vigente** en el negocio? | `GET /api/pos/config` (solo manda los activos) |
| `is_counter_payment` | `bool` (default `true`) | ¿Se puede **elegir a mano** en la pantalla de cobro? | POS: filtra los botones del cobro |
| `credit_contract_type` | `text` nullable | ¿A qué **tipo de contrato** pertenece? | POS (resolver el método de crédito) + backend (validar) |

`credit_contract_type` solo admite `NULL`, `'INDEFINIDO'` o `'NO_INDEFINIDO'`
(`ck_payment_methods_credit_contract_type`), los mismos valores de
`credit_contracts.contract_type`.

### Invariante

> Un método con `credit_contract_type` **nunca** es `is_counter_payment = true`.

Lo valida el admin (422 al crear/actualizar) y, en la UI del admin, elegir un tipo de
contrato desmarca automáticamente "Se puede elegir en caja".

---

## 2. Configuración esperada por estación

| id | code | name | `is_active` | `is_counter_payment` | `credit_contract_type` |
|---:|---|---|---|---|---|
| 1 | `CAJ000001` | EFECTIVO | ✅ | **true** | — |
| 2 | `CREDITPR` | CRÉDITO DIRECTO | ✅ | **false** | **`INDEFINIDO`** |
| 3 | `CREDITPU` | CRÉDITO SERCOP | ✅ | **false** | **`NO_INDEFINIDO`** |
| 4 | `CAJ000003` | TARJETA CRÉDITO/DÉBITO | ✅ | true | — |
| 9 | `CHECK` | CHEQUE | según la estación | true | — |
| 5-8 | DE UNA / JEP / JARDÍN / YALOBOX | | según la estación | true | — |

> **Los dos métodos de crédito deben estar ACTIVE** aunque no se muestren: el POS los
> resuelve por `credit_contract_type` y **no** tiene un fallback. Si falta el que
> corresponde, la venta a crédito se bloquea con un mensaje visible (no se cobra mal).

La migración `c9d0e1f2a3b4` hace el `UPDATE` de `CREDITPU` (por `code` o por nombre que
contenga `SERCOP`) y de `CREDITPR`.

```sql
SELECT payment_method_id, code, name, is_active, is_counter_payment, credit_contract_type
FROM payment_methods ORDER BY payment_method_id;
```

---

## 3. Cómo se comporta el POS

1. **Pantalla de cobro normal** (`SaleWizard`, paso `payment`): solo los métodos con
   `is_counter_payment != false`. CRÉDITO SERCOP y CRÉDITO DIRECTO **no aparecen**.
2. **Vehículo con contrato**: al buscar la placa se consultan los contratos activos. Si el
   vehículo está en uno, el POS pide aceptar y cambia la pantalla por completo:
   - `NO_INDEFINIDO` → "🏛️ Despacho Sector Público"
   - `INDEFINIDO` → "🤝 Despacho a Crédito Directo"
   - No hay botones de forma de pago. El método se resuelve con
     `pickCreditMethod(methods, contract_type)` y **sin fallback**: si no existe, se
     muestra "No hay forma de pago configurada para contratos …" y el botón queda
     deshabilitado.
3. **Multi-dispositivo**: `GET /api/pos/dispatches/active` devuelve `contract_type`, así que
   otro terminal restaura el panel de crédito correcto.

Utilidad compartida: `pos/src/lib/utils/credit-method.ts`
(`counterMethods`, `pickCreditMethod`, `creditPanelLabel`).

---

## 4. Los dos incidentes que motivaron esto

| Incidente | Causa | Efecto |
|---|---|---|
| **Venta en efectivo marcada como "CRÉDITO SERCOP"** en Naranjal | El método se ofrecía como botón | El pago no entra a la caja (`payment_method_id == 1` define el efectivo) → **cierre con sobrante**, y no descuenta cupo de ningún contrato |
| **PAUTE: 35 facturas de sector público grabadas como TARJETA** ($1.144,88) y **1 como EFECTIVO** ($24,50) | El POS resolvía el método de crédito **por nombre** (`includes('CREDITO')`), que hacía match con *"TARJETA CREDITO/DEBITO"*, porque `CREDITPU` estaba inactivo | Reportes y SRI con forma de pago equivocada; una venta a crédito infló la caja |

Ambos se cerraron en dos capas:

- **POS**: no se ofrecen como botón + se resuelven por tipo de contrato (sin fallback).
- **Backend** (`_assert_payment_matches_contract`, en `collect_dispatch`):
  - método de crédito **sin** contrato → **422**
  - método de crédito de **otro** tipo de contrato → **422**
  - despacho **con** contrato cobrado con método de mostrador → **422**
  - método inexistente → **404**

Los despachos ya `COLLECTED` no se ven afectados (el cobro responde 409 primero).

---

## 5. Reglas para la venta de tienda (lubricantes)

La lista blanca es `is_counter_payment AND credit_contract_type IS NULL` → **Efectivo y
Tarjeta**. No se ofrecen crédito ni cheque salvo decisión explícita.

---

## 6. Operación

- **Agregar un método**: Admin → Formas de pago → Nuevo. Dejar "Se puede elegir en caja"
  marcado salvo que sea un método de crédito por contrato.
- **Retirar un método**: desmarcar `is_active` (deja de viajar al POS; el histórico de
  pagos no se toca).
- **Nunca** desactivar `CREDITPU`/`CREDITPR` si la estación usa contratos: rompe el cobro a
  crédito (el POS no tiene a quién resolver).
- El `code` es **inmutable** una vez creado (el admin no lo expone en el update). Los
  códigos `CAJ0000xx` vienen del ERP; `CREDITPU`, `CREDITPR`, `CHECK`, `YALOBOX` son manuales.

---

## 7. Deuda conocida

- `payment_method_id == 1` sigue siendo "efectivo" en 6 consultas
  (`cash.py:69,229,241` y `shifts.py:676,683,748`) y en el POS (`paymentMethodId === 1`
  para mostrar el vuelto). Funciona porque EFECTIVO es id 1 en las dos estaciones, pero
  debería resolverse por código (`CAJ000001`) o por un flag `is_cash`.
- El histórico de PAUTE ya tiene las formas de pago mezcladas (§4). No se corrige
  retroactivamente.
