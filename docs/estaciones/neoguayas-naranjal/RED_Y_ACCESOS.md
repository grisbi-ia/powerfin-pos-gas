# NEOGUAYAS NARANJAL — red y accesos

> ⚠️ **Dirección cambiada el 2026-11-26.** El Synergy pasó de `192.168.10.20` a **`192.168.0.20`**
> (IP fija). Toda la documentación fue actualizada. El histórico queda más abajo.

## Red actual del Synergy (medida 2026-11-26)

> ✅ **Confirmado por el usuario: `192.168.0.0/24` es la LAN DEFINITIVA de la sucursal.** La red
> Cudy `192.168.10.0/24` fue **solo temporal** hasta reconfigurar la IP del Synergy.
> La IP `192.168.0.20` está **reservada en el DHCP**.

```
RED DEFINITIVA 192.168.0.0/24

Gateway / router   192.168.0.1    MAC e4:c3:2a:23:7f:db
WiFi                SSID "NeoGuayas"
Wayne Synergy      192.168.0.20   :3011   MAC 68:1d:ef:4f:ea:cc   (RESERVADA en DHCP)
Laptop de trabajo  192.168.0.138  (DHCP)
```

**Verificado 2026-11-26**: `ping` 3/3 (~1.6–3.3 ms), `ARP` con la **misma MAC** del equipo
(`68:1d:ef:4f:ea:cc`), protocolo Fusion respondiendo en `:3011` y configuración intacta
(`ATO=300`, 3 grados con precios reales, 6 pumps, 3 tanques).
La IP anterior `192.168.10.20` **ya no responde** (correcto).

### Contexto: la red de oficina es ahora la red de la sucursal

Esta red es **la misma del inicio del proyecto** (gateway `e4:c3:2a:23:7f:db`, `SERVCABOYANO` en
`.47`, impresora EPSON en `.112`, cámaras en `.106/.110/.130`) y **es la definitiva** para la
operación: el Synergy ya quedó direccionado acá con IP fija reservada.

Barrido del `/24` el 2026-11-26: **17 equipos vivos**, entre ellos el Synergy en `.20`.

⚠️ **Implicación de diseño**: el servidor del POS **debe** instalarse en esta misma subred
(`192.168.0.0/24`), igual que en PAUTE (servidor y Synergy comparten LAN).

## Historial de direccionamiento

| Fecha | Red | Synergy | Notas |
|---|---|---|---|
| 2026-11-24 → 2026-11-25 | `192.168.10.0/24` | `192.168.10.20` | red Cudy (`80:af:ca:d8:1a:4e`), SSID `Cudy-1A4E`; solo 3 equipos vivos — **temporal** |
| **2026-11-26 →** | **`192.168.0.0/24`** | **`192.168.0.20`** | **DEFINITIVA** · IP reservada en DHCP · 17 equipos vivos |

En su momento, en la red `192.168.10.0/24` se verificó que **no había ruta** hacia
`192.168.1.0/24` (PAUTE) ni al revés: el router mandaba lo desconocido a internet.

## Puertos del Synergy (medidos 2026-11-26 en `192.168.0.20`)

| Puerto | Estado | Nota |
|---|---|---|
| **3011** | **abierto** | protocolo Fusion (el que importa) |
| 80 / 443 | abierto | GUI web del Fusion |
| 445 | **abierto** | SMB — cerrar cuando se pueda |
| 135 / 139 / 3389 / 5900 / 1433 / 3050 / 9100 | filtrados | firewall de Windows |

## Estado de los surtidores

Sin dispensadores conectados (2026-11-26): pumps **5 y 6 en `ST=ERROR`** (su ramal `COM42` se
sondea y nadie contesta) y pumps **1-4 en `CLOSED`** (ramales sin cablear, no se sondean).

`ST=ERROR` con el cable desconectado es **esperado**, no una falla nueva. Cuando se reconecte el
armario #3, vuelve a `IDLE` sin intervención.

## Tailscale

**No existe nodo de esta sucursal todavía.** Cuando se instale el servidor hay que crear el nodo
(y decidir si anuncia subnet route para la LAN; en PAUTE **no** lo hace, y por eso su LAN no se
alcanza por Tailscale).

## Cómo conectarse hoy

Desde la red `192.168.0.0/24`:

```bash
ping -c2 192.168.0.20
echo -n "00012|5|2||ECHO||||^" | nc -v -w3 192.168.0.20 3011
# GUI del Fusion: https://192.168.0.20

# herramienta de la estación (solo lectura):
python3 docs/estaciones/neoguayas-naranjal/preset_test.py --status
```

⚠️ **Una sola conexión TCP.** El protocolo Fusion admite **un** cliente persistente: si el
FusionBridge está corriendo, las sondas manuales (`nc`, scripts de diagnóstico) **no** obtienen
respuesta. No es una falla del equipo — bajar el bridge para diagnosticar.

⚠️ **Sin suscripción no hay eventos.** Para ver cambios de estado hay que enviar
`SUBSCRIBE|ALL` al conectar (`preset_test.py` ya lo hace).

## SSH al servidor

Desde la laptop de desarrollo se entra con el alias `neoguayas-naranjal` o por IP (el bloque
`Host neoguayas-naranjal 100.100.51.22` de `~/.ssh/config` fija `User app` y la llave):

```bash
ssh neoguayas-naranjal       # alias → 100.100.51.22 por Tailscale (recomendado)
ssh app@100.100.51.22        # equivalente por Tailscale
ssh app@192.168.0.25         # LAN (solo dentro de la sucursal / oficina)
```

**Llave (desde 2026-12-16):** `~/.ssh/NEOGUAYAS_NARANJAL` (comentario
`powerfin-neoguayas-naranjal-deploy`), pública `~/.ssh/NEOGUAYAS_NARANJAL.pub` autorizada en
`~/.ssh/authorized_keys` de `app`. Desde desarrollo, Naranjal se alcanza por Tailscale
(`--host remote`); la LAN `192.168.0.0/24` no se rutea por el tailnet.

Si alguna vez hay que reinstalar la pública (pide la contraseña de `app`):

```bash
ssh-copy-id -i ~/.ssh/NEOGUAYAS_NARANJAL.pub app@100.100.51.22
ssh -o BatchMode=yes app@100.100.51.22 true   # verificar sin contraseña
```

---

## Firewall del servidor (`192.168.0.25`) — modelo vigente desde 2026-12-01

**El perímetro es la LAN.** `ufw` decide *quién llega a nginx*; nginx decide el resto (ya tiene
`allow 192.168.0.0/24; deny all;`). Una decisión por capa, sin listas que se desincronicen.

| Puerto | Alcance | Para qué |
|---|---|---|
| `22` | como esté configurado hoy | SSH |
| **`80`** | **`192.168.0.0/24`** | redirige a HTTPS (un celular que escribe la IP pelada entra por `http://`) |
| **`443`** | **`192.168.0.0/24`** | POS (vía nginx) |
| **`8443`** | **`192.168.0.0/24`** | Admin (vía nginx) |
| `5173` · `5174` · `8090` | solo IPs de soporte | dev server POS · dev server Admin · API del bridge (sin token) |

Reglas de soporte vigentes (por IP): `.130` → 5173/8090 · `.143` → 5173/5174/8090 ·
`.138` → 5173/5174/8090.

**Por qué 443/8443 van por subred y no por IP**: el 2026-12-01 la laptop de desarrollo cambió de
`.130` a **`.138`** (lease DHCP) y quedó fuera del firewall — el frontend “no entraba” aunque el
servidor estaba perfecto. Las listas por IP se rompen con cada lease; los puertos de debug sí se
quedan por IP porque no deberían estar abiertos a toda la sucursal.

**Script reproducible e idempotente**: `scripts/ufw-naranjal.sh` (en el servidor,
`/opt/powerfin/bin/ufw-naranjal.sh`).

```bash
sudo /opt/powerfin/bin/ufw-naranjal.sh --status    # ver reglas
sudo /opt/powerfin/bin/ufw-naranjal.sh --dry-run   # qué haría
sudo /opt/powerfin/bin/ufw-naranjal.sh             # aplicar (converge)
```

Converge además lo que quedó viejo: borra las reglas por IP en `443/8443` y las declaradas sin
`proto tcp` (el script siempre declara `proto tcp`). Reinstalar el servidor = correr el script.

⚠️ **La tailnet no pasa por `ufw`**: Tailscale inserta `ts-input` como regla 1 de `INPUT`, así que
`100.x` alcanza los puertos. Quien corta es **nginx** (`deny all` fuera de `192.168.0.0/24`) →
desde `100.100.51.22` todo responde **403**. Pendiente: ACLs del tailnet y definir si el
túnel/dominio se permite.

## IPs reservadas sugeridas

| Equipo | Sugerida | Estado |
|---|---|---|
| Synergy | **`192.168.0.20`** | ✅ fija **y reservada en el DHCP** |
| Servidor | `192.168.0.25` | reservar en el DHCP |
| Laptop de desarrollo | `192.168.0.130` (o `.138`) | ⚠️ **DHCP** — cambió sola el 2026-12-01 |
| Impresora isla 1 | `<por definir>` | no conectada |
| Impresora isla 2 | `<por definir>` | no conectada |
