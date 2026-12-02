# API de Consulta de Personas — Sercobaco / SRI

## Propósito

Servicio externo de consulta de datos de personas naturales (cédula) y jurídicas (RUC)
para el registro automático de clientes en el POS Backend. Evita la digitación manual
de nombres, direcciones y otros datos.

---

## Endpoints

> **Autenticación vigente: `X-API-Key`** (ver «Autenticación» más abajo). Los ejemplos de esta
> sección muestran la forma histórica con `Authorization: Bearer {token}`; el cuerpo de respuesta
> es el mismo con ambos métodos.

### 1. Consulta por Cédula (Sercobaco)

```
GET http://131.161.221.131:2356/v1/info/ALL/sercobaco/{cedula}
Authorization: Bearer {token}
```

**Ejemplo:** `GET /v1/info/ALL/sercobaco/1103875439`

**Respuesta (campos relevantes):**

```json
{
  "httpStatus": "OK",
  "successful": true,
  "personId": "1103875439",
  "brokerId": "sercobaco",
  "data": {
    "d_datos": {
      "d_cedula": "1103875439",
      "d_nombre": "VALAREZO OREJUELA PATRICIO DANIEL",
      "d_fecnac": "31/1/1981",
      "d_sexo": "MASCULINO",
      "d_domicilio": "LOJA/LOJA/VALLE",
      "d_estadocivil": "CASADO-A",
      "d_profesion": "ESTUDIANTE",
      "d_nacionalidad": "ECUATORIANA"
    },
    "d_emails": [
      {
        "email": "patriciovalarezo@gmail.com||andreinachaguayczs5@gmail.com"
      }
    ],
    "d_telefonos": [
      {
        "telefono": "0993832368||072587794"
      }
    ]
  }
}
```

**Mapeo a campos del POS:**

| Campo API | Campo POS | Extractor |
|---|---|---|
| `data.d_datos.d_nombre` | `name` | directo |
| `data.d_datos.d_cedula` | `id_number` | directo |
| `data.d_datos.d_domicilio` | `address` | directo |
| `data.d_emails[0].email` | `email` | split por `\|\|`, tomar el primero |
| `data.d_telefonos[0].telefono` | `phone` | split por `\|\|`, tomar el primero |
| `id_type` siempre | `"CED"` | — |

### 2. Consulta por RUC (SRI)

```
GET http://131.161.221.131:2356/v1/info/ALL/sri/{ruc}
Authorization: Bearer {token}
```

**Ejemplo:** `GET /v1/info/ALL/sri/0190411826001`

**Respuesta (campos relevantes):**

```json
{
  "httpStatus": "OK",
  "successful": true,
  "personId": "0190411826001",
  "brokerId": "sri",
  "data": {
    "ruc": "0190411826001",
    "contribuyente": {
      "numeroRuc": "0190411826001",
      "razonSocial": "INGENIERIA DE SISTEMAS GRISBI CIA. LTDA.",
      "estadoContribuyenteRuc": "ACTIVO",
      "tipoContribuyente": "SOCIEDAD",
      "regimen": "GENERAL",
      "obligadoLlevarContabilidad": "SI",
      "agenteRetencion": "SI",
      "contribuyenteEspecial": "NO"
    },
    "establecimientos": [
      {
        "nombreFantasiaComercial": null,
        "tipoEstablecimiento": "MAT",
        "direccionCompleta": "AZUAY / CUENCA / TOTORACOCHA / GUAGRAHUMA 20 Y AV. GUAPONDELIG",
        "estado": "ABIERTO",
        "numeroEstablecimiento": "001",
        "matriz": "SI"
      }
    ]
  }
}
```

**Mapeo a campos del POS:**

| Campo API | Campo POS |
|---|---|
| `data.contribuyente.razonSocial` | `name` |
| `data.contribuyente.numeroRuc` | `id_number` |
| `data.establecimientos[0].direccionCompleta` | `address` |
| `data.contribuyente.tipoContribuyente` | (no se almacena) |
| `id_type` siempre | `"RUC"` |

---

## Documentos del exterior: PAS y EXT no se consultan

Este servicio solo conoce **cédulas** (Sercobaco) y **RUC** (SRI). El POS acepta dos
tipos más que **nunca** llegan acá:

| `persons.id_type` | Qué es | ¿Se consulta? | SRI / Key49 |
|---|---|---|---|
| `PAS` | Pasaporte | **No** | `06` |
| `EXT` | Cualquier otro documento del exterior (DNI de Perú/RENIEC, CPF de Brasil, RUC extranjero) | **No** | `08` (identificación del exterior) |

Cuando llega un `PAS`/`EXT`, `GET /api/pos/persons/lookup` responde
`found: false` + `external_lookup_skipped: true` con un aviso, **sin hacer ninguna
petición**. No es una caída del proveedor ni un “no existe en el registro”: es que no
hay nada que consultar, y el despachador captura nombre, dirección, correo y teléfono a
mano.

Regla de validación (confirmada por Key49 ≥ 0.32.0): el SRI **no valida el contenido**
de estos documentos, solo la longitud — `PAS` 3-20 caracteres, `EXT` 1-20, alfanuméricos.
No inventar dígitos verificadores: genera falsos negativos.

---

## Reglas de extracción

| Campo | Regla |
|---|---|
| **Nombre** | CED: `d_datos.d_nombre`. RUC: `contribuyente.razonSocial` |
| **Dirección** | CED: `d_datos.d_domicilio`. RUC: primer establecimiento (`establecimientos[0].direccionCompleta`) |
| **Email** | CED: `d_emails[0].email`, split por `\|\|`, tomar el primero. RUC: no disponible |
| **Teléfono** | CED: `d_telefonos[0].telefono`, split por `\|\|`, tomar el primero. RUC: no disponible |

---

## Autenticación (desde 2026-12-01)

DATAGO migró de **Bearer JWT a API key**. El endpoint y el header cambiaron:

```bash
# RUC
curl -H "X-API-Key: $DATAGO_API_KEY" \
  "http://131.161.221.131:2356/v1/info/BASIC/sri/1790010937001"

# Cédula
curl -H "X-API-Key: $DATAGO_API_KEY" \
  "http://131.161.221.131:2356/v1/info/BASIC/sercobaco/1103875439"
```

| | Antes (obsoleto) | Ahora |
|---|---|---|
| Header | `Authorization: Bearer <JWT>` | **`X-API-Key: dgo_…`** |
| Perfil | `ALL` | **`BASIC`** (configurable: `ALL` sigue existiendo) |
| Forma | `/v1/info/ALL/{broker}/{id}` | `/v1/info/{perfil}/{broker}/{id}` |
| Vigencia | JWT con `exp` (2027-06-02) | la key no expira sola: se revoca en el panel del proveedor |

> El JWT viejo quedó **revocado**: con él la API responde `401 Unauthorized`. Cualquier copia
> del token en git, docs o `__pycache__` está muerta — no sirve para consultar nada.
> El perfil `BASIC` devuelve **todas** las secciones que usa el POS (`d_datos`, `d_emails`,
> `d_telefonos`, `contribuyente`, `establecimientos`), así que no hubo que tocar el parser.

## Configuración (nunca en el código)

Todo se lee de la tabla **`system_config`** en cada consulta (mismo patrón que Key49):

| Key | Ejemplo | Obligatoria | Qué hace |
|---|---|---|---|
| `datago_enabled` | `true` / `false` | **sí** | interruptor maestro. En `false` **no se hace ninguna petición HTTP**: ni timeout, ni consulta facturada |
| `datago_api_key` | `dgo_…` | **sí** (si está habilitado) | secreto enviado en `X-API-Key` |
| `datago_base_url` | `http://131.161.221.131:2356` | no | default si falta |
| `datago_endpoint_profile` | `BASIC` (default) / `ALL` | no | perfil del reporte en la ruta |
| `datago_timeout_seconds` | `5` | no | timeout HTTP |

```sql
INSERT INTO system_config (key, value, description) VALUES
  ('datago_enabled',          'true',                          'Consulta de identidad (DATAGO) habilitada'),
  ('datago_api_key',          'dgo_...',                       'API key de DATAGO (X-API-Key)'),
  ('datago_base_url',         'http://131.161.221.131:2356',   'URL base DATAGO'),
  ('datago_endpoint_profile', 'BASIC',                         'Perfil del reporte: BASIC | ALL'),
  ('datago_timeout_seconds',  '5',                             'Timeout HTTP de la consulta')
ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value;
```

### Comportamiento según el estado

| Estado | Qué pasa |
|---|---|
| `datago_enabled=false` o **falta la fila** | `IdentityDisabledError`. **Cero** peticiones. El POS pasa a registro manual con el aviso *“Consulta automática de identidad deshabilitada en esta estación”* |
| Habilitado pero **sin `datago_api_key`** | `IdentityProviderError` explícito (“falta `datago_api_key` en system_config”). No hay valor por defecto en el código |
| Provider devuelve **401/403** | `IdentityProviderError` → *“DATAGO rechazó la credencial (HTTP 401). Revisar 'datago_api_key'”*. **Nunca** se interpreta como “no existe” |
| Provider devuelve **404** o `"no encontrado"` | `IdentityNotFoundError` → 422 en el POS: hay que volver a pedir la identificación (Key49 la rechazaría) |
| Provider caído / timeout | `IdentityProviderError` → el POS permite registro manual **con aviso visible** |

> **La consulta corre por estación.** Cada base tiene sus propias filas en `system_config`, así que
> una sucursal puede estar habilitada y otra no sin tocar código.

## Tiempos de respuesta

| Endpoint | Tiempo |
|---|---|
| Sercobaco (cédula) | ~565ms (cache) |
| SRI (RUC) | ~2800ms (consulta en vivo) |

---

## Pruebas realizadas

| Fecha | Tipo | ID | Resultado |
|---|---|---|---|
| 2026-06-02 | CED | 1103875439 | ✅ OK — VALAREZO OREJUELA PATRICIO DANIEL |
| 2026-06-02 | RUC | 0190411826001 | ✅ OK — INGENIERIA DE SISTEMAS GRISBI CIA. LTDA. |
| 2026-12-01 | CED/RUC | perfil BASIC + `X-API-Key` | ✅ OK — mismo payload, verificado antes de parametrizar |

---

## Fecha: 2026-06-02 | Versión: 1.0
