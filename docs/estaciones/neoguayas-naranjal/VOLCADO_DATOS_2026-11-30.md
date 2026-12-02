# Volcado de datos — NEOGUAYAS NARANJAL

**Snapshot inmutable del estado inicial** (2026-11-30) · base `powerfin_gas` · solo lectura.
> No se actualiza: si la base cambia, se genera otro archivo con la nueva fecha.

> Los hashes de PIN se muestran truncados. No incluye despachos, turnos ni clientes (no hay).

## `company_info` — 1 fila(s)

| company_id | ruc | name | commercial_name | address | city | province | country | phone | email | fiscal_regime | sri_environment | emission_type | is_active |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 0993230839001 | NEOGUAYAS SA | NEOGUAYAS | NARANJAL | NARANJAL | GUAYAS | ECUADOR | 0984892781 | dmarin@efc-consultores.com.ec | OBLIGADO A LLEVAR CONTABILIDAD | 1 | 1 | True |

## `system_config` — 13 fila(s)

| key | value |
|---|---|
| accounting_branch_code | 001 |
| cash_printer_port | 9100 |
| default_currency | USD |
| fusion_bridge_url | http://127.0.0.1:8090 |
| invoice_footer_message | Gracias por su compra |
| key49_base_url | https://key49.apx5.com/v1 |
| key49_enabled | false |
| max_cash_in_hand | 300 |
| powerfin_system_provider_ruc | 0190411826001 |
| printer_policy | ASK |
| sri_monitor_enabled | false |
| sri_retry_enabled | false |
| sri_sync_enabled | false |

## `roles` — 3 fila(s)

| role_id | code | name |
|---|---|---|
| 1 | ADMIN | Administrador |
| 2 | SUPERVISOR | Supervisor |
| 3 | DISPATCHER | Despachador |

## `users` — 3 fila(s)

| user_id | username | name | role_id | accounting_cash_code | pin | is_active |
|---|---|---|---|---|---|---|
| 1 | admin | Administrador | 1 | CAJA-001 | $2b$12$…(hash) | True |
| 2 | desp1 | Despachador 1 | 3 | CAJA-N01 | $2b$12$…(hash) | True |
| 3 | desp2 | Despachador 2 | 3 | CAJA-N02 | $2b$12$…(hash) | True |

## `dispatch_types` — 4 fila(s)

| dispatch_type_id | code | name | requires_customer | affects_cash |
|---|---|---|---|---|
| 1 | SALE | Venta Normal | True | True |
| 2 | CREDIT | Venta a Crédito | True | False |
| 3 | CALIBRATION | Calibración | False | False |
| 4 | TEST | Prueba | False | False |

## `tax_types` — 3 fila(s)

| tax_type_id | code | name | rate |
|---|---|---|---|
| 1 | IVA_15 | IVA 15% | 0.1500 |
| 2 | IVA_0 | IVA 0% | 0.0000 |
| 3 | ICE | ICE | 0.0000 |

## `product_categories` — 4 fila(s)

| category_id | code | name | is_fuel |
|---|---|---|---|
| 1 | FUEL | Combustibles | True |
| 2 | OIL | Aceites y Lubricantes | False |
| 3 | ADDITIVE | Aditivos | False |
| 4 | AMBIENTAL | Ambientales | False |

## `products` — 3 fila(s)

| product_id | code | name | category_id | unit | base_price | tax_type_id | is_active |
|---|---|---|---|---|---|---|---|
| 1 | DIESEL | Diesel | 1 | GAL | 3.0630 | 2 | True |
| 2 | SUPER | Gasolina Super | 1 | GAL | 5.4890 | 2 | True |
| 3 | ECO_PAIS | Eco País (Extra-Eco) | 1 | GAL | 3.1240 | 2 | True |

## `grades` — 3 fila(s)

| grade_id | code | name | product_id |
|---|---|---|---|
| 1 | DIESEL | Diesel | 1 |
| 2 | SUPER | Gasolina Super | 2 |
| 3 | ECO_PAIS | Eco País | 3 |

## `price_lists` — 4 fila(s)

| price_list_id | code | name | is_default |
|---|---|---|---|
| 1 | STANDARD | Precio Normal | True |
| 2 | VIP | Cliente VIP | False |
| 3 | EMPLOYEE | Empleados | False |
| 4 | FAMILY | Familia | False |

## `price_list_items` — 3 fila(s)

| price_list_id | product_id | unit_price |
|---|---|---|
| 1 | 1 | 3.0630 |
| 1 | 2 | 5.4890 |
| 1 | 3 | 3.1240 |

## `payment_methods` — 3 fila(s)

| payment_method_id | code | name | sri_code | requires_reference |
|---|---|---|---|---|
| 1 | EFECTIVO | EFECTIVO | 01 | False |
| 2 | TARJETA | TARJETA CREDITO/DEBITO | 19 | True |
| 3 | CREDITO | CREDITO DIRECTO | 20 | False |

## `emission_points` — 1 fila(s)

| emission_point_id | establishment | emission_point | current_sequential | sequential_start | doc_type | authorization_number |
|---|---|---|---|---|---|---|
| 1 | 001 | 001 | 1 | 1 | FACTURA | PENDIENTE |

## `dispensers` — 3 fila(s)

| dispenser_id | code | name | printer_ip | printer_port | sort_order | emission_point_id |
|---|---|---|---|---|---|---|
| 1 | SURT-01 | 1 Diésel | *null* | 9100 | 1 | 1 |
| 2 | SURT-02 | 2 Súper / Eco | *null* | 9100 | 2 | 1 |
| 3 | SURT-03 | 3 Eco / Diésel | *null* | 9100 | 3 | 1 |

## `hoses` — 10 fila(s)

| hose_id | surtidor | side | fusion_pump_id | fusion_hose_id | grade_id |
|---|---|---|---|---|---|
| 1 | SURT-01 | A | 1 | 1 | DIESEL |
| 2 | SURT-01 | B | 2 | 1 | DIESEL |
| 3 | SURT-02 | A | 3 | 1 | SUPER |
| 4 | SURT-02 | A | 3 | 2 | ECO_PAIS |
| 5 | SURT-02 | B | 4 | 1 | SUPER |
| 6 | SURT-02 | B | 4 | 2 | ECO_PAIS |
| 7 | SURT-03 | A | 5 | 1 | ECO_PAIS |
| 8 | SURT-03 | A | 5 | 2 | DIESEL |
| 9 | SURT-03 | B | 6 | 1 | ECO_PAIS |
| 10 | SURT-03 | B | 6 | 2 | DIESEL |
