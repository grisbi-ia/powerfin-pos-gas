# Actualizar una estación a una versión nueva

> Runbook para subir cambios a un servidor que **ya está en producción**.
> Se escribe **una vez por versión**: lo genérico va acá, lo específico de cada
> estación va en su ficha (`docs/estaciones/<est>/ESTACION.env`) y en su `BITACORA.md`.
>
> Última actualización: **2026-12-01** (v0.42.0)

---

## Regla que evita sorpresas

| Componente | Se compila… | Por eso… |
|---|---|---|
| Backend (Python) | nada | se copia y se reinicia |
| Frontend / Admin | **en el servidor** (`npm run build`) | los `node_modules` viven allá |
| FusionBridge (Java) | **en desarrollo** (JDK 21) | el servidor no tiene JDK ni Maven |

Si el commit no tocó `fusion-bridge/src`, **no se recompila ni se reinicia el bridge**.
Si no hay archivos nuevos en `pos_backend/alembic/versions/`, **no hay migración de esquema**.

Ambas cosas se verifican en un comando:

```bash
git diff --stat <tag-viejo>..<tag-nuevo> -- pos_backend/app pos_backend/alembic pos/src admin/src fusion-bridge/src
```

---

## Checklist genérico (sirve para cualquier versión)

| # | Paso | Comando |
|---|---|---|
| 0 | Tests en verde **antes** de etiquetar | `cd pos_backend && pytest` · `cd pos && npm run test && npm run check` |
| 1 | Leer qué cambia y si toca esquema o Java | el `git diff --stat` de arriba |
| 2 | Conectividad al servidor | `ssh -o BatchMode=yes app@<IP> 'hostname'` |
| 3 | Respaldo de la BD | en el servidor: `sudo powerfin-gas backup-db` |
| 4 | Subir al pre-deploy | `./scripts/estacion.sh <est> deploy [componentes]` |
| 5 | Aplicar y reiniciar | el mismo comando hace `powerfin-gas deploy-<comp>` |
| 6 | Verificar | `powerfin-gas status` + una operación real (ver abajo) |
| 7 | Anotar en la bitácora de la estación | qué versión, qué se verificó, qué quedó pendiente |

**Ventana**: hacerlo fuera de horario de operación. El backend se reinicia unos segundos; el
bridge solo si se desplegó Java, y al reiniciar pierde la conexión TCP con el Synergy (se
reconecta solo en ~10 s).

---

# PAUTE — pendientes para la próxima ventana

> **Estado actual**: PAUTE corre ≈ `v0.40.10`. Lo que falta para ponerse al día es **solo backend**:
> no hay migraciones nuevas, no hay cambios de Java y el Admin no cambió.

## Cambios que recibe PAUTE (`v0.40.10` → `v0.42.0`)

| Cambio | Riesgo si se despliega sin preparar |
|---|---|
| **DATAGO parametrizado** (`datago_*` en `system_config` + `X-API-Key`) | **ALTO**: sin las filas, la consulta de identidad queda **deshabilitada** (el POS pide los datos a mano). No rompe la venta, pero se pierde el autocompletado. |
| Lookup de personas: `ON CONFLICT` por columnas | ninguno (funciona con el nombre de restricción que tiene PAUTE) |
| **Decimales negativos → número** (resumen de turno y `running_balance`) | **Bajo**, pero es el que más se nota: sin él, PAUTE seguirá mostrando la pantalla rota en turnos con saldo negativo o cero (`-0.0` llegaba como string). Verificar después del deploy con un turno de saldo negativo. |
| `types.ts` (`external_lookup_disabled`) | ninguno: es solo un tipo de TypeScript |

## Paso 0 — acceso desde la máquina de desarrollo (bloqueante)

Hoy PAUTE **no acepta la llave** de la máquina de desarrollo (solo contraseña):

```bash
ssh -o BatchMode=yes app@100.97.47.123 'hostname'     # → Permission denied (publickey,password)
```

Sin esto, `deploy-to-server.sh` (usa `rsync`/`scp` con llave) no sirve. Arreglarlo una vez:

```bash
ssh-copy-id -i ~/.ssh/id_ed25519.pub app@100.97.47.123   # pide la contraseña de `app`
ssh -o BatchMode=yes app@100.97.47.123 'hostname'        # debe responder el hostname
```

## Paso 1 — confirmar que la API key de DATAGO funciona desde PAUTE

Se prueba **antes** de tocar el código. Desde el servidor de PAUTE:

```bash
curl -s -m 10 -H "X-API-Key: $DATAGO_API_KEY" \
  "http://131.161.221.131:2356/v1/info/BASIC/sri/1790010937001" | head -c 200
```

| Respuesta | Significado |
|---|---|
| `"successful":true` | listo, seguir |
| `401 Unauthorized` | la key no sirve → pedir/rotar antes de desplegar |
| timeout | PAUTE no tiene salida a `131.161.221.131:2356` → revisar red/firewall del servidor |

## Paso 2 — insertar las filas de configuración

> El código **viejo** de PAUTE ignora estas filas, así que insertarlas primero no rompe nada.
> El código **nuevo**, en cambio, sin ellas deja la consulta deshabilitada. Por eso el orden es
> siempre: config primero, deploy después.

```sql
INSERT INTO system_config (key, value, description) VALUES
  ('datago_enabled',          'true',                        'Consulta de identidad (DATAGO) habilitada'),
  ('datago_api_key',          'dgo_...',                     'API key de DATAGO (header X-API-Key)'),
  ('datago_base_url',         'http://131.161.221.131:2356', 'URL base de DATAGO'),
  ('datago_endpoint_profile', 'BASIC',                       'Perfil del reporte: BASIC | ALL'),
  ('datago_timeout_seconds',  '5',                           'Timeout HTTP de la consulta de identidad')
ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value;

SELECT key, left(value, 10) FROM system_config WHERE key LIKE 'datago%' ORDER BY key;
```

## Paso 3 — respaldo de la base

```bash
sudo powerfin-gas backup-db
```

## Paso 4 — desplegar (solo backend)

```bash
# en desarrollo
./scripts/estacion.sh paute deploy backend
```

Equivalente manual, si preferís la vía anterior:

```bash
./scripts/deploy-to-server.sh backend
ssh app@100.97.47.123 'sudo powerfin-gas deploy-backend'
```

> El frontend del POS **no es necesario** (solo cambió un tipo). Si se despliega igual, el servidor
> lo recompila: ~1 min y un reinicio corto de `pos-frontend`.

## Paso 5 — verificar

```bash
# en el servidor
powerfin-gas status                                   # 4 servicios 🟢 + health checks
sudo journalctl -u pos-backend --since "-10 min" | grep -icE "traceback|ProgrammingError"

# desde el POS (o curl con token)
#  · cédula YA registrada  → "source":"database"       (no llama al API)
#  · cédula NUEVA          → "source":"identity_api"   (trae nombre/dirección de DATAGO)
#  · cédula inexistente    → 422 "no existe en el registro"
```

Y una operación real: **una venta completa** (autorizar → despachar → cobrar) — es lo único que
prueba el flujo que factura.

## Paso 6 — rollback

```bash
git checkout v0.40.10
./scripts/deploy-to-server.sh backend
ssh app@100.97.47.123 'sudo powerfin-gas deploy-backend'
```

Las filas `datago_*` **pueden quedarse**: el código viejo las ignora. No hay que borrar nada.

---

## Pendientes de PAUTE que **no** bloquean esta actualización

| Tema | Por qué importa | Qué hacer |
|---|---|---|
| **CORS del bridge** | Hoy funciona porque el POS se abre en `http://192.168.1.10:5173`, origen que está en la lista hardcodeada. El día que se sirva por **HTTPS/dominio** aparece el mismo *“Authorization failed”* que tuvo Naranjal. | Agregar `Environment="QUARKUS_HTTP_CORS_ORIGINS=..."` al unit de `fusion-bridge` (ver `INSTALL.md` §7.4) y reiniciar el bridge. |
| **Ficha incompleta** | `docs/estaciones/neoguayas-paute/ESTACION.env` tiene `NGINX_MANAGED=false`, `SUPPORT_IPS` vacío y `SYS_CONFIG` vacío. | Relevar el vhost real y las IPs de soporte, completar la ficha y correr `./scripts/estacion.sh paute check`. Recién entonces `estacion.sh paute nginx` / `db` son seguros. |
| **`pgcrypto`** | Ya instalado (`1.3`). | Nada. |

---

## Plantilla para la próxima versión

```markdown
## vX.Y.Z — qué recibe <estación>

| Cambio | Componente | ¿Migración? | ¿Java? | Riesgo |
|---|---|---|---|---|

### Prerrequisitos
- [ ] ...

### Pasos
1. [ ] ...

### Verificación
- [ ] ...

### Rollback
- [ ] volver a <tag-anterior>
```
