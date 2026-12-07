# Migración de clientes y vehículos desde el ERP

> Ejecutada en **NEOGUAYAS NARANJAL** el **2026-12-06**: **17.001 personas** y **18.151 vehículos**.
> Script: `scripts/migrate_persons_vehicles.py`. Idempotente (se puede volver a correr).

---

## 1. Origen

Archivo del ERP: `clientes_neoguayas_naranjal_final.xlsx` (2 hojas).

| Hoja | Filas | Columnas |
|---|---:|---|
| `clientes` | 17.014 | `PERSON_ID`, `IDENTIFICACION`, `LEN`, `TIPO`, `NOMBRE`, `GENERO`, `FECHA_NACIMIENTO`, `ESTADO_CIVIL`, `DOMICILIO`, `TELEFONO`, `EMAIL` |
| `vehiculos` | 18.217 | `PLACA`, `CANTIDAD`, `IDENTIFICACION_PERSONA` |

La columna `CANTIDAD` sugiere que el ERP exportó placas repetidas y el archivo ya viene
deduplicado: la carga encontró **0 placas duplicadas**.

---

## 2. Mapeo

| Excel | → | Destino |
|---|---|---|
| `IDENTIFICACION` | → | `persons.id_number` |
| `LEN` (`CED` / `RUC`) | → | `persons.id_type` |
| `NOMBRE` | → | `persons.name` |
| `DOMICILIO` | → | `persons.address` |
| `TELEFONO` (`S/N` en el 100 %) | → | `NULL` |
| `EMAIL` (placeholder `sin-correo@powerfin.xyz` en el 100 %) | → | **`NULL`** |
| — | → | `persons.price_list_id = 1` (STANDARD), `is_active = true` |
| `PLACA` | → | `vehicles.plate` (mayúsculas, sin espacios — igual que el POS) |
| `IDENTIFICACION_PERSONA` | → | `vehicles.person_id` (resolviendo la persona) |
| — | → | `vehicles.billing_person_id = NULL`, `allow_container_sale = false` |
| `PERSON_ID`, `TIPO` (NAT/LEG), `GENERO`, `FECHA_NACIMIENTO`, `ESTADO_CIVIL`, `CANTIDAD` | → | **no se migran** (no hay columna destino) |

### Decisiones tomadas

1. **Email placeholder → `NULL`.** Ese campo viaja en la factura del SRI: 17.000 facturas con un
   correo falso es peor que sin correo. Idem el teléfono `S/N`.
2. **Una identificación duplicada → una persona.** `0992957166001` (TRANS LE&MAR) venía con dos
   `PERSON_ID` (116933 y 118981). Se migra **una** fila; los vehículos se cuelgan de ella porque
   la hoja de vehículos referencia la **identificación**, no el `PERSON_ID`.
   Reporte: `backups/personas_duplicadas_omitidas.csv`.
3. **Vehículos sin persona válida → se omiten.** 66 placas cuya identificación no existe en
   `clientes` (y ninguna pasa el validador: cédulas con dígito verificador malo, provincia `00`,
   largos de 7/8/9/11 dígitos). No se inventan personas. Reporte:
   `backups/vehiculos_sin_dueno.csv`.
4. **Idempotencia** por `(id_type, id_number)` y por `plate` (`ON CONFLICT DO NOTHING`), así una
   re-ejecución no duplica ni pisa datos editados a mano.

---

## 3. Resultado

| | |
|---|---:|
| Personas insertadas | **17.001** (12.177 `CED` + 4.824 `RUC`) |
| Vehículos insertados | **18.151** |
| Vehículos sin dueño (omitidos) | **66** |
| Personas con al menos un vehículo | 16.713 |
| Personas sin vehículo | 288 |
| Emails / teléfonos importados | 0 / 0 (por decisión) |

Comprobaciones: `persons`/`vehicles` estaban vacías antes (sin conflictos), todas las
identificaciones pasan `app/services/id_validation.py`, y ningún vehículo quedó huérfano en la BD.

---

## 4. Cómo volver a correrlo

```bash
cd pos_backend && source venv/bin/activate     # tiene openpyxl + psycopg2
cd ..

DATABASE_HOST=100.100.51.22 DATABASE_PORT=5432 DATABASE_NAME=powerfin_gas \
DATABASE_USER=postgres DATABASE_PASSWORD=... \
  python scripts/migrate_persons_vehicles.py --file /ruta/clientes.xlsx            # dry-run
# …y con --apply para escribir (una transacción; commit o rollback completo)
```

El dry-run imprime exactamente lo que insertaría y **hace rollback**: no escribe nada.

---

## 5. Consecuencias conocidas

1. **El POS pedirá "Datos faltantes" en cada venta.** `GET /api/pos/vehicles/lookup` devuelve
   `incomplete_fields` con `email` y `phone` cuando están vacíos
   (`app/api/vehicles.py:133-141`), y el `SaleWizard` muestra la pantalla *⚠️ Datos faltantes*
   antes de facturar. **No bloquea** (el botón "Continuar" funciona sin llenarlos y solo exige la
   identificación si faltara), pero es **un toque extra en cada despacho**.
   Si molesta: dejar de tratar `email`/`phone` como "faltantes" (solo `address` y la identificación
   deberían abrir ese paso) y mostrarlos como sugerencia opcional.
2. **Los 66 vehículos omitidos no se podrán despachar** hasta corregir su identificación en el ERP
   y volver a correr el script.
3. **Placas con formato raro** (49 con largos de 5/7/8/9, p. ej. `130OJE`, `AAY0Q38`): se migraron
   tal cual, pero un despachador que teclee la placa "correcta" no las encontrará. Es un dato de
   origen, no de la migración.
4. **Un cliente con 296 vehículos** (`1729802106` — CALLE CALLE CHRISTIAN FERNANDO): revisar si es
   un transportista real o un error del ERP.
5. **`GENERO` / `FECHA_NACIMIENTO` / `ESTADO_CIVIL` no se migraron** (no hay columnas). Si se
   necesitan, requieren migración de esquema.
