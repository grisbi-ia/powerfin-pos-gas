# Impacto verificado del "modo CLIENT" de Key49 — interno Powerfin

> ✅ **CERRADO el 2026-12-08.** La validación se activó a las **10:41** y desde entonces
> `access_key == key49_access_key` en las dos estaciones (Naranjal 2/2, PAUTE 2/2, 0 rechazos).
> El DV se corrigió en `v0.46.6`, desplegado en Naranjal y en PAUTE (actualizada a `v0.46.7` el mismo
> día). Este documento queda como **registro del análisis de riesgo** previo a la activación.
>
> **Uso interno.** No enviar a Key49. Es la verificación de la respuesta de Key49
> (`docs/key49/CASO_CLAVE_ACCESO.md` §8) contra nuestras dos estaciones en producción.
> **Fecha:** 2026-12-08 · Verificado con consultas de solo lectura a ambas BD y a la API de Key49.

---

## 1. Lo esencial (estado al momento del análisis, **antes** de la activación)

Key49 **ya desplegó su cambio**: si enviamos la `access_key`, la **valida y la usa** (y si es inválida,
responde `400` con el motivo); si **no** la enviamos, la genera él y emite igual. Es decir: el fallback
de generación existe, pero **una clave inválida ya no se regenera en silencio: se rechaza**.

| | NEOGUAYAS NARANJAL | NEOGUAYAS PAUTE |
|---|---|---|
| Versión | `v0.46.3` | **`v0.40.10` (sin actualizar)** |
| Envía `access_key` en el POST | Sí | **Sí** (ya estaba en `v0.40.10`, no es un problema de versión) |
| DV con el bug `10 → 0` | Sí | **Sí** |
| Claves con DV inválido | **29 de 274 (10,6 %) → ~13/día** | **3.806 de 42.649 (8,9 %); últimos 30 días 9,2 % → ~23/día** |
| Riesgo inmediato al activar el modo | ~13 facturas/día sin emitir | **~23 facturas/día sin emitir** |

> ⚠️ **Las dos estaciones comparten tenant y API key** (mismo `md5` de `key49_api_key` en las dos
> bases). **No es posible activar el modo estricto solo en Naranjal** con las credenciales actuales:
> la validación nos toca a las dos a la vez.

**Conclusión operativa:** la validación de Key49 **no debe activarse** en nuestro tenant hasta que el
fix del DV esté desplegado en **ambas** estaciones. Si se activa antes, las ventas siguen funcionando
(el POS cobra e imprime) pero esas facturas quedan **en `FAILED`, sin reintento automático** y sin aviso
al despachador.

---

## 2. Tenant compartido y salto del 2026-08-05

La respuesta de Key49 habla de dos tenants (`0993230839001` con 29.938 y `tenant_trailers_paute` con
11.762). Verificado: **no son dos estaciones, es un cambio de tenant de la empresa el 2026-08-05**.

| Periodo | Tenant | Facturas (Key49) | Facturas (nuestra BD) |
|---|---|--:|--:|
| 17-jun → 04-ago | `tenant_trailers_paute` (anterior) | 11.762 | 11.701 |
| 05-ago → hoy | `0993230839001` (actual, **Naranjal + PAUTE**) | 29.938 | 29.653 |

- Con la API key actual **no se puede consultar nada anterior al 5-ago** (`GET /v1/invoices` de junio y
  julio devuelve `total: 0`; el 4-ago también, el 5-ago ya devuelve 195).
- Por eso el reintento de las **23 facturas de jun/jul ($418,76)** no puede reconciliarse contra Key49:
  hay que hacerlo con la key anterior o pedirle el listado a Key49.

---

## 3. Lo que PASARÍA en PAUTE si se activa hoy

Con la configuración actual de PAUTE, los `400` que dispararía el modo CLIENT son:

| Validación | ¿Dispara en PAUTE? | Detalle |
|---|---|---|
| `DV_INVALID` | **SÍ — 9,2 %** | ~23 facturas/día (704 de 7.662 en los últimos 30 días) |
| `ENV_MISMATCH` | No | `company_info.sri_environment = 2` y la clave embebe `2` |
| `RUC_MISMATCH` | No | `0993230839001` en `company_info` y en la clave |
| `DOCTYPE_MISMATCH` | No | `FACTURA` → `01` en ambos |
| `SERIES_MISMATCH` / `SEQUENCE_MISMATCH` | No | establecimiento/punto/secuencial salen del mismo `emission_point` y del mismo string |
| `EMISSION_TYPE_INVALID` | No | `emission_type = 1` |
| `MISSING_ACCESS_KEY` | Solo si algún día dejamos de enviarla | Con el comportamiento vigente Key49 **genera la clave** si el campo no viaja; ya no es un `400` |
| `DATE_MISMATCH` | Riesgo al cambiar el reintento | hoy el payload manda `issue_date = hoy` y la clave lleva su propia fecha: coinciden solo porque el reintento **regenera** la clave cada medianoche |

### 3.1 Qué pasa con un `400` hoy (las dos estaciones)

`emitir_factura()` → `400` → `sri_status = 'FAILED'` + mensaje. **El retry loop solo procesa
`sri_status='PENDING'`**, y el reconciler (`sri_sync_service`) solo lee facturas que **ya tienen
`key49_invoice_id`**. Resultado: **una factura `FAILED` no la vuelve a intentar nadie** → se acumula en
silencio (visible solo en el monitor SRI del Admin).

### 3.2 Detalles que hoy ayudan y mañana restan

| Comportamiento actual | Problema en modo CLIENT |
|---|---|
| `_refresh_access_key_for_today()` regenera la clave al cruzar medianoche | Cambia la clave de un comprobante ya impreso. Con la ventana de `issue_date` ampliada **sobra**; y si se mantiene, el payload debe mandar `issue_date` **derivado de la clave**, no `_ecuador_today()` |
| `X-Idempotency-Key: dispatch-<id>-<epoch>` | Inestable: cambia en cada intento. Debe derivarse de la venta (`sale-<estab>-<punto>-<secuencial>`) |
| `409` → adopta `existing_document` (id + clave de Key49) y marca `NOTIFIED` | **Rompe el principio "el POS es la autoridad de la clave"**: se traga un conflicto de clave y lo da por bueno. Debe alertar (un `409` significa que ese secuencial está registrado con **otra** clave) |
| Clave impresa = `dispatch.access_key` (`dispatches.py`, `"invoiceAuth"`) | La clave impresa nunca fue la del SRI (41.667 documentos). En modo CLIENT la impresa y la registrada serán la misma: imprimir **`key49_access_key or access_key`** |

---

## 4. Backlog de PAUTE que NO tiene que ver con Key49 (pero hay que facturar)

| Concepto | Facturas | Monto | Antigüedad | Estado |
|---|--:|--:|---|---|
| Ventas a crédito **CNT EP** pendientes de liquidación | 37 | **$1.206,14** | 06-oct → 07-dic | `PENDING_BULK_INVOICE` (correcto; falta correr la liquidación) |
| Pendientes > 72 h (nunca enviadas) | 23 | **$418,76** | 17-jun → 13-jul | **en el tenant viejo** → no se puede reconciliar con la key actual |
| `FAILED` por identificación inválida (anteriores a `v0.38.0`) | 102 | **$1.473,06** | 14-jul → 04-oct | 86 cédula + 14 RUC + 2 sin mensaje; **no se reintentan** |
| `REJECTED` | 3 | $54,06 | — | requieren reemisión manual |
| **Total sin factura** | **165** | **≈ $3.152** | | |

Nota: las 37 de CNT EP se cobraron (36 con tarjeta, 1 efectivo) a pesar de ser crédito público. Al subir
PAUTE a `v0.46.0+`, `POST /collect` valida método ↔ contrato (`422`) y el POS resolverá `CREDITPU` por
tipo de contrato: **esas ventas dejarán de entrar a caja**. Hay que decidir con el usuario si el cobro
con tarjeta es el proceso real de CNT o fue un atajo.

---

## 5. Orden de trabajo propuesto

### Antes de que Key49 active el modo (bloqueante, ambas estaciones)

1. **DV `10 → 1`** en `access_key_service.py` + test de regresión con los 4 vectores de §8.3.1.
   (Naranjal: 29 claves; PAUTE: 3.806 históricas / ~23 al día.)
2. **Imprimir `key49_access_key or access_key`** en ticket e historial (backend y reimpresión).
3. **Código numérico determinista** por `estab|punto|secuencial` (hoy `random`): sin esto, un reintento
   genera otra clave y el comprobante cambia de identidad.
4. **`issue_date` derivado de la clave** (y dejar de regenerar la clave por medianoche: la ventana de
   Key49 cubre la sincronización diferida).
5. **`X-Idempotency-Key` estable** por venta.
6. **`400` → dead-letter con alerta**, no `FAILED` silencioso; y `409` → alerta, no adopción silenciosa.
7. **Quitar el `except Exception: pass`** de `create_dispatch`: una venta sin clave debe ser visible.

### Después

8. Subir **PAUTE** (ventana `v0.40.10 → v0.46.x`, `docs/ACTUALIZACION.md`) con todo lo anterior dentro.
9. Pedir a Key49 **no activar el modo hasta la prueba conjunta** (§8.5) y, si es posible, **activarlo por
   tenant**: hoy compartimos tenant, así que un solo flag nos toca las dos estaciones.
10. Liquidación de las **37 de CNT EP** y decisión sobre las **23 + 101 + 3** históricas.
