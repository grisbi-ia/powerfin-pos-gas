# Estaciones — datos por empresa / sucursal

Fichas operativas de cada gasolinera donde corre (o se está instalando) Powerfin POS-GAS.

> **Esto NO es documentación del producto.** Los documentos de `docs/` (FUSION_PROTOCOL.md,
> POS_BACKEND.md, DEPLOY.md, …) describen **cómo funciona el sistema**. Esta carpeta describe
> **cómo está montado cada cliente**: sus IPs, sus equipos, su topología física, sus accesos.
>
> Si hay conflicto entre una ficha de acá y un doc del producto, **manda la ficha** — los docs
> del producto se escribieron con la primera estación (PAUTE) y contienen datos que ya cambiaron.

---

## Convención

| Elemento | Regla |
|---|---|
| Carpeta | `<empresa>-<sucursal>` en minúsculas con guion (ej. `neoguayas-paute`) |
| Ficha | Un archivo por tema, no un archivo gigante |
| Fechas | Todas las afirmaciones técnicas llevan **fecha de verificación** (`Verificado: AAAA-MM-DD`) |
| Origen del dato | Indicar si es **medido** (escaneo, protocolo, consulta a BD) o **declarado** (manual, GUI, dicho por el instalador) |
| Secretos | Solo en `CREDENCIALES.md` — **nunca versionado** (ver abajo) |

## Archivos de cada estación

| Archivo | Qué contiene |
|---|---|
| `FICHA.md` | Resumen: razón social, estado, versiones, URLs, contactos, volumen operado |
| `BITACORA.md` | Registro cronológico de lo ejecutado en campo (lo más reciente arriba) |
| `RED_Y_ACCESOS.md` | Segmentos, IPs, Tailscale, cómo conectarse, puertos abiertos |
| `EQUIPOS.md` | Inventario físico: Synergy, servidor, impresoras, cámaras, PCs |
| `TOPOLOGIA_DISPENSADORES.md` | Mapeo real armario/lado/pistola → `fusion_pump_id`/`fusion_hose_id`/grado |
| `BITACORA.md` | Bitácora de campo: qué se hizo cada día, cómo se verificó y qué quedó pendiente |
| `PUESTA_EN_MARCHA.md` | Checklist de instalación (solo mientras la estación no está en producción) |
| `CREDENCIALES.md` | **NO versionado** — contraseñas, API keys, IDs de túnel |
| `CREDENCIALES.example.md` | Sí versionado — la plantilla, con placeholders |

## Secretos

`CREDENCIALES.md` está en `.gitignore` (`docs/estaciones/*/CREDENCIALES.md`). **Nunca** se
commitea. Si se rota una credencial, se actualiza en el origen (BD, `system_config`, túnel) **y**
en ese archivo.

> ⚠️ Deuda conocida: `docs/DB_ACCESS.md` **sí está versionado y contiene la contraseña de
> producción**. Debería migrarse a este esquema y rotarse. Pendiente de decisión.

## Agregar una sucursal nueva

```bash
cp -r docs/estaciones/_PLANTILLA docs/estaciones/<empresa>-<sucursal>
# completar los TODO con datos medidos, no con los de otra sucursal
```

---

## Índice

| Estación | Red | Synergy | Estado | Carpeta |
|---|---|---|---|---|
| **NEOGUAYAS PAUTE** | `192.168.1.0/24` | `192.168.1.20` | 🟢 En producción (desde v0.32.0) | [neoguayas-paute](neoguayas-paute/FICHA.md) |
| **NEOGUAYAS NARANJAL** | **`192.168.0.0/24`** (LAN definitiva, 2026-11-26; la Cudy `192.168.10.0/24` fue temporal) | **`192.168.0.20`** (reservada en DHCP) | 🟡 En instalación — red, protocolo y **3 de 3 armarios en `IDLE`** (6 pumps / 10 pistolas); faltan BD, servidor e impresoras | [neoguayas-naranjal](neoguayas-naranjal/FICHA.md) |

## Regla de oro

**Los datos de una sucursal no se copian a otra.** Verificado en Naranjal: los grados de las
pistolas de gasolina están invertidos respecto a Paute, hay pistolas de diésel donde Paute tiene
gasolina, y la cantidad de pumps es distinta (6 vs 8). Cada `hoses` sale del `RES_FCRT_PUMPS_CONFIG`
de **su** consola.

## Regla sobre precios

⚠️ **Los precios NO son comparables: ni entre empresas, ni entre sucursales de la misma empresa, y
cambian mes a mes.**

- Cada estación tiene sus propios precios, fijados por su operación y su mercado.
- Cambian **todos los meses** (y a veces dentro del mismo mes).
- Por lo tanto: **nunca** se copia el precio de otra sucursal, **nunca** se asume que el valor
  anotado ayer sigue vigente, y **nunca** se usa una ficha como fuente para cargar la BD de otra
  estación.
- En cada ficha el precio lleva **fecha de captura** ("vigente al AAAA-MM-DD") y se toma **de la
  consola de esa estación**.
- La BD (`products.base_price`, `price_lists`) se carga con el valor vigente **a la fecha de la
  carga**, no con el que figuraba en la ficha semanas antes.

Evolución de Naranjal como ejemplo de por qué: `9.999` (fábrica, 2026-11-24) → `SUPER 5.517`
(2026-11-25) → **`SUPER 5.489`** (2026-11-26).
