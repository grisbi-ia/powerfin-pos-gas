# Caso para el equipo de Key49 — `access_key` enviada vs. `access_key` registrada

> **Fecha:** 2026-12-08 · **Emisor:** NEOGUAYAS SA (RUC `0993230839001`) · **Tenant:** producción
> **Contacto técnico:** Patricio Valarezo
> **Objetivo:** entender por qué `POST /v1/invoices` **no usa la `access_key` que enviamos** y en su
> lugar registra una clave distinta, aunque nuestra clave cumple la estructura y el módulo 11.

---

## 1. Resumen

1. Enviamos `access_key` (49 dígitos) en **todos** los `POST /v1/invoices`, tal como documenta su API
   (`docs/key49/API.md`: *«Si el cliente envía `access_key` (49 dígitos con módulo 11 válido), Key49 la
   valida… Si coincide, se usa tal cual»*).
2. En la gran mayoría de los casos Key49 **devuelve y registra otra clave** (mismo
   `establishment`/`issue_point`/`sequence_number`/`issue_date`, distinto **código numérico** y **dígito
   verificador**), y el documento queda emitido con esa otra clave.
3. **No encontramos ninguna diferencia en los datos que ustedes dicen validar** entre un caso donde
   nuestra clave sí se usó y otro donde se reemplazó — incluso entre **secuenciales consecutivos del
   mismo punto de emisión** (ver §4).
4. Detectamos además **un bug propio** en el cálculo del dígito verificador que ya estamos corrigiendo
   (§3.2). Pero ese bug explica solo ~10 % de los casos; el resto son claves **válidas** que también
   fueron reemplazadas.

Nuestra operación no se detiene por esto (guardamos la clave que ustedes devuelven), pero necesitamos
saber si el comportamiento es intencional, si hay un flag/configuración por tenant y cómo se supone que
debemos usar `access_key` para que se respete.

---

## 2. Cómo estamos enviando la factura

`POST https://key49.apx5.com/v1/invoices`

Headers:

```
Authorization: Bearer <api_key>
Content-Type: application/json
X-Idempotency-Key: dispatch-<id>-<epoch>
```

Body (datos del cliente enmascarados; el resto es literal). **Caso A** = factura
`0393b8b6-ae64-488f-a795-b5ccd3378fa0` (`002-202-000000032`):

```json
{
  "access_key": "0712202601099323083900120022020000000326979866614",
  "establishment": "002",
  "issue_point": "202",
  "sequence_number": "000000032",
  "issue_date": "2026-12-07",
  "recipient": {
    "id_type": "05",
    "id": "<cédula del cliente — en sus registros>",
    "name": "<nombre del cliente — en sus registros>",
    "address": "<dirección del cliente — en sus registros>",
    "email": "",
    "phone": ""
  },
  "items": [
    {
      "main_code": "ECO_PAIS",
      "description": "Eco País (Extra-Eco)",
      "unit_of_measure": "GAL",
      "quantity": 1.599,
      "unit_price": 2.7205,
      "discount": 0.0,
      "taxes": [{ "code": "2", "rate_code": "4", "rate": 15.0 }]
    }
  ],
  "payments": [{ "payment_method": "01", "total": 5.0, "term": 0, "time_unit": "days" }],
  "additional_info": {
    "order_id": "OV-20261207152031-075",
    "placa": "<placa>",
    "RUC Proveedor": "0190411826001"
  }
}
```

Respuesta `202` (resumida): `id = 0393b8b6-…`, **`access_key = 0712202601099323083900120022020000000321332722619`**.

| | Clave | Código numérico | DV |
|---|---|---|---|
| Enviada por nosotros | `071220260109932308390012002202000000032`**`69798666`**`1`**`4`** | `69798666` | `4` (válido) |
| Registrada por Key49 | `071220260109932308390012002202000000032`**`13327226`**`1`**`9`** | `13327226` | `9` (válido) |

Los **primeros 39 dígitos son idénticos** (fecha, tipo, RUC, ambiente, establecimiento, punto,
secuencial). Solo cambian el código numérico y el DV.

---

## 3. Cómo generamos la clave

### 3.1 Estructura (SRI, 49 dígitos)

| Pos | Campo | Valor en el caso A |
|---|---|---|
| 1–8 | Fecha emisión `DDMMAAAA` | `07122026` |
| 9–10 | Tipo comprobante | `01` |
| 11–23 | RUC emisor | `0993230839001` |
| 24 | Ambiente (`1` pruebas / `2` producción) | `2` |
| 25–27 | Establecimiento | `002` |
| 28–30 | Punto de emisión | `202` |
| 31–39 | Secuencial (9 dígitos) | `000000032` |
| 40–47 | Código numérico (8 dígitos) | `69798666` |
| 48 | Tipo de emisión | `1` |
| 49 | Dígito verificador (módulo 11) | `4` |

El código numérico lo generamos **aleatorio** (`random.randint(0, 99_999_999)`), porque la ficha del
SRI lo define como un valor único por comprobante y no tenemos un contador propio. **Si ustedes esperan
un valor determinado (p. ej. derivado del secuencial o un campo aparte en el request), avísenos: es
justo el tipo de dato que no podemos adivinar.**

### 3.2 Dígito verificador — bug nuestro (ya identificado)

Algoritmo aplicado a los primeros 48 dígitos: multiplicar de derecha a izquierda por los pesos
`2,3,4,5,6,7` (cíclico), sumar, `11 − (suma mod 11)`.

Encontré que nuestra implementación devolvía **`0` cuando el resultado era `10`**, y el valor correcto
en ese caso es **`1`** (regla: `11 → 0`, `10 → 1`). Verificado contra sus propias claves: de las **263**
facturas de este tenant, **263 cumplen** la regla `11→0 / 10→1`, y **16** de ellas tienen exactamente
el caso `11 − resto = 10` con DV `1`. Nuestra función emitía `0` en esos casos.

- Impacto: **29 de 274** claves que enviamos en esta estación tenían DV inválido. **Esas 29 fueron
  reemplazadas por ustedes**, correctamente.
- Lo corregimos en nuestro próximo despliegue.

**Pero otras 215 claves enviadas en esta estación tenían DV válido y también fueron reemplazadas** —
y ahí es donde necesitamos su ayuda.

---

## 4. El caso que no logramos explicar: secuenciales consecutivos, mismo punto

Estación **NEOGUAYAS NARANJAL**, punto de emisión **002-202**, 7 de diciembre de 2026:

| Secuencial | Hora local | Clave enviada (DV) | ¿Se usó nuestra clave? |
|---|---|---|---|
| `000000031` | 15:14:53 | `…000000031`**`06547613`**`1`**`6`** (DV 6, válido) | ✅ **Sí** — registrada igual |
| `000000032` | 15:20:31 | `…000000032`**`69798666`**`1`**`4`** (DV 4, válido) | ❌ No — registraron `…0000000321332722619` |

Mismo día, mismo RUC, mismo ambiente (`2`), mismo establecimiento (`002`), mismo punto (`202`),
secuenciales consecutivos, **ambas claves con módulo 11 válido y estructura correcta**. Una se respetó
y la otra no. No hay ningún otro campo del request que diferencie estos dos casos.

**Corte observado en esta estación (274 facturas al 08-dic 07:30):** las **30** claves que sí se
respetaron son todas del tramo **14:30 → 15:14** del 7-dic (arranque de operación). **Desde las 15:20
de ese día, 0 de 244.**

**Corte observado en nuestra otra estación (PAUTE, mismo RUC, establecimientos `003-5xx`):**

| Mes | Facturas | Con nuestra clave | Con clave generada por Key49 |
|---|--:|--:|--:|
| 2026-06 | 3.361 | 0 | 3.361 |
| 2026-07 | 7.344 | 25 | 7.319 |
| 2026-08 | 6.756 | 357 | 6.399 |
| 2026-09 | 7.021 | 971 | 6.050 |
| 2026-10 | 7.644 | **0** | 7.644 |
| 2026-11 | 7.557 | **0** | 7.557 |
| 2026-12 (1–8) | 1.695 | **0** | 1.695 |

Última factura en la que se respetó nuestra clave: **12-sep-2026 19:40**. Desde el **13-sep** no se ha
respetado **ninguna** (16.896 facturas).

---

## 5. Prueba reproducible (sandbox)

Si el comportamiento es configurable, esto debería devolver **exactamente la misma clave** que enviamos:

```bash
curl -s -X POST https://sandbox.key49.ec/v1/invoices \
  -H "Authorization: Bearer <api_key_sandbox>" \
  -H "Content-Type: application/json" \
  -H "X-Idempotency-Key: caso-access-key-$(date +%s)" \
  -d '{
    "access_key": "0812202601099323083900119999990000000015221737317",
    "establishment": "999",
    "issue_point": "999",
    "sequence_number": "000000001",
    "issue_date": "2026-12-08",
    "recipient": { "id_type": "05", "id": "<cédula de prueba>", "name": "PRUEBA KEY49",
                   "address": "QUITO", "email": "", "phone": "" },
    "items": [ { "main_code": "PRUEBA", "description": "Item de prueba", "unit_of_measure": "UNIDAD",
                 "quantity": 1, "unit_price": 1.00, "discount": 0.0,
                 "taxes": [ { "code": "2", "rate_code": "4", "rate": 15.0 } ] } ],
    "payments": [ { "payment_method": "01", "total": 1.15, "term": 0, "time_unit": "days" } ]
  }' | jq '.data.access_key'
```

Clave enviada (ambiente `1` = pruebas, generada por nuestro código nuevo): `0812202601099323083900119999990000000015221737317`
(enviar el mismo `establishment`/`issue_point`/secuencial y la misma fecha que la del request).

- Esperado: `0812202601099323083900119999990000000015221737317`
- Si devuelve otra: confirmado que el servidor **siempre** regenera la clave.

Si el número de establecimiento debe ser uno registrado en el tenant, se puede repetir cambiando
`establishment`/`issue_point` y recalculando la clave con el script del anexo.

---

## 6. Preguntas concretas

1. **¿`POST /v1/invoices` realmente usa la `access_key` del cliente cuando es válida?** Nuestro
   resultado dice que no (0 de 16.896 en nuestra otra estación desde el 13-sep-2026), pero la
   documentación dice que sí.
2. **¿Hay un flag por tenant** (p. ej. «usar clave del cliente» vs. «generar siempre»)? ¿Se cambió en
   algún momento? En esta estación el corte fue el **7-dic-2026 entre 15:14 y 15:20** (hora local
   Ecuador) y en la otra el **13-sep-2026**.
3. **¿Qué validaciones exactas aplican** a la clave recibida? Necesitamos la lista de campos
   comparados (¿compara el código numérico contra algo? ¿el tipo de emisión? ¿el ambiente del tenant?).
4. **¿Cómo se supone que enviemos el código numérico** si necesitamos que la clave sea la nuestra?
   (¿campo aparte? ¿derivado del secuencial? ¿lo impone Key49?)
5. **¿La respuesta 202 puede indicar que la clave enviada fue descartada?** Hoy no vemos ningún aviso:
   el JSON de respuesta trae `access_key` pero no un flag ni `warnings`. Nos gustaría un campo
   (`access_key_source: "client" | "generated"`) o un 4xx con motivo, para no descubrirlo comparando
   cadenas.
6. **Formato de la respuesta:** ¿`access_key` en el `GET /v1/invoices/:id` es siempre la clave
   autorizada por el SRI? (asumimos que sí; es la que guardamos e imprimimos).

---

## 7. Anexo — cálculo de la clave (referencia)

```python
W = [2, 3, 4, 5, 6, 7]

def dv(base48: str) -> int:                 # base48 = primeros 48 dígitos
    s = sum(int(c) * W[i % 6] for i, c in enumerate(reversed(base48)))
    r = 11 - (s % 11)
    if r == 11:
        return 0
    if r == 10:
        return 1                            # <-- aquí estaba nuestro bug (devolvíamos 0)
    return r

def access_key(fecha, tipo, ruc, ambiente, estab, punto, secuencial, codigo, emision=1):
    base = (fecha + tipo + ruc.zfill(13) + str(ambiente) + estab.zfill(3)
            + punto.zfill(3) + str(secuencial).zfill(9) + str(codigo).zfill(8) + str(emision))
    assert len(base) == 48
    return base + str(dv(base))
```

Vectores de prueba (todas claves **registradas por Key49**, que validan con la regla `11→0 / 10→1`):

| Clave registrada por Key49 | `11 − (suma mod 11)` | DV |
|---|---|--:|
| `0712202601099323083900120022020000000022953697416` | 6 | 6 |
| `0712202601099323083900120022020000000321332722619` | 9 | 9 |
| `0812202601099323083900120022020000001887202826211` | 10 | **1** |
| `0712202601099323083900120022020000000622258329111` | 10 | **1** |

Casos concretos de esta operación (por si quieren revisarlos del lado del servidor):

| `key49_invoice_id` | Secuencial | Clave que enviamos | Clave que registraron | ¿Usaron la nuestra? |
|---|---|---|---|---|
| `0393b8b6-ae64-488f-a795-b5ccd3378fa0` | `002-202-000000032` | `0712202601099323083900120022020000000326979866614` | `0712202601099323083900120022020000000321332722619` | No (DV nuestro válido) |
| `a97f23e5-9eb7-40c4-81d2-c78696dfb2f4` | `002-202-000000002` | `0712202601099323083900120022020000000023695657010` | `0712202601099323083900120022020000000022953697416` | No (DV nuestro inválido — bug nuestro) |
| *(`002-202-000000031`, 15:14:53)* | `002-202-000000031` | `0712202601099323083900120022020000000310654761316` | `0712202601099323083900120022020000000310654761316` | **Sí** (idéntica) |

---

## 8. Respuesta de Key49 y recomendaciones para el equipo de Powerfin POS GAS

> **Fecha:** 2026-12-08 · Revisión hecha con acceso al código, a los logs y a la base de datos de producción de Key49.

### 8.1 Causa raíz: el problema estaba en Key49

La clave de ustedes se descartaba por un **bug de Key49**, no por la validación ni por un flag:

- `InvoiceService.persistNewDocument` (creación normal de la factura) **nunca guardaba `request.access_key`**. El documento se insertaba con `access_key = NULL`.
- Al firmar, `SignConsumer` encontraba la clave vacía y **generaba una nueva en silencio** (el log de "clave inválida" solo se emite cuando la clave llega no vacía, por eso no había rastro).
- La clave del cliente **solo** se respetaba en el camino de **reciclado**, es decir cuando la factura había sido rechazada y ustedes la reenviaban.

**Evidencia en producción:**

| Tenant | Facturas con `access_key` enviada | Clave reemplazada | Clave respetada |
|---|--:|--:|--:|
| `0993230839001` (NEOGUAYAS) | 29.938 | **29.907** | 30 |
| `tenant_trailers_paute` | 11.762 | **11.760** | 0 |

Las **30 respetadas son exactamente las que pasaron por reciclado**. Eso explica también los "cortes" que ustedes observaron (**13-sep** en PAUTE y **7-dic 15:20** en NARANJAL): no fue un cambio de configuración ni un despliegue, fue que **dejaron de reenviar facturas rechazadas**. Mientras reenviaban rechazos (error `52`), las claves se respetaban; cuando dejaron de hacerlo, se respetó el 0 %.

El bug del dígito verificador de ustedes (regla `10 → 1`, devolvían `0`) **es real**, pero explica solo **29** claves: esas eran inválidas y se regeneraron correctamente. El 99,9 % restante es el bug de Key49.

**Decisión de diseño acordada:** en emisión offline **el POS es la autoridad de la clave**. Key49 es transporte + firma + envío + autorización, y **no debe cambiar nunca** una clave ya impresa.

### 8.2 Comportamiento que tendrá Key49 (asumir esto)

Se implementará un **modo por tenant** para NEOGUAYAS / PAUTE:

| Situación | Comportamiento de Key49 |
|---|---|
| `access_key` válida (DV correcto y todos los componentes coinciden) | Se usa **tal cual**. Se firma y envía con esa clave. La respuesta `202` la devuelve idéntica |
| `access_key` inválida de cualquier forma | **`400 VALIDATION_ERROR`** con `details[].field = "access_key"` y `details[].code` = motivo. **Nunca** se emite con otra clave |
| `access_key` ausente | **`400`** (`access_key` pasa a ser obligatoria para este tenant) |
| Reenvío del mismo secuencial con **otra** clave | `409` — no se cambia la clave de un comprobante ya registrado |
| Reenvío con la **misma** clave | Idempotente: devuelve el mismo documento, sin duplicar |
| `tipoEmision` | Debe ser `1` (siempre normal, como acordamos) |
| `issue_date` | Ventana configurable: horas en operación normal, ampliable a **días** para fuerza mayor (rotura de fibra). Por defecto se rechazaba cualquier fecha distinta de hoy — **se corrige** |
| `GET /v1/invoices/{id}` | `access_key` = la clave efectivamente autorizada por el SRI |

Códigos de motivo que devolverá el `400` (para que puedan diferenciar y alertar):

`DV_INVALID` · `DATE_MISMATCH` · `DOCTYPE_MISMATCH` · `RUC_MISMATCH` · `ENV_MISMATCH` · `SERIES_MISMATCH` · `SEQUENCE_MISMATCH` · `EMISSION_TYPE_INVALID` · `MISSING_ACCESS_KEY`

> Con esto **desaparece la regeneración silenciosa**. La contrapartida es que un generador de claves defectuoso ya no pasa desapercibido: la factura queda pendiente y con alerta, en lugar de emitirse con otra clave. Por eso el punto 8.3.1 es obligatorio antes de activar el modo.

### 8.3 Cambios obligatorios en el POS

#### 8.3.1 Corregir el dígito verificador (`10 → 1`)

Es el único bloqueante real de su lado. Vectores para el test de regresión (todas son claves **válidas** que ya existen en producción):

| Clave | `11 − (suma mod 11)` | DV esperado |
|---|--:|--:|
| `0712202601099323083900120022020000000022953697416` | 6 | `6` |
| `0712202601099323083900120022020000000321332722619` | 9 | `9` |
| `0812202601099323083900120022020000001887202826211` | 10 | **`1`** |
| `0712202601099323083900120022020000000622258329111` | 10 | **`1`** |

**Guardia de runtime recomendada:** antes de imprimir, recalcular el DV de la clave recién generada y compararlo. Si no coincide, **imprimir igual** (la venta no se puede detener) pero emitir **log crítico + alerta**, porque esa factura va a quedar pendiente en Key49 hasta que se corrija. Nunca "arreglar" la clave después de imprimirla.

#### 8.3.2 Código numérico determinista

Hoy usan `random.randint(0, 99_999_999)`. Eso significa que **un reintento o una reimpresión genera otra clave**. Debe ser estable por comprobante:

```python
import hashlib

def codigo_numerico(estab: str, punto: str, secuencial: str) -> str:
    seed = f"{estab}|{punto}|{secuencial}"
    h = hashlib.sha256(seed.encode()).hexdigest()
    return f"{int(h[:12], 16) % 100_000_000:08d}"   # 8 dígitos, siempre el mismo
```

Key49 **no valida ni compara** el código numérico: pueden usar cualquier valor de 8 dígitos, incluido el que ya vienen usando. Lo único que importa es que sea **reproducible**.

#### 8.3.3 Persistir la clave junto a la venta

La clave debe guardarse en el registro local de la venta **en el mismo instante en que se imprime**. Los reintentos y la reimpresión reenvían **exactamente esa cadena**; nunca se recalcula. Si el registro local se corrompe y no hay clave, la factura no se puede reenviar: requiere intervención manual (ver 8.4).

#### 8.3.4 `X-Idempotency-Key` estable

Hoy es `dispatch-<id>-<epoch>`: cambia en cada intento y **anula la protección anti-duplicado**. Debe derivarse de la venta, no del momento del envío. Sugerencia:

```
X-Idempotency-Key: sale-<estab>-<punto>-<secuencial>
```

#### 8.3.5 Tratar el `400` como "no reintentar a ciegas"

Con el modo nuevo, un `400` significa que **esa clave nunca será aceptada**. La cola debe moverla a **dead-letter**, marcarla para revisión y **alertar**; reintentar en bucle solo llena los logs. Un `429` o un `5xx` sí se reintentan (backoff exponencial). Un `409` se resuelve consultando el documento devuelto, **sin re-clavar**.

#### 8.3.6 Configuración coherente con el tenant

La clave embebe RUC, ambiente, establecimiento, punto y secuencial. Cualquier diferencia con lo que se envía en el JSON produce `RUC_MISMATCH` / `ENV_MISMATCH` / `SERIES_MISMATCH` / `SEQUENCE_MISMATCH`:

- **Ambiente**: en producción el dígito 24 debe ser `2`. Si el POS está configurado en `1` (pruebas) y el tenant en producción, todas las facturas serán rechazadas.
- **RUC del emisor**: el de la empresa (`0993230839001`), no el del proveedor ni el de la estación.
- **Establecimiento / punto / secuencial**: exactamente los mismos que van en el request, con ceros a la izquierda.

#### 8.3.7 Red de seguridad (recomendada)

Aunque el POS no espere la respuesta para vender, **sí conviene comparar** la `access_key` que devuelve Key49 con la que se imprimió. Si difieren, alertar: después del fix de Key49 esa diferencia debe ser **siempre cero**. Es un detector temprano de bugs de generación.

### 8.4 Cola offline: qué monitorear

| Aspecto | Recomendación |
|---|---|
| Persistencia | Guardar el comprobante completo + clave en almacenamiento local durable antes de imprimir |
| Reintentos | Backoff exponencial con jitter; sin límite de intentos para `429`/`5xx`, pero **con alerta por antigüedad** |
| Alertas | Pendientes > 2 h → aviso; > 24 h → escalamiento; en fuerza mayor, revisión diaria |
| Dead-letter | `400` y claves no recuperables; nunca se reintentan solas |
| Reimpresión | Reimprime desde el registro local (misma clave), nunca desde un recálculo |
| Reporte diario | Conteo de pendientes, antigüedad máxima y motivos de dead-letter |
| Orden | Reenviar en orden de secuencial para facilitar la conciliación |

> La ventana de `issue_date` de Key49 cubrirá la fuerza mayor (días), pero **no es infinita**: el plazo tributario aplicable lo define el contador de la empresa. La cola debe vaciarse dentro de ese plazo.

### 8.5 Casos de prueba acordados (sandbox / tenant de pruebas)

| # | Caso | Resultado esperado en Key49 |
|---|---|---|
| 1 | Clave generada con DV correcto | `202` y `access_key` devuelta **idéntica**; documento con esa clave |
| 2 | Clave con DV incorrecto (regla `10 → 0`) | `400` `DV_INVALID`; **no** se crea documento |
| 3 | Clave de otro establecimiento/punto/secuencial | `400` `SERIES_MISMATCH` / `SEQUENCE_MISMATCH` |
| 4 | Clave con ambiente `1` y tenant en producción | `400` `ENV_MISMATCH` |
| 5 | Reenvío del mismo comprobante con la misma clave y otra idempotency key | Mismo documento, sin duplicado |
| 6 | Reenvío del mismo secuencial con **otra** clave | `409`, no se modifica la clave registrada |
| 7 | `issue_date` de ayer (sincronización diferida) | Aceptada dentro de la ventana; `202` |

### 8.6 Qué NO hacer

- ❌ No esperar la respuesta de Key49 para imprimir o cerrar la venta. El POS sigue siendo offline.
- ❌ No recalcular la clave en un reintento ni al reimprimir.
- ❌ No usar `random` para el código numérico.
- ❌ No reintentar en bucle un `400`: es terminal hasta corregir la causa.
- ❌ No cambiar la clave de una factura ya impresa, ni "re-emitirla" con otra.
- ❌ No validar localmente más de lo necesario (por ejemplo, aplicar módulo 11 al RUC o dígito verificador a documentos extranjeros). Key49 y el SRI rechazan menos de lo que uno supone; el exceso de validación genera falsos negativos.

### 8.7 Facturas históricas ya emitidas con otra clave

Hay **41.667** documentos emitidos con una clave distinta a la impresa (29.907 de NEOGUAYAS + 11.760 de PAUTE).

- **No re-emitir**: crearía comprobantes duplicados ante el SRI.
- El comprobante válido es el **XML/RIDE autorizado** que devuelve Key49; el ticket del POS quedó con otra clave. El impacto es operativo/de conciliación, no tributario.
- Para identificar los casos, comparen su clave impresa con `access_key` del `GET /v1/invoices/{id}`; Key49 puede entregarles el listado completo por rango de fechas y punto de emisión si lo necesitan.
- Si un cliente final requiere el soporte físico correcto, **reimprimir el RIDE desde Key49** (contiene la clave autorizada), no desde el POS.

### 8.8 Secuencia de trabajo

1. **Powerfin POS**: corregir DV (`10 → 1`), código numérico determinista, idempotency key estable y persistencia de la clave en la cola. Antes de activar el modo estricto de Key49.
2. **Key49 v0.32.2 (P0)**: guardar la `access_key` del request, modo `CLIENT` (rechazo con motivo, sin regeneración), reciclado que no re-clava, `<ambiente>` derivado de la clave.
3. **Key49 (P1)**: ventana de `issue_date` para sincronización diferida e idempotencia por clave/secuencial.
4. **Prueba conjunta**: casos 1, 2 y 5 de la tabla 8.5 contra producción con un secuencial de prueba, y luego una factura real por estación.
5. **Activación**: el modo estricto se activa **después** de que su generador esté corregido y probado; hasta entonces el tenant sigue en el modo actual (`SERVER`) para no detener la operación.

> ⚠️ **Aviso de cambio de comportamiento para su cola:** hoy un reenvío con clave inválida se emite igual (con clave regenerada). Con el modo estricto devolverá `400`. Ese cambio debe estar manejado en la cola **antes** de la activación.

---

## 9. Qué implementamos de nuestro lado (2026-12-08)

**Estado: corregido, desplegado en las dos estaciones y verificado en producción.**

> **Resultado**: activaron la validación y desde el **2026-12-08 10:41** la `access_key` que
devuelve el `202` es **idéntica** a la que enviamos, en **NEOGUAYAS NARANJAL** y en
**NEOGUAYAS PAUTE** (`access_key == key49_access_key`, 0 rechazos). Corte exacto observado:
`002-202-000000303` a las 10:37 todavía con clave reemplazada; `002-201-000000025` a las 10:41 ya
con la nuestra.

Esto es lo que garantizamos:

| Regla | Implementación |
|---|---|
| **Dígito verificador** | `11 - (suma mod 11)` con `11 → 0` y `10 → 1`. Verificado contra **las 296 claves** que ustedes emitieron para este RUC: 296/296 coinciden. |
| **Código numérico** | **Determinista**: `SHA-256("powerfin-pos/sri/codigo-numerico/v1\|estab\|punto\|secuencial")` → 8 dígitos. Se eliminó el `random`. El mismo comprobante genera **siempre** la misma clave (un reintento o una reimpresión no pueden cambiar la identidad del documento). El namespace es fijo: nunca cambiará. |
| **`issue_date`** | Se envía **la fecha embebida en la clave**, no "hoy". Un documento del 7 reenviado el 8 viaja con `issue_date = 2026-12-07` y su clave del 7 → no hay `DATE_MISMATCH`. |
| **Coherencia antes de enviar** | Corremos localmente las mismas validaciones que ustedes (`DV`, fecha, serie, secuencial, RUC, ambiente, tipo de emisión, tipo de comprobante) y dejamos el resultado en el log. Así un `SERIES_MISMATCH` se explica en nuestra casa antes de que se convierta en un rechazo. |
| **Nunca enviamos una clave inválida** | Si la clave falta o no pasa el módulo 11, se **regenera antes de enviar** y queda registrado en el log con severidad WARNING. Nunca se envía una clave que sepamos inválida. |
| **Clave registrada por ustedes** | Guardamos la que devuelven (`key49_access_key`) y la comparamos con la nuestra en cada respuesta. Después de su fix debe ser **siempre idéntica**; cualquier diferencia es un detector temprano de bug. |

### Ejemplo del mismo comprobante con la generación nueva

`002-202-000000032`, emisión **2026-12-07**, RUC `0993230839001`, ambiente `2`:

| | Clave |
|---|---|
| Generación anterior (random) | `071220260109932308390012002202000000032`**`69798666`**`1`**`4** |
| **Generación nueva (determinista)** | `071220260109932308390012002202000000032`**`08787236`**`1`**`1`** |

Si reenvían ese comprobante con la clave nueva, la respuesta `202` debe devolverla **idéntica**.

### Verificación en la prueba conjunta

1. Enviar una factura real con la clave nueva.
2. Confirmar que la respuesta `202` trae `access_key` **igual** a la enviada (hoy trae la suya).
3. Confirmar `GET /v1/invoices/{id}` → `access_key` = la misma.
4. Caso negativo: enviar una clave con el DV alterado y esperar `400 VALIDATION_ERROR` con
   `details[].field = "access_key"` y `code = "DV_INVALID"`.

Cuando esto pase en producción, del lado nuestro **la clave impresa en el ticket y la autorizada por el
SRI serán la misma cadena** — que es exactamente lo que necesitamos.
