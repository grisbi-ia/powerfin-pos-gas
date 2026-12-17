# Venta de lubricantes y aditivos (Tienda) — análisis y plan de implementación

> **Estado:** análisis cerrado, **sin implementar**. Documento de trabajo para la fase que arranca
> en la noche. Fuente de verdad del requerimiento y de las decisiones tomadas.
>
> **Regla número uno de esta fase:** la venta de combustible **no se rompe**. Nada de lo que
> haremos toca `SaleWizard.svelte`, ni el protocolo Fusion, ni el flujo de autorización / preset /
> cobro de surtidor. Ver §12 (invariantes) antes de escribir una sola línea.

---

## 0. Cómo arrancar (orden de trabajo)

1. Leer §2 (decisión), §6 (dinero) y §12 (invariantes). Son las tres que evitan retrabajo.
2. Confirmar con el usuario/gerencia los 8 puntos de §18 **antes** de tocar el punto de emisión.
3. Backend primero y con tests: A1 → A2 → A3/A4 → A5. Sin frontend hasta que `pytest` pase.
4. Luego bridge (A7) y recién después POS (A8/A9), porque el POS consume el `receipt_data`.
5. Al final los filtros de galones (A10): son independientes y con test propio.
6. Cierre: §12.3 completo + tag `v0.47.0`.

**Definición de terminado (Fase A):**

- [ ] `pytest` verde (**644+**), `./mvnw test` verde (**74+**), `npm run test` verde (**85+**),
      `svelte-check` y `admin check` sin errores.
- [ ] Una venta de tienda en efectivo con vuelto y una con tarjeta, ambos tickets impresos.
- [ ] Una venta de combustible completa, en el mismo turno, sin cambios de comportamiento.
- [ ] Cierre de turno cuadra con lo físico; la tienda aparece en caja y en el resumen.
- [ ] `docs/` actualizado, `NEXT_SESSION.md` con el estado, tag `v0.47.0` pusheado.

---

## 1. Requerimiento

NEOGUAYAS **Naranjal** tiene permiso para vender lubricantes y aditivos a sus clientes:

- Mismo **RUC** de NEOGUAYAS, pero en **factura separada** y **no mezclada con el combustible**.
- Flujo en el POS: buscar/registrar cliente → agregar ítems → forma de pago (efectivo / tarjeta)
  → registrar, imprimir y entregar.
- Gestión **básica** de productos no combustibles: `id`, `código`, `nombre`, `graba IVA`,
  `precio unitario`.
- El cobro **sí afecta la posición de caja del usuario**.

Fuera de alcance explícito (por ahora): control de stock / inventario, crédito, notas de crédito,
factura global, devoluciones.

---

## 2. Decisión de arquitectura

**Reutilizar `dispatches` como "venta" genérica.** Una venta de tienda es un `Dispatch` que nace
directamente en `status='COLLECTED'`, con N `dispatch_details` y sus `dispatch_payments`.

**No crear tablas `retail_sales` independientes.** Motivo: todo el dinero está tipado sobre
`Dispatch` y `DispatchPayment`. Con tablas propias habría que duplicar y mantener en paralelo:

| Módulo | Archivo actual | Consecuencia de duplicar |
|---|---|---|
| Caja del turno | `app/api/cash.py:60-72`, `:220-245` | dos fuentes de efectivo → descuadre |
| Resumen / cierre de turno | `app/api/shifts.py:676-692` | cierre que no suma la tienda |
| Guardia de cierre | `shifts.py` (bloquea `COMPLETED` sin cobrar) | olvido silencioso |
| Dashboard admin | `app/api/admin/dashboard.py` | KPIs incompletos |
| Reportes + export | `app/api/admin/reports.py`, `app/services/export_service.py` | reportes distintos según pantalla |
| Facturación SRI | `app/services/key49_service.py` | segundo pipeline fiscal |
| Utilidad / costos | `app/services/cost_service.py` | margen parcial |
| Monitor SRI | `app/services/sri_sync_service.py` | ventas invisibles para el reconciliador |

Con la reutilización, **la caja, el cuadre, el dashboard, los reportes, la utilidad y el pipeline
SRI funcionan sin escribir código**, porque todos consultan `dispatch_payments ⋈ dispatches` con
`status='COLLECTED'` y `shift_id`.

### 2.1 Qué se reutiliza y qué se crea

**Tablas nuevas: NINGUNA.**

| Tabla | Uso en la venta de tienda |
|---|---|
| `dispatches` | cabecera de la venta (`COLLECTED`, `dispenser_id = NULL`) |
| `dispatch_details` | N ítems (cantidad, precio, IVA, subtotal) |
| `dispatch_payments` | efectivo / tarjeta |
| `dispatch_types` | **INSERT de 1 fila**: `code='RETAIL'`, `name='Venta Tienda'`, `requires_customer=true`, `affects_cash=true` |
| `products` + `product_categories` + `tax_types` | catálogo. **Las categorías `OIL` y `ADDITIVE` ya existen** (`docs/POS_BACKEND.md:624-625`) con `is_fuel=false` |
| `emission_points` | **INSERT de 1 fila** → serie propia de factura (ej. `001-002`) |
| `persons` (`vehicles` opcional) | cliente, igual que combustible |
| `payment_methods` | `EFECTIVO` / `TARJETA` ya configurados (filtro `is_counter_payment`, v0.46.0) |
| `shifts`, `cash_movements` | **sin cambios** |
| `company_info`, `system_config` | RUC, ambiente SRI, IP de impresora, config nueva |
| `product_cost_history` | costo → margen (opcional, no bloquea) |

**Cambios de esquema (1 migración):**

1. `dispatches.dispenser_id` pasa de `NOT NULL` a **nullable** (una venta de tienda no tiene surtidor).
2. Nada más. No se agrega columna discriminadora: el discriminador es
   `dispatch_types.code = 'RETAIL'` (+ `dispenser_id IS NULL` como segunda señal).

> **`downgrade()` de esta migración:** volver a `NOT NULL` falla si ya existen ventas de tienda.
> El `downgrade()` debe **abortar con un mensaje claro** si hay filas con `dispenser_id IS NULL`
> (o borrarlas explícitamente antes). No dejar un downgrade que reviente a mitad de camino.
>
> La migración es **inofensiva para PAUTE** (columna nullable), pero **no se despliega a PAUTE**
> en esta fase: allá `retail_enabled` queda en `false`.

**INSERTs de datos (script idempotente, en la misma migración o en `scripts/`):**

```sql
-- tipo de venta
INSERT INTO dispatch_types (code, name, requires_customer, affects_cash)
VALUES ('RETAIL', 'Venta Tienda', true, true)
ON CONFLICT (code) DO NOTHING;

-- punto de emisión propio (la serie la define el contador; ejemplo 002)
-- ajustar sequential_start/end al rango autorizado
INSERT INTO emission_points (establishment, emission_point, sequential_start, sequential_end,
                             current_sequential, doc_type, is_active)
VALUES ('001', '002', 1, 999999999, 1, 'FACTURA', true);
-- ⚠️ este INSERT no es idempotente (no hay unique en establishment+emission_point):
--    verificar antes con SELECT y ejecutarlo UNA sola vez, o agregar el índice único.
```

Y en `system_config`:

| key | valor | para qué |
|---|---|---|
| `retail_emission_point_id` | id del punto de emisión de tienda | serie de factura separada |
| `retail_enabled` | `true` / `false` (**default `false`**) | feature flag por estación |

> El flag `retail_enabled` es obligatorio: PAUTE no debe ver el módulo hasta que se decida allá.
> Se expone en `GET /api/pos/config` para que el POS muestre u oculte el tile.

---

## 3. Bloqueos previos (no son de código)

Ninguno de estos se resuelve programando. **Si alguno falta, no se puede salir a producción:**

| # | Bloqueo | Quién | Verificación |
|---|---|---|---|
| B1 | **Punto de emisión `001-002` habilitado en el SRI** y rango secuencial definido | contador / Naranjal | ficha del SRI + `emission_points` |
| B2 | **Ambiente SRI = producción (`2`)** en `company_info.sri_environment` | admin | `GET /api/admin/company-info` |
| B3 | **Unidad de medida válida** del catálogo del SRI para lubricantes (hoy se manda `products.unit` crudo) | Key49 + contador | ver §8.4 |
| B4 | **`key49_enabled`**: en Naranjal hoy está **`false`** a propósito (`NEXT_SESSION.md`) | gerencia | `SELECT value FROM system_config WHERE key='key49_enabled'` |
| B5 | ¿**Control de stock**? (hoy el requerimiento dice no) | gerencia | decisión escrita |
| B6 | ¿El **ERP Powerfin** espera estos ítems en algún export contable? | gerencia | confirmación |

> B4 es importante: con `key49_enabled=false` las ventas de tienda quedan en `sri_status='PENDING'`
> sin `key49_invoice_id`, **acumulándose**. El loop de reintento también está apagado por ese flag.
> Al habilitarlo, el cutoff `sri_retry_max_age_hours` (72 h por defecto) marca como *expiradas* las
> más viejas → reemisión manual con `scripts/recover_pending_invoices.py`
> (`docs/SOP_REENVIO_SRI_KEY49.md`).

---

## 4. Backend — API nueva

Archivos nuevos:

```
pos_backend/app/api/retail.py               # endpoints
pos_backend/app/services/retail_service.py  # cálculo de importes (puro y testeable)
pos_backend/alembic/versions/<rev>_retail_sales.py
pos_backend/tests/test_api_retail_sales.py
pos_backend/tests/test_retail_amounts.py
```

Archivos existentes que se tocan (mínimo, quirúrgico):

| Archivo | Cambio |
|---|---|
| `app/api/router.py` | registrar `retail.router` |
| `app/schemas/__init__.py` | +4 modelos (`RetailProductResponse`, `RetailSaleItemRequest`, `RetailSaleRequest`, `RetailSaleResponse`) |
| `app/api/config.py` | exponer `retail_enabled` (y opcionalmente catálogo) |
| `app/api/dispatches.py` | solo `_build_dispatch_list`: agregar `dispatch_type_id` / `sale_kind` a la respuesta (historial) |
| `app/services/key49_service.py` | 3 ajustes de §8 (idempotency key, `additional_info`, mensaje de error) |

### 4.1 `GET /api/pos/retail/products`

Lista productos **no combustibles**, activos, con IVA y precio.

```json
[
  { "product_id": 12, "code": "MOB-20W50", "name": "Aceite Mobil 20W50",
    "category_id": 5, "category_name": "Aceites y Lubricantes",
    "unit": "UNI", "unit_price": 12.50, "tax_type_id": 1, "tax_rate": 0.15,
    "has_iva": true }
]
```

Reglas:

- `WHERE product_categories.is_fuel = false AND products.is_active = true`.
- `unit_price` = `products.base_price` (**precio con IVA**, ver §6.1).
- `unit` = código de unidad de venta; **debe** ser un código del catálogo del SRI (§8.4).
- No devolver `unit_cost` (dato interno, no del cajero).
- Orden: categoría, nombre.
- Filtro/búsqueda **en el cliente** para Fase A (el catálogo de lubricantes es pequeño). Si llegara a
  superar ~500 productos, agregar `?q=` y paginar en el backend.
- Valores numéricos como **`float`** (`float(product.base_price)`), nunca `Decimal`: Pydantic los
  serializa como string y el POS llama `.toFixed()` → `TypeError` (bug ya visto en el resumen de turno).

### 4.2 `POST /api/pos/retail-sales`

Crea la venta **y la cobra en la misma transacción**. Sin estado intermedio.

Request:

```json
{
  "person_id": 341,                 // o "customer_id" (identificación), igual que combustible
  "items": [
    { "product_id": 12, "quantity": 2 },
    { "product_id": 18, "quantity": 1 }
  ],
  "payments": [
    { "payment_method_id": 1, "amount": 31.80, "reference_code": null }
  ],
  "received_amount": 40.00,         // solo efectivo; el vuelto se calcula en el backend
  "plate": null                     // opcional, informativo (no obligatorio)
}
```

Response `201`:

```json
{
  "order_id": "OV-20261203214512-741",
  "status": "COLLECTED",
  "sequential_number": "001-002-000000034",
  "access_key": "0312202601...",
  "subtotal": 27.65,
  "tax_amount": 4.15,
  "total": 31.80,
  "received_amount": 40.00,
  "change_amount": 8.20,
  "items": [ { "code": "MOB-20W50", "name": "…", "quantity": 2,
               "unit_price": 12.50, "line_total": 25.00 } ],
  "receipt_data": { "...": "payload listo para FusionBridge (type=RETAIL_SALE)" }
}
```

> ⚠️ **`dispatch_payments.amount` = lo COBRADO (31.80), no lo recibido (40.00).** Si se registra
> el billete entregado en lugar del monto de la venta, la caja del turno se infla con el vuelto
> (en el ejemplo, $8.20 de más) y el cierre sale con sobrante falso. `received_amount` solo existe
> para calcular e imprimir el vuelto, y **no** se persiste como pago.

Secuencia de la transacción (un solo `commit`):

1. **Turno abierto obligatorio**: `Shift.user_id == current_user.user_id AND status='OPEN'` → si no,
   `400 "No hay turno abierto"` (mismo mensaje que combustible).
2. Resolver cliente (`person_id` gana; si no, `customer_id`) → `404` si no existe, `422` si está
   inactivo. Reusar el criterio de `create_dispatch` (`dispatches.py:286-330`).
3. Validar identificación con `_assert_identification_ready` (misma guardia que el cobro de
   combustible: si el cliente tiene la cédula limpiada por inválida, **no se factura**).
4. Validar que **todos** los productos sean `is_active`, `is_fuel = false` y tengan `tax_type_id`.
   Si llega uno combustible → `422` explícito (no permitir mezclar).
5. Recalcular precios **en el backend** desde `products.base_price`. **Nunca** confiar en el precio
   que manda el POS.
6. Congelar costo: `unit_cost = get_cost_at(db, product_id, datetime.now(ECUADOR_TZ).date())`
   (puede ser `NULL`; el dashboard marca utilidad parcial, no se asume 0).
7. Consumir secuencial del punto de emisión de tienda: `consume_sequential(db, retail_ep_id)`
   (tiene `SELECT … FOR UPDATE`, apto para concurrencia).
8. Generar `access_key` con `generate_access_key(..., emission_date=datetime.now(ECUADOR_TZ).date(), ...)`
   — mismo patrón que `dispatches.py:400-417`.
9. Generar el `order_id` con `_build_order_id()` de `dispatches.py` (YA usa `ECUADOR_TZ`; no
   reinventarlo con `utcnow`).
10. Insertar `Dispatch(status='COLLECTED', dispenser_id=NULL, hose_id=NULL, grade_id=NULL,
   dispatch_type_id=<RETAIL>, shift_id=<turno actual>,
   emission_point_id=<retail_ep_id>, authorized_by_user_id=<current_user>,
   sri_status='PENDING')`, los `DispatchDetail` y los `DispatchPayment`.
   - `shift_id` = el turno del usuario que vende. **No** existe cobro a turno ajeno
     (`collected_by_shift_id`) en Fase A: quien vende, cobra.
   - `emission_point_id` es **obligatorio**: sin él, `_build_invoice_payload` devuelve `None` y la
     factura muere como `FAILED`.
   - En los detalles: `subsidy_amount = NULL` y `price_without_subsidy = NULL` (la tienda no tiene
     subsidio). Así no contaminan las sumas de subsidio del reporte.
   - El secuencial se consume **aunque la factura falle**. Es el mismo comportamiento que
     combustible: el número no se recicla, y el reenvío conserva el mismo secuencial
     (`_refresh_access_key_for_today` no toca el número).
11. `commit`.
12. **Después del commit** (nunca antes): `asyncio.create_task(_key49_background(dispatch_id))`,
    igual que `collect_dispatch`.

Validaciones y errores (sin fallbacks silenciosos):

| Caso | HTTP | Mensaje |
|---|---|---|
| Sin turno abierto | 400 | "No hay turno abierto" |
| Carrito vacío | 422 | "La venta no tiene ítems" |
| Ítem combustible | 422 | "El producto X es combustible: use el flujo de surtidor" |
| Cantidad ≤ 0 | 422 | "Cantidad inválida en el producto X" |
| Producto no existe / inactivo / sin IVA asignado | 404 / 422 | mensaje con el código del producto |
| Secuencial agotado | 409 | `SequentialExhaustedError` con el rango y "Renovar autorización SRI" |
| Punto de emisión no configurado | 500 | "Falta `retail_emission_point_id` en system_config" |
| Suma de pagos ≠ total | 422 | "Los pagos no cubren el total ($X)" |
| Tarjeta sin `reference_code` cuando el método lo exige | 422 | "La tarjeta requiere código de referencia" |
| Vuelto negativo (recibido < total) | 422 | "El efectivo recibido es menor al total" |

### 4.3 Doble pulsación (idempotencia)

Riesgo real: no hay bloqueo de pistola que nos salve. Dos POST simultáneos = dos ventas, dos
secuenciales, dos facturas.

Mitigación Fase A (barata y suficiente):

- **UI**: deshabilitar el botón "Cobrar" en cuanto se envía (igual que el resto del POS).
- **Backend**: guardia anti-duplicado — si existe un `Dispatch` `COLLECTED` con el mismo
  `person_id`, mismo `total` y mismo conjunto de productos creado hace **< 10 s**, responder
  `409 "Venta duplicada: espere unos segundos"`. Es visible, no silencioso.

Fase B (si molesta): aceptar `X-Idempotency-Key` del POS y guardarla en una tabla de claves o en
`dispatches.order_id`.

### 4.4 Reimpresión

`GET /api/pos/retail-sales/{order_id}/receipt-data` → mismo payload que el `receipt_data` del POST.

**No** reutilizar `/api/pos/dispatches/{order_id}/receipt-data`: ese arma `fuelData` con galones y
`subtotal = total/1.15` hardcodeado (`dispatches.py:995`). Rama propia, sin tocar la de combustible.

---

## 5. Reglas de negocio

| Regla | Valor |
|---|---|
| Cliente obligatorio | **Sí** (mismo criterio que `SALE`: `requires_customer=true`) |
| Formas de pago | `EFECTIVO` y `TARJETA` — lista blanca `is_counter_payment AND credit_contract_type IS NULL` (v0.46.0), ver `docs/FORMAS_DE_PAGO.md` |
| Pago mixto | **No** en Fase A (sigue pendiente para combustible también) |
| Tarjeta con referencia | si `payment_methods.requires_reference = true`, exigir `reference_code` |
| Vuelto | solo efectivo; se calcula en backend y se imprime. **No se registra como pago** |
| Monto del pago | **siempre el total de la venta**, nunca el efectivo recibido |
| Precio | `products.base_price` (con IVA). Fase B: `price_list_items` por lista del cliente |
| Descuentos | no existen (Fase A) |
| Crédito | no aplica a tienda |
| Afecta caja | sí, vía `dispatch_payments` (`payment_method_id = 1` → efectivo) |
| Afecta galones | **no** — §11 |

---

## 6. Dinero: cantidades, IVA y redondeo

Esta es la parte donde un error se ve en la factura, en el ticket y en la caja al mismo tiempo.

### 6.1 Convención de precio

El POS y la BD trabajan con **precio de venta al público (con IVA)**, igual que los combustibles:

- `products.base_price` = precio unitario **con IVA**.
- `dispatch_details.unit_price` = precio unitario **con IVA**, 4 decimales (columna `Numeric(10,4)`).
- `dispatch_details.subtotal` = **neto sin IVA** (así lo guarda `complete_dispatch`, `dispatches.py:582-596`).
- `dispatch_details.tax_amount` = IVA de la línea.
- `dispatch_details.total` = `subtotal + tax_amount` = cantidad × precio con IVA.
- `dispatches.subtotal / tax_amount / total` = **suma de las líneas** (no recálculo global).

Esto es lo que ya usa Key49: `unit_price = round(det.subtotal / det.quantity, 4)`
(`key49_service.py:229`) → manda el precio **neto**, correcto para el SRI.

### 6.2 Cálculo por línea (obligatorio)

```python
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")
MIL  = Decimal("0.0001")

def q2(v: Decimal) -> Decimal:   # 2 decimales, half-up
    return v.quantize(CENT, rounding=ROUND_HALF_UP)

def q4(v: Decimal) -> Decimal:   # 4 decimales (precio unitario)
    return v.quantize(MIL, rounding=ROUND_HALF_UP)

# por línea — el neto unitario se deriva PRIMERO, igual que lo hace Key49
unit_net   = q4(unit_price_with_iva / (Decimal("1") + tax_rate))  # 4 dec
line_total = q2(unit_price_with_iva * qty)                         # con IVA
line_net   = q2(unit_net * qty)                                    # base imponible
line_tax   = line_total - line_net                                 # IVA (residuo)
```

¿Por qué derivar `unit_net` primero? Porque Key49 recalcula el precio unitario desde la BD:
`unit_price = round(det.subtotal / det.quantity, 4)` (`key49_service.py:229`). Si el neto unitario
se deriva con 4 decimales y de ahí sale la línea, lo que se guarda y lo que Key49 recalcula
**coinciden**, y la factura queda autoconsistente. Al revés (total → neto de línea → unitario)
aparecen centavos que el SRI tolera pero que descuadran el ticket contra la factura.

Reglas duras:

1. **`Decimal`, nunca `float`** en el cálculo. `float` solo al escribir en la columna, como hace el
   código actual (`float(...)`).
2. **`ROUND_HALF_UP`, nunca `round()`**: `round()` en Python es *banker's rounding*
   (`round(2.5) == 2`), lo que produce diferencias de centavos contra lo que espera un humano y
   contra PostgreSQL (`Numeric` redondea half-up).
3. **`line_tax = line_total − line_net`** (residuo). Nunca `q2(line_net * rate)`: así el IVA y el
   neto suman exactamente el total de la línea y el SRI no rechaza por descuadre.
4. **Totales = suma de líneas**, no `total / 1.15` sobre el gran total. Con ítems de IVA distinto
   (15 % y 0 %) el cálculo global es directamente incorrecto.
5. **`-0.0`**: en las respuestas usar `money()` de `app/services/money.py` (normaliza el cero
   negativo). Ojo: `money()` usa `round()` de Python, así que es **normalización de salida**, no el
   cálculo: el redondeo de negocio se hace antes con `q2` / `q4`.
6. `quantity`: `Numeric(12,4)`. Para lubricantes usar enteros o medios, pero validar que
   `quantity > 0` y que no exceda 4 decimales.
7. **Nunca** reutilizar el camino `body.items` de `create_dispatch` (`dispatches.py:461-486`): ahí
   `subtotal` se guarda como neto y `total` se recalcula con `(1 + rate)`, convención **distinta** a
   `complete_dispatch`. Copiar la de `complete_dispatch` (§6.1).
8. **Respuestas HTTP: `float`, nunca `Decimal`.** Pydantic serializa `Decimal` como **string** y el
   POS explota con `.toFixed()` (bug real del resumen de turno, v0.42.3). El middleware
   `DecimalFixMiddleware` parchea strings tipo `"12.34"`, pero no hay que depender de él: usar
   `money()` / `float()` en los esquemas de respuesta.

### 6.3 Casos borde a cubrir en tests

| Caso | Esperado |
|---|---|
| 1 ítem IVA 15 %, $12.50 × 2 | total 25.00 · neto 21.74 · IVA 3.26 |
| 1 ítem IVA 0 % | neto = total · IVA 0.00 |
| Mezcla 15 % + 0 % | totales = suma de líneas por tasa |
| Total con centavo quebrado ($10.01, IVA 15 %) | neto + IVA == 10.01 exacto |
| Pago con vuelto | `change_amount = recibido − total`, nunca negativo |
| Pago exacto | `change_amount = 0.00`, no `-0.0` |
| Suma de pagos < total | 422 |
| Cantidad 0.5 | línea correcta, `unit_price` a 4 decimales |

---

## 7. Fechas y zona horaria (Ecuador, UTC−5)

Reglas (ya son la convención del proyecto — `app/config.py:6`):

1. **Siempre `datetime.now(ECUADOR_TZ)`**. Nunca `datetime.utcnow()` ni `datetime.now()` sin tz.
2. Para una **fecha** (clave de acceso, costo vigente): `datetime.now(ECUADOR_TZ).date()`.
   No `date.today()` (depende del TZ del proceso).
3. `created_at` lo pone PostgreSQL (`server_default=func.now()`) → es un **instante**, siempre con
   tz. Se serializa con tz; el POS hace `new Date(...)` y `toLocaleTimeString('es-EC')`.
4. **El ticket** no formatea fechas en el backend: el POS manda `date` / `time` ya formateados
   (`new Date().toLocaleDateString('es-EC')`), igual que combustible, caja y cierre.
5. `accounting_date` es de `shifts`, no de `dispatches`. Un turno que cruza medianoche sigue siendo
   el mismo turno: la venta de tienda a las 00:30 pertenece al turno abierto (y a su fecha contable).
6. **Cuidado con agrupar por día** en consultas nuevas: `func.date(created_at)` sobre
   `timestamptz` convierte a la zona **del servidor** (normalmente UTC), así que una venta de las
   20:00 de Ecuador cae en el día siguiente. En código nuevo usar
   `(created_at AT TIME ZONE 'America/Guayaquil')::date`. Los dashboards actuales tienen este
   defecto latente (heredado del combustible): **no arreglarlo en esta fase**, pero **no
   reproducirlo** y dejarlo anotado en `CODE_REVIEW_FINDINGS.md`.
7. La **clave de acceso** exige que la fecha codificada sea la de emisión (hoy). El loop de
   reintento ya la regenera al cruzar medianoche (`_refresh_access_key_for_today`); no hay que
   tocarlo.

---

## 8. Key49 — cómo se llama al API externo

**Conclusión: se llama exactamente igual que hoy. Un solo `POST /invoices`, sin integración
nueva, sin cliente HTTP nuevo, sin cola distinta.**

### 8.1 Contrato actual (`key49_service.py`)

```
POST {key49_base_url}/invoices
Authorization: Bearer <key49_api_key>
Content-Type: application/json
X-Idempotency-Key: dispatch-{id}-{timestamp}
```

| Respuesta | Acción | `sri_status` |
|---|---|---|
| **202** | guarda `key49_invoice_id` + `key49_access_key`, lanza `_poll_autorizacion` (10 × 2 s) | `CREATED` |
| **400** | guarda `error.code` / `error.message` / `details` | `FAILED` |
| **429 / 5xx / red** | queda para el loop | `PENDING` |
| **409** | linkea `error.existing_document` (no pierde la referencia) | el que reporte Key49 |

Config en `system_config`: `key49_api_key`, `key49_base_url` (default `https://key49.apx5.com/v1`).

### 8.2 Diferencias del payload retail (solo contenido)

| Campo | Combustible | Tienda |
|---|---|---|
| `access_key` | serie del surtidor | **serie de tienda** (`001-002-…`) |
| `establishment` / `issue_point` / `sequence_number` | del `emission_point` del dispenser | del `retail_emission_point_id` |
| `items[]` | 1 ítem | **N ítems** (el payload ya itera) |
| `items[].unit_of_measure` | `GAL` | código de unidad del SRI (§8.4) |
| `additional_info.placa` | placa | **omitir** (o "VENTA MOSTRADOR") |
| subsidio | sí | no existe |

`emitir_factura(db, dispatch_id)` **sirve tal cual**: arma los ítems desde `dispatch_details` +
`products` y no mira surtidor, galones ni subsidio (`key49_service.py:194-235`).

### 8.3 Tres ajustes recomendados (≈30-40 líneas)

1. **Idempotency key estable.**
   Hoy: `f"dispatch-{dispatch_id}-{datetime.now(ECUADOR_TZ).timestamp()}"` → lleva timestamp, así que
   **cada reintento es un documento distinto** para Key49. Si Key49 creó la factura y el timeout
   cortó la respuesta, el reintento solo se salva por el manejo del 409.
   Propuesto: `f"dispatch-{dispatch_id}-{dispatch.access_key}"`.
   **Probar contra Key49 antes de desplegar**; si rechazan el reuso, se deja como está.
2. **`additional_info` condicional**: no enviar `placa` cuando el despacho es de tienda.
3. **Mensaje accionable** cuando falta punto de emisión: hoy devuelve `FAILED` con
   "Datos insuficientes para factura electrónica". Distinguir "falta configurar
   `retail_emission_point_id`" de "el cliente no tiene identificación".

### 8.4 Unidad de medida (validar antes del go-live)

El payload manda `product.unit` **crudo** (`key49_service.py:225`). Hoy el producto `ACEITE` del
seed está en `"UNIDAD"`. Para facturar hay que:

1. Guardar en `products.unit` el **código del catálogo de unidades de medida del SRI** (para
   lubricantes/unidades, no `"UNIDAD"` ni texto libre).
2. Emitir **una factura real en ambiente PRUEBAS** con 2 ítems (uno 15 %, uno 0 %) y verificar
   `unidadMedida`, `IVA`, clave de 49 dígitos y totales.
3. Solo entonces pasar a producción.

El IVA 0 % ya está soportado (`RATE_CODE_BY_PERCENT` en `key49_service.py:47` mapea 0 → código
`"0"`), así que un lubricante exento no requiere tocar el servicio — solo la tasa correcta en
`tax_types`.

No adivinar el código: se confirma contra Key49/SRI.

### 8.5 Lo que ya funciona sin tocar nada

- `retry_pending_invoices` (PENDING + `COLLECTED` + edad ≥ 120 s + cutoff 72 h) **no filtra por tipo
  ni surtidor** → cubre tienda.
- `sri_sync_service` (reconciler de estados no finales con `key49_invoice_id`) **tampoco** filtra.
- `GET /dispatches/{order_id}/sri-status` y `POST /dispatches/{order_id}/retry-sri` son por
  `order_id` → sirven para ventas de tienda sin cambios.
- El `access_key` se genera local y **viaja en el payload**, así que la clave impresa coincide con
  la oficial (misma razón por la que el reenvío de otro día obliga a regenerarla).

---

## 9. Ticket de impresión

### 9.1 Mecanismos actuales (no confundirlos)

| Documento | Mecanismo |
|---|---|
| Combustible | **archivo editable** `/var/lib/powerfin/pos/receipt-template.txt` (`GET/PUT /api/print/template`) |
| Movimiento de caja | string **hardcodeado** en `TemplateRenderer.cashMovementTemplate()` |
| Cierre de turno | string **hardcodeado** en `TemplateRenderer.shiftCloseTemplate()` |

`TemplateRenderer.render()` **no tiene loops**: es plantilla de una sola entidad. El precedente
correcto para el bloque de ítems es `{{noncash_lines}}` / `{{meter_lines}}` del cierre de turno:
bloque multi-línea inyectado en una línea, con guard `{#noncash}` / `{/noncash}`. Igual: `{{item_lines}}`.

### 9.2 Plan

1. `PrintResource` acepta `type = "RETAIL_SALE"`.
2. `ReceiptBuilder.buildRetailSaleReceipt` + `RetailSaleData`.
3. `TemplateRenderer.retailSaleTemplate()` + `renderRetailSale(...)`.
4. **Los ítems viajan como array** (`code, name, quantity, unit, unit_price, line_total`) y el
   formateo a columnas se hace **en Java**. Si los formatea el POS, la reimpresión desde el backend
   formatea distinto y los dos tickets no coinciden.
5. Impresora: `system_config.cash_printer_ip` / `cash_printer_port` (igual que CASH_MOVEMENT).
   **No** `dispensers.printer_ip`. Sin fallback silencioso: si falta, error visible.
6. Condicionales nuevos: `{#items}`, `{#customer}`, `{#invoice}`, `{#change}`, `{#iva0}`.
7. Fase B: mover la plantilla a archivo propio (`/var/lib/powerfin/pos/retail-template.txt`) y
   exponer `GET/PUT /api/print/template/{type}`.

### 9.3 Layout (48 columnas, Font B)

```
        NEOGAS - NARANJAL
        R.U.C.: 0999999999001
        DIRECCION...
-----------------------------------
FECHA Y HORA: 03/12/2026 15:42
ORDEN: OV-20261203154211-887
FACTURA: 001-002-000000034
CLAVE: 0312202601...
AMBIENTE: 2  EMISION: 1
-----------------------------------
CLIENTE: JUAN PEREZ
CED/RUC: 0912345678
TURNO: 41  CAJERO: CARLOS
-----------------------------------
CANT DESCRIPCION          P.UNIT  TOTAL
2 ACEITE MOBIL 20W50 UN   12.5000  25.00
1 ADITIVO STP GASOLINA     6.8000   6.80
-----------------------------------
SUBTOTAL:                        $27.65
IVA 15%:                          $4.15
===
        TOTAL:                    $31.80
===
FORMA DE PAGO: EFECTIVO
RECIBIDO: $40.00   VUELTO: $8.20
-----------------------------------
   DOCUMENTO CON VALIDEZ TRIBUTARIA
   DESCARGA DE FACTURA EN: www.sri.com.ec
        POWERFIN GAS
      GRACIAS POR SU COMPRA
```

Notas del layout:

- `P.UNIT` es el precio **con IVA** (convención de §6.1); `SUBTOTAL` es la base **sin IVA**.
- Los números del ejemplo cuadran con el request de §4.2: 25.00 + 6.80 = **31.80**;
  neto 21.74 + 5.91 = **27.65**; IVA 3.26 + 0.89 = **4.15**; vuelto 40.00 − 31.80 = **8.20**.
- Si hay ítems con IVA 0 %, agregar una línea `IVA 0%: $x.xx` (condicional `{#iva0}`).
- Nombre largo → segunda línea con sangría; **nunca** cortar el nombre a la mitad.
- Cerrar con 4-6 líneas `.` (como el resto de tickets) antes del corte.

No debe imprimir: MANGUERA, PRODUCTO (grado), galones, SUBSIDIO, PRECIO SIN SUBSIDIO, PLACA.

### 9.4 Reglas ya pagadas con hardware real (no romper)

- `LINE_SPACING = ESC 2` (medido en la 3nStar RPT004). **Nunca `ESC 3`**: esa firmware lo ignora y
  las letras se montan.
- El renderer **descarta líneas en blanco** (`if (line.isBlank()) continue`): el aire se hace con
  `[FEED n]` (`TemplateRenderer.java:238`), no con `\n\n`.
- **Cada etiqueta de cierre `{/xxx}` va sola en su línea** (dos bugs ya causados por esto).
- Separadores `---` / `===`; `[CENTER]`, `{{DOT:label:value}}`. Ambos separadores salen
  como línea de guiones. **Ningún ticket usa negrita**: `[BOLD]` se sigue aceptando en
  plantillas antiguas (archivo en disco / API) pero solo se descarta, sin emitir `ESC E 1`.
- Columnas: los separadores usan `COLUMNS = 50` pero `formatDottedLine` usa 48 → para ítems usar 48.
- Verificación sin papel: `POST /api/print` con `"preview": true` devuelve el texto renderizado →
  tests junit que afirman ítems, IVA y total.

---

## 10. POS (frontend)

Misma app, mismo login, mismo turno. **No es otro sistema.**

Archivos:

```
pos/src/routes/(pos)/store/+page.svelte          # ruta nueva
pos/src/lib/components/StoreSaleWizard.svelte    # flujo (cliente → ítems → pago → ticket)
pos/src/lib/components/StoreProductGrid.svelte   # grilla + buscador por categoría
pos/src/lib/components/StoreCart.svelte          # carrito (cantidad, quitar, total)
pos/src/lib/api/powerfin.ts                      # +3 funciones (~80 líneas)
pos/src/lib/api/types.ts                         # RetailProduct, RetailSaleRequest, RetailSaleResponse
pos/src/routes/(pos)/+page.svelte                # +1 tile "Tienda / Lubricantes" si retail_enabled
```

Reutiliza tal cual: `CustomerSearch.svelte`, `CustomerForm.svelte`, `IdTypeTabs.svelte`,
`PrintPrompt.svelte`, `$config`, `$auth`, `$shift`.

Reglas:

- Ocultar el tile si `retail_enabled` es `false`.
- **No tocar `SaleWizard.svelte`** (1.461 líneas, atado a pistola/preset/surtidor).
- Errores del backend **visibles** (`errorDetail(res, fallback)` ya existe en `powerfin.ts`).
- Botón "Cobrar" deshabilitado al enviar (§4.3).
- Precios y totales: mostrar siempre 2 decimales; el cálculo real es del backend.
- **Lector de código de barras** (teclado): el buscador de la grilla debe aceptar `products.code`
  y, al recibir `Enter`, agregar el ítem al carrito. Es casi gratis y evita teclear códigos largos.
- Política de impresión: reusar `printer_policy` (`ALWAYS` / `ASK` / `NEVER`) de `$config`, igual que
  `SaleWizard`, y `PrintPrompt.svelte` para el caso `ASK`.
- `bridge.printReceipt(data)` ya acepta `unknown`: solo cambia el payload (`type: 'RETAIL_SALE'`).
- Tema por producto: reusar `grade-theme.ts` **no aplica** (es para grados de combustible); no
  inventar colores nuevos por categoría en Fase A.
- Tests: `pos/src/lib/utils/*.test.ts` para el helper de totales del carrito (solo previsualización;
  la verdad está en el backend).

---

## 11. Dashboard, reportes y exports

### 11.1 Lo que funciona gratis

- `sales-by-day`, `sales-by-product`, `top-products`, `sales-by-payment`: incluyen la tienda porque
  suman `dispatch_details` / `dispatch_payments` sin filtrar tipo.
- Caja y cierre de turno: ver §2.
- Utilidad: `dispatch_details.unit_cost` congelado, igual que combustible.

### 11.2 Lo que hay que ajustar (riesgo #1 de la fase)

`dashboard.py` suma `DispatchDetail.quantity` **sin filtrar `is_fuel`** en ~8 sitios:

| Endpoint | Línea aprox. | Efecto del bug |
|---|---|---|
| `GET /summary` (KPI `total_gallons`) | 107 | unidades de lubricante contadas como galones |
| `sales-by-day` (`total_gallons`) | 187 | ídem |
| `sales-by-product` (`total_liters`) | 305 | ídem |
| `top-products` | 439 | ranking mezclado |
| `evolution` (`gallons`) | 514 | gráfica inflada |
| `evolution` variantes | 725, 809 | ídem |
| `gallons-by-product` | 862 | ídem |
| `gallons-by-period` | 941 | ídem |

**Arreglo:** unir `Product` + `ProductCategory` y filtrar
`ProductCategory.is_fuel == true` en las métricas de **galones**. En `sales-by-product` (dinero) la
tienda **sí** debe aparecer; solo cambia la etiqueta/unidad de la columna.

Decisiones de presentación:

- Etiqueta "galones" solo para combustible; para tienda usar "unidades".
- ¿Se quiere un KPI separado "Ventas Tienda ($)"? Recomendado: una fila más en el resumen, no
  mezclar en el mismo número.
- `reports.py:71,96,117` y `export_service.py:423`: la columna "Surtidor" muestra `#None` para
  tienda → mostrar "TIENDA".
- El KPI `dispatch_count` del resumen de turno contará cada venta de tienda como un "despacho".
  Hoy **no se imprime** en el ticket de cierre (solo `sales_cash_count`), así que no urge; si se
  llegara a mostrar, separar combustible / tienda.
- `sales_cash_count` = "VENTAS EFECTIVO (N)" del ticket de cierre **sí** incluye la tienda. Es
  contablemente correcto (es efectivo del turno); si el gerente quiere verlo aparte, agregar una
  línea más al resumen — **sin cambiar la fórmula**.

---

## 12. INVARIANTES: no romper la venta de combustible

### 12.1 Archivos que **no se tocan**

| Archivo | Por qué |
|---|---|
| `pos/src/lib/components/SaleWizard.svelte` | flujo completo de combustible |
| `pos/src/lib/stores/pendingOrders.ts`, `dispensers.ts` | estado de surtidores |
| `fusion-bridge/**/dispatch/**` | autorización, preset, STOP, recovery |
| `fusion-bridge/**/print/TemplateRenderer.java` (métodos existentes) | plantilla de combustible, caja y cierre — solo **agregar** |
| `pos_backend/app/api/dispatches.py` → `create_dispatch`, `complete_dispatch`, `complete_dispatch_by_pump`, `collect_dispatch`, `cancel_dispatch` | flujo de surtidor (solo se agrega `dispatch_type_id` a la **respuesta** de historial) |
| `pos_backend/app/api/cash.py` | fórmula de caja — **no se toca en Fase A** |
| `pos_backend/app/api/shifts.py` → `_compute_shift_summary` | fórmula del cierre — **no se toca en Fase A** (la línea informativa opcional de §11.2 no altera la fórmula) |

### 12.2 Invariantes que deben seguir ciertas

1. La guardia de doble autorización por `hose_id` (`dispatches.py:147-166`) **no se altera**: la
   tienda no tiene `hose_id`, así que `hose_id = NULL` nunca colisiona con una pistola.
2. `dispatch_cleanup.py` solo barre `AUTHORIZED AND total = 0` → la tienda nace `COLLECTED` con
   total > 0, **nunca** la toca. **No** crear la venta en `AUTHORIZED` "para luego cobrarla".
3. `collect_dispatch` exige `status='COMPLETED'` → no se reutiliza para tienda.
4. El resumen de turno y la caja **no cambian de fórmula**; solo ganan movimientos.
5. `payment_method_id == 1` = efectivo sigue siendo el criterio (deuda conocida, se respeta).
6. La plantilla de combustible (`defaultTemplate()` / archivo) **no se modifica**.
7. `/api/pos/dispatches/active` no devuelve ventas de tienda (ya solo mira `AUTHORIZED`/`COMPLETED`).

### 12.3 Verificación obligatoria antes de cerrar la fase

```
cd pos_backend && source venv/bin/activate && pytest          # 644+ tests, 0 fallos
cd fusion-bridge && ./mvnw test                                # 74+ tests, 0 fallos
cd pos && npm run test && npm run check                        # 85+ / 0 errores TS
cd admin && npm run check                                      # 0 errores
```

Y prueba manual en Naranjal: **una venta de combustible completa** (buscar cliente → autorizar →
despachar → cobrar → imprimir) **y** una venta de tienda, en el mismo turno; luego cerrar el turno
y verificar que el efectivo cuadra con lo que dice el resumen.

---

## 13. Admin

Casi no hay trabajo: `app/api/admin/products.py` ya tiene CRUD completo (código, nombre, categoría,
unidad, `base_price`, `tax_type_id`, soft-delete) y `product_cost_history` para costos.

Pendiente pequeño:

- [ ] Filtro "solo no combustible" y columna de IVA visible en el listado de productos.
- [ ] Al crear un producto de tienda, la unidad debe ofrecerse del **catálogo SRI** (§8.4).
- [ ] Verificar que el formulario no permita `is_fuel` en categorías de tienda (la categoría manda).
- [ ] Menú "Tienda" (opcional; con la gestión de productos existente alcanza).
- [ ] Formas de pago de la tienda: filtrar por `is_counter_payment` y `credit_contract_type IS NULL`
      (v0.46.0) — el crédito y el cheque no aplican a tienda.
- [ ] Si se quiere ver ventas de tienda por separado: filtro por `dispatch_types.code` en reportes.

---

## 14. Plan por fases

### Fase A — venta de tienda operativa (`v0.47.0`)

| # | Tarea | Sistema | Est. |
|---|---|---|---|
| A1 | Migración: `dispenser_id` nullable + seeds (`RETAIL`, emission point, `retail_*` config) | backend | 60 líneas |
| A2 | `retail_service.py` (importes con Decimal + IVA por línea) + tests unitarios | backend | 120 + 120 |
| A3 | `api/retail.py`: `GET products`, `POST retail-sales`, `GET receipt-data` | backend | 320 |
| A4 | Schemas + router + `retail_enabled` en `/config` | backend | 120 |
| A5 | Tests API: 15-20 casos (§6.3, §4.2) | backend | 400 |
| A6 | Ajustes Key49 (§8.3) + verificación en PRUEBAS | backend | 40 |
| A7 | `RETAIL_SALE` en bridge: data class + renderer + plantilla + tests | bridge | 300 + 120 |
| A8 | POS: ruta `/store`, wizard, grilla, carrito, cliente, pago, impresión | POS | 800 |
| A9 | POS: tipos + cliente API + tests del helper de totales | POS | 150 + 80 |
| A10 | Filtros `is_fuel` en métricas de galones (8 sitios) + tests | backend | 120 |
| A11 | Docs: este documento + `POS_BACKEND.md` + `API_CONTRACT.md` + `FUSION_BRIDGE.md` + `NEXT_SESSION.md` + `ROADMAP.md` | docs | — |
| A12 | Cierre de fase: suite completa, `svelte-check`, commit y **tag `v0.47.0`** (flujo obligatorio de AGENTS.md) | todos | — |

### Fase B — endurecimiento (`v0.48.0`)

- Reimpresión desde historial con `key49_access_key` correcta.
- Edición de la plantilla retail como archivo (`/api/print/template/{type}`).
- Precios por lista (`price_list_items`) para tienda.
- Costs/margen de lubricantes cargados (`scripts/import_product_costs.py`).
- Permisos por rol (¿el despachador puede vender tienda? ¿solo supervisor?).
- Pago mixto (si se decide a nivel de todo el POS).
- `CODE_REVIEW_FINDINGS.md`: anotar el defecto de `func.date(created_at)` con UTC.

---

## 15. Riesgos y mitigaciones

| # | Riesgo | Impacto | Mitigación |
|---|---|---|---|
| R1 | Unidades de tienda contadas como galones en el dashboard | KPI falsos | §11.2, con tests |
| R2 | IVA mal calculado (global vs por línea, o `round()` bancario) | factura rechazada / ticket descuadrado | §6.2 + tests de §6.3 |
| R3 | Nace la venta en `AUTHORIZED` y `dispatch_cleanup` la cancela | venta perdida | nace `COLLECTED` |
| R4 | Doble pulsación → 2 facturas / 2 secuenciales | problema fiscal | §4.3 |
| R5 | Punto de emisión mal configurado → `FAILED` en cada venta | ventas sin factura | §3 B1 + mensaje accionable |
| R6 | Unidad de medida inválida → rechazo del SRI | ídem | §8.4, prueba en PRUEBAS |
| R7 | `subtotal = total / 1.15` reutilizado en tienda | ticket/factura incorrectos con IVA 0 % | rama propia del receipt |
| R8 | El ticket retail se cae a la plantilla de combustible | ticket con galones y subsidio | tipo propio `RETAIL_SALE` |
| R9 | Se toca `SaleWizard` "para reutilizar" | rompe la venta de combustible | §12.1 |
| R10 | `key49_enabled=false` en Naranjal acumula PENDING | backlog fiscal | §3 B4 + monitor |

---

## 16. Convenciones de código (obligatorias)

- **Documentación en español, código en inglés** (nombres, comentarios, commits).
- Nombres: `snake_case` Python, `PascalCase` componentes Svelte, `kebab-case` archivos TS.
- Commits: `feat(pos-backend): retail sale endpoint`, `feat(pos): store sale wizard`,
  `feat(fusion-bridge): retail receipt`, `test(...)`, `docs: ...`.
- **Sin fallbacks silenciosos.** Todo error se propaga con mensaje accionable. Nada de "Plan B"
  automático (regla del proyecto).
- **Dinero**: `Decimal` + `ROUND_HALF_UP`, `money()` en respuestas, `float()` solo al persistir.
- **Fechas**: `ECUADOR_TZ` siempre; `date` desde `datetime.now(ECUADOR_TZ).date()`.
- **Migraciones**: una revisión nueva por cambio, `down_revision` = head actual; incluir `downgrade()`.
  Probar en `powerfin_gas_test` antes. Si el `downgrade()` no es seguro, debe **fallar con mensaje**,
  no dejar el esquema a medias.
- En `tests/conftest.py` hay que **agregar el `DispatchType` `RETAIL`** (hoy siembra SALE/CREDIT/
  CALIBRATION/TEST, ids 1-4) y ajustar el `setval` de la secuencia.
- Recordar que los tests corren con `DATABASE_NAME=powerfin_gas pytest` si el `.env` apunta a
  `powerfin_gas_naranjal`.
- No agregar dependencias nuevas sin justificarlo (el módulo no necesita ninguna).
- Tests: cada regla de negocio de §4.2 y cada caso de §6.3 con su test.

### 16.1 Errores del pasado que NO se repiten

Cada uno costó un incidente real en producción. Si el código nuevo los repite, es un bug:

| Bug ya sufrido | Dónde | Regla para la tienda |
|---|---|---|
| `-0.0` serializado como string `"-0.0"` → el POS hace `.toFixed()` sobre un string y la pantalla revienta | resumen de turno, v0.42.3 | `money()` en respuestas, y nunca `Decimal` en un schema |
| Total real 0 con `round(-1e-16, 2)` → `-0.0` | caja | normalizar con `money()` |
| `ESC 3 n` ignorado por la 3nStar → letras montadas | tickets | `ESC 2` (`LINE_SPACING`), nunca `ESC 3` |
| Etiqueta de cierre `{/xxx}` compartiendo línea → se traga el texto siguiente | ticket de combustible | cada `{/xxx}` sola en su línea |
| Método de crédito resuelto **por nombre** → match con "TARJETA CREDITO/DEBITO" y la venta se grabó/impreso como tarjeta | POS | resolver por **código** (`EFECTIVO`, `TARJETA`), nunca por `includes('...')` |
| Factura `PENDING` sin `key49_invoice_id` **no se reenvía sola** | SRI | reenvío manual (`SOP_REENVIO_SRI_KEY49.md`) |
| Clave de acceso con fecha de ayer → `INVALID_ISSUE_DATE` (400) | Key49 | regenerar la clave al cruzar medianoche |
| Tenant de Key49 en ambiente **PRUEBAS** → error SRI 35 | v0.37.2 | verificar `sri_environment = 2` antes de habilitar (B2) |
| Fallback silencioso a cédula (`05`) con un tipo de identificación desconocido | Key49 | `UnsupportedIdTypeError`, nunca un default |
| Cobro de un despacho en `$0.00` (carrera con el Wayne) | POS | validar `total > 0` antes de cobrar |
| Venta de tienda registrada en `AUTHORIZED` | — | nace `COLLECTED` (§12.2) |

---

## 17. Plan de despliegue

1. **Solo Naranjal.** `scripts/deploy-to-server.sh` con la estación de Naranjal; PAUTE no se toca
   (regla vigente: PAUTE está en producción con `v0.40.10`).
2. Antes: correr la migración en `powerfin_gas_test` y luego en la BD de Naranjal (el deploy ya
   auto-ejecuta Alembic).
3. Insertar/configurar `retail_enabled`, `retail_emission_point_id`, `cash_printer_ip` / `cash_printer_port`.
4. Verificar `key49_enabled`. Si está `false` (estado actual de Naranjal), la tienda funciona y las
   facturas quedan `PENDING` — decisión consciente, con el monitor SRI como tablero.
5. Prueba en vivo: una venta de tienda en efectivo con vuelto, una con tarjeta, y **una venta de
   combustible completa en el mismo turno**.
6. Cierre de turno: verificar que el efectivo coincide con lo físico.
7. Reimprimir el ticket de tienda desde historial y compararlo con el original.

**Rollback:** apagar `retail_enabled` (el módulo desaparece del POS y se deja de facturar tienda).
La migración nullable **no** se revierte en caliente; el `downgrade()` solo se usa si no hay ventas
registradas.

---

## 18. Decisiones abiertas (para confirmar antes de codificar)

1. **Nombre del punto de emisión** de tienda: ¿`001-002`? Lo define el contador de Naranjal.
2. **Unidad de venta** de lubricantes: código exacto del catálogo SRI (validar en PRUEBAS).
3. ¿**Factura siempre** o el cliente puede pedir "sin factura"? (hoy combustible siempre factura).
4. ¿Precio de tienda **único** o por lista de precios? (Fase A: único).
5. ¿Se permite vender lubricante a un **vehículo con contrato de crédito**? (hoy: no aplica).
6. ¿**Quién** puede vender tienda: cualquier despachador o solo supervisor?
7. ¿**Control de stock** ahora o después? (si es ahora, cambia el modelo: tabla nueva).
8. ¿Los ítems de tienda deben aparecer en el **export contable** del ERP Powerfin?

---

## 19. Anexo — consultas de verificación

```sql
-- ¿la migración quedó bien?
SELECT is_nullable FROM information_schema.columns
WHERE table_name='dispatches' AND column_name='dispenser_id';   -- YES

-- configuración mínima
SELECT key, value FROM system_config
WHERE key IN ('retail_enabled','retail_emission_point_id',
              'key49_enabled','sri_retry_enabled','sri_sync_enabled',
              'cash_printer_ip','cash_printer_port');

-- punto de emisión de tienda y su rango
SELECT emission_point_id, establishment, emission_point, current_sequential,
       sequential_start, sequential_end, is_active
FROM emission_points ORDER BY emission_point_id;

-- ventas de tienda del día (ojo: `created_at` es timestamptz)
SELECT d.order_id, d.sequential_number, d.total, d.status, d.sri_status,
       d.key49_invoice_id, p.name, d.created_at AT TIME ZONE 'America/Guayaquil' AS local
FROM dispatches d
JOIN dispatch_types dt ON dt.dispatch_type_id = d.dispatch_type_id
LEFT JOIN persons p ON p.person_id = d.person_id
WHERE dt.code = 'RETAIL' AND d.created_at >= now() - interval '1 day'
ORDER BY d.created_at DESC;

-- cuadre: las ventas de tienda deben estar en los pagos del turno
SELECT pm.name, count(*), sum(dp.amount)
FROM dispatch_payments dp
JOIN dispatches d ON d.dispatch_id = dp.dispatch_id
JOIN payment_methods pm ON pm.payment_method_id = dp.payment_method_id
WHERE d.shift_id = :shift_id AND d.status = 'COLLECTED'
GROUP BY pm.name;

-- ¿unidades de tienda contaminando galones? (debe dar 0 para is_fuel=false en métricas)
SELECT pc.is_fuel, sum(dd.quantity)
FROM dispatch_details dd
JOIN products p ON p.product_id = dd.product_id
JOIN product_categories pc ON pc.category_id = p.category_id
JOIN dispatches d ON d.dispatch_id = dd.dispatch_id
WHERE d.status = 'COLLECTED'
GROUP BY pc.is_fuel;
```

---

## 20. Historial de este documento

| Fecha | Cambio |
|---|---|
| 2026-12-03 | Análisis inicial: arquitectura, tablas, caja, impresión, Key49, plan por fases |
| 2026-12-03 | Revisión de convenciones: dinero/IVA por línea, zona horaria Ecuador, redondeos, idempotencia, §12 invariantes, §17 decisiones abiertas |
| 2026-12-03 | Segunda revisión: §0 orden de trabajo y DoD, aritmética del ticket corregida, `dispatch_payments.amount` vs vuelto, `emission_point_id` obligatorio, `unit_net` derivado primero (consistencia con Key49), §16.1 errores del pasado, plan de despliegue y rollback |
| 2026-12-06 | v0.46.0 se usa para **formas de pago** (dos flags + guardia); la venta de tienda pasa a **v0.47.0** y su lista blanca usa `is_counter_payment` |
