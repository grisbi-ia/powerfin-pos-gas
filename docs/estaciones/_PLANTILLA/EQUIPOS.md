# <EMPRESA> <SUCURSAL> — inventario de equipos

> Marcar el **origen** de cada dato: `medido` (protocolo/escaneo/BD) o `declarado` (GUI, manual,
> instalador). Fecha de verificación obligatoria.

## 1. Consola Wayne Synergy

| Campo | Valor | Origen |
|---|---|---|
| Modelo / hardware | `TODO` (`HWV`) | |
| Sistema | `TODO` (`OS`) | |
| IP / puerto | `TODO` : `3011` | |
| MAC | `TODO` | |
| Firmware | `TODO` (`BIN=Rel-x.y.z`) | |
| GUI web | `TODO` | |

### Configuración general

| Campo | Valor |
|---|---|
| `SPN` / `SNR` / `SNA` | |
| `CNY` / `MUD` / `MUA` | |
| `EBA` / `CES` | |
| **`ATO`** | |
| `Retries` / `ZeroSale` | |

### Por bomba

| Pump | Loop | Pistolas | Grados | `MXAM` | `MXVO` |
|:--:|:--|:--:|:--|--:|--:|
| | | | | | |

### Estado

`ST = TODO` — indica si el Fusion ve el hardware.

## 2. Grados y precios

| Grade | GID | Nombre | Precio L01 |
|:--:|:--:|:--|--:|
| | | | |

> ⚠️ **Precios: NO comparables** entre empresas ni entre sucursales, y **cambian mes a mes**. Anotar
> el precio **vigente a la fecha de captura**, tomado **de esta consola**, nunca de otra ficha ni de
> otra sucursal. Los `TODO` de precio siempre llevan fecha ("vigente al AAAA-MM-DD").

## 3. Tanques

| Tanque | Producto | Capacidad | Niveles |
|:--:|:--|--:|:--|
| | | | |

## 4. Impresoras de isla

| IP | Puerto | Atiende |
|---|---|---|
| | 9100 | |

## 5. Servidor

| Campo | Valor |
|---|---|
| Hostname / SO | |
| Usuario de despliegue | |
| IP LAN / Tailscale | |
| CLI | `powerfin-gas` |
| Servicios | |

## 6. Base de datos

| | |
|---|---|
| Host / puerto | |
| Base / usuario | |
| Contraseña | ver `CREDENCIALES.md` |
