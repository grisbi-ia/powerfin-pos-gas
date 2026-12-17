# Actualizar una estación a una versión nueva

> Runbook para subir cambios a un servidor que **ya está en producción**.
> Se escribe **una vez por versión**: lo genérico va acá, lo específico de cada
> estación va en su ficha (`docs/estaciones/<est>/ESTACION.env`) y en su `BITACORA.md`.
>
> Última actualización: **2026-12-15** (v0.46.11)

---

## Estado de las estaciones

| Estación | Versión en ejecución | CLI `powerfin-gas` | Notas |
|---|---|---|---|
| **NEOGUAYAS NARANJAL** (`100.100.51.22`) | **`v0.46.11`** | `v0.46.8` | `app ALL=(ALL) NOPASSWD: ALL` · POS con `npm run dev` |
| **NEOGUAYAS PAUTE** (`100.97.47.123`) | **`v0.46.11`** | `v0.46.8` | `app ALL=(ALL) NOPASSWD: ALL` (desde **2026-12-15**) · Python **3.13** · POS con `npm run dev` |

> Ambas actualizadas a `v0.46.11` el **2026-12-15** (fix del ticket de cierre de turno).
> Desde esa fecha `sudo` **no** pide contraseña en ninguna de las dos ⇒ el deploy es automatizable
> con `estacion.sh` en las dos.

> La sección «PAUTE — ventana de actualización v0.40.10 → v0.46.x» que vivía acá **ya se ejecutó**
> (2026-12-08) y se reemplazó por *Lo aprendido actualizando PAUTE*, abajo. Si aparece una estación
> nueva, usar la **Plantilla para la próxima versión** del final.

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
| 3 | **¿`sudo` sin contraseña?** | `ssh app@<IP> 'sudo -n true'` — hoy ambas estaciones responden OK; si falla, crear `/etc/sudoers.d/powerfin` con `app ALL=(ALL:ALL) NOPASSWD: ALL` y validar con `sudo visudo -c` |
| 4 | Respaldo de la BD | en el servidor: `sudo powerfin-gas backup-db` |
| 4b | **Datos que bloquean la facturación** (`tax_type_id` = IVA 15 % y productos por contrato) | ver abajo |
| 5 | Subir al pre-deploy | `./scripts/estacion.sh <est> deploy [componentes] --host remote` (sirve igual en las dos estaciones) |
| 6 | Aplicar y reiniciar | el mismo comando hace `powerfin-gas deploy-<comp>` |
| 7 | Verificar | `powerfin-gas status` + una operación real (abajo) |
| 8 | Anotar en la bitácora de la estación | qué versión, qué se verificó, qué quedó pendiente |

**Ventana**: horario sin clientes. El backend se reinicia en **~1-3 s**; el bridge solo si se
desplegó Java, y al reiniciar pierde la conexión TCP con el Synergy (se reconecta solo en ~10-30 s).

---

## Datos que bloquean la facturación (Paso 4b — verificar SIEMPRE antes)

No son código: si están mal, el sistema guarda la venta pero **el SRI rechaza las facturas** o la
venta a crédito se bloquea.

```sql
-- 4b.1 Todos los combustibles deben estar en IVA 15 % (tax_type_id = 1).
--      Con IVA 0 % el payload sale incoherente (rate_code "0" con rate 15) y el
--      SRI rechaza TODAS las facturas. Pasó en Naranjal el 2026-12-07 (35 facturas).
SELECT p.product_id, p.code, p.tax_type_id, t.code AS impuesto, t.rate
FROM products p LEFT JOIN tax_types t USING (tax_type_id) ORDER BY p.product_id;

-- 4b.2 Todo contrato activo necesita sus productos asignados. Sin la fila, la venta
--      a crédito se bloquea con "El producto no está asignado al contrato de crédito".
SELECT c.contract_id, c.contract_code, c.contract_type, count(ccp.contract_product_id) AS productos
FROM credit_contracts c LEFT JOIN credit_contract_products ccp USING (contract_id)
WHERE c.is_active GROUP BY 1,2,3 ORDER BY 1;
```

**Cómo funciona el cupo** (para no inventar datos): `credit_contract_products.amount` es el cupo
**por producto**; `credit_contracts.cupo` es el **total**. La validación revisa primero el del
producto y después el total. Un contrato **puede tener un solo producto** (es válido); lo que **no**
puede es quedar con **cero** productos, porque entonces ninguna venta a crédito se autoriza. En PAUTE
la convención es que los `amount` **sumen** el cupo del contrato — es un reparto, no un techo genérico.

---

## Lo aprendido actualizando PAUTE (2026-12-08, `v0.40.10` → `v0.46.7`)

| Tema | Qué pasó | Cómo se resuelve |
|---|---|---|
| **Acceso SSH** | La llave de desarrollo no estaba autorizada (`Permission denied (publickey,password)`). | Cada estación tiene su llave desde 2026-12-16: `~/.ssh/NEOGUAYAS_PAUTE` (alias `neoguayas-paute` → `100.97.47.123`) y `~/.ssh/NEOGUAYAS_NARANJAL` (alias `neoguayas-naranjal` → `100.100.51.22`), ya declaradas en `~/.ssh/config`. Reinstalar pública: `ssh-copy-id -i ~/.ssh/NEOGUAYAS_PAUTE.pub app@100.97.47.123` (o la de Naranjal). Verificar con `ssh -o BatchMode=yes <alias> true`. |
| **`sudo`** | En 2026-12-08 existía pero **pedía contraseña** (Naranjal ya tenía `NOPASSWD: ALL`) y el deploy lo tenía que disparar el humano. | **Resuelto el 2026-12-15**: `/etc/sudoers.d/powerfin` con `app ALL=(ALL:ALL) NOPASSWD: ALL` (0440, `root:root`, validado con `sudo visudo -c`) y `sudo gpasswd -d app sudo`. Hoy PAUTE se despliega igual que Naranjal con `estacion.sh`. |
| **`psycopg2`** | Ya estaba (2.9.12). Es obligatorio: Alembic usa el driver sync. | `cmd_migrate_db` aborta con un mensaje claro si falta. |
| **Dependencias de Node** | `pos/package.json` y `admin/package.json` **no** cambiaron en el salto → no hizo falta `npm install`. | Siempre comparar con `git diff <tag-viejo>..<tag-nuevo> -- */package.json`. |
| **Variables de entorno** | `app/config.py` **no** cambió → ninguna variable nueva. | Comparar `config.py` antes de la ventana. |
| **⚠️ Backend caído tras migrar** | `deploy-backend` corre `alembic` **como root** → deja `__pycache__` de root; el `ExecStartPre` del unit borra `__pycache__` **como `app`** y falla ⇒ `status=1/FAILURE` y el servicio **no arranca**. Nos pasó con las migraciones ya aplicadas (estación a medias). | Arreglado en **v0.46.8**: `chown -R app:app` + limpieza de `__pycache__` después de migrar y después de cada `npm run build`. Reparación manual: `sudo chown -R app:app /opt/powerfin/pos/backend && sudo find … -name '__pycache__' -type d -prune -exec rm -rf {} + && sudo systemctl restart pos-backend`. |
| **Python 3.13** | PAUTE corre 3.13 (Naranjal y dev, 3.10). El código importa bien. | Tenerlo presente al probar dependencias nuevas. |
| **Formas de pago** | `CREDITPU`/`CREDITPR` estaban **inactivos**; con el POS nuevo eso **bloquea la venta a crédito**. | Activar **después** del deploy (si se activan antes, el POS viejo graba el crédito como TARJETA). |
| **Código SRI de la tarjeta** | `CAJ000003` tenía `sri_code = 20` (transferencia) en PAUTE; debía ser **`19`**. | `UPDATE payment_methods SET sri_code='19' WHERE code='CAJ000003';` (afecta solo facturas nuevas). |
| **Frontends como servicio** | PAUTE sirve POS/Admin con `npm run dev` (5173/5174), **nginx inactivo**. | El `npm run build` del deploy es inocuo; el restart es de segundos. |
| **API de Key49** | La validación de clave del cliente se activó el 2026-12-08 10:41. | Verificar con una venta real: la `202` debe devolver **la misma** `access_key` que enviamos. |

---

## Verificación después de cada ventana

```bash
# 1) servicios y health
powerfin-gas status
curl -s http://127.0.0.1:8080/health ; curl -s http://127.0.0.1:8090/health

# 2) esquema al día (ajustar la revisión esperada al tag)
cd /opt/powerfin/pos/backend && venv/bin/alembic current
SELECT character_maximum_length FROM information_schema.columns
 WHERE table_name='persons' AND column_name='id_number';            -- 20
SELECT column_name FROM information_schema.columns
 WHERE table_name='payment_methods'
   AND column_name IN ('is_counter_payment','credit_contract_type'); -- 2 filas

# 3) arranque limpio + loops de fondo (desde v0.46.7)
journalctl -u pos-backend --since "-10min" | grep -cE "Traceback|ERROR"
journalctl -u pos-backend --since "-10min" | grep -E "pos.cleanup|pos.sri_sync|pos.key49"

# 4) archivos que no sean de app (deben ser 0 en los 4 directorios)
for d in backend pos admin fusion-bridge; do
  printf "%-15s " $d; find /opt/powerfin/pos/$d ! -user app | wc -l; done

# 5) una operación real: venta → ticket → factura (sri_status NOTIFIED/AUTHORIZED)
#    y, desde v0.46.6, access_key == key49_access_key
```

---

## Rollback

```bash
# En desarrollo: pararse en el tag bueno y volver a subir ese componente
git checkout <tag-anterior>
./scripts/estacion.sh <est> deploy backend --host remote --yes   # <est> = naranjal | paute
# En el servidor, si la migración hay que deshacerla:
cd /opt/powerfin/pos/backend && sudo venv/bin/alembic downgrade <revision-anterior>
```

Las migraciones de este proyecto son aditivas (ampliar `varchar`, agregar columnas), así que el
`downgrade` es seguro. `/opt/powerfin/pos` **no** es un repo git: no existe `git checkout` en el servidor.

---

## Plantilla para la próxima versión

```markdown
## vX.Y.Z — qué recibe <estación>

| Cambio | Componente | ¿Migración? | ¿Java? | Riesgo |
|---|---|---|---|---|

### Prerrequisitos
- [ ] SSH con llave (`BatchMode=yes`, usando la llave `NEOGUAYAS_*` de la estación) y `sudo -n` (o el humano presente)
- [ ] `psycopg2` en el venv · `package.json` y `config.py` sin cambios (o pasos extra)
- [ ] Datos del Paso 4b verificados

### Pasos
1. [ ] `sudo powerfin-gas backup-db`
2. [ ] subir al pre-deploy (solo si no se hizo antes)
3. [ ] `sudo powerfin-gas deploy-all` (backend → bridge → frontend → admin)
4. [ ] pasos de datos posteriores al deploy (p. ej. activar formas de pago)

### Verificación
- [ ] la de «Verificación después de cada ventana»

### Rollback
- [ ] volver a <tag-anterior> y `alembic downgrade` si tocó esquema
```
