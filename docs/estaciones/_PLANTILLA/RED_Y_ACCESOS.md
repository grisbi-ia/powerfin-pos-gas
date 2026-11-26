# <EMPRESA> <SUCURSAL> — red y accesos

## Segmento LAN

```
RED LOCAL <x.x.x.0/24>

Gateway / router   TODO
Servidor           TODO
Wayne Synergy      TODO   :3011   (verificar con nmap, no asumir)
Impresora isla 1   TODO   :9100
Impresora isla 2   TODO   :9100
```

*Verificado: `TODO` (fecha) — método: `ping` + tabla ARP + `nmap`.*

## Inventario real de la red

Barrido del `/24`: **`TODO` equipos vivos**.

| IP | Qué es |
|---|---|
| | |

## Puertos del Synergy

| Puerto | Estado | Nota |
|---|---|---|
| 3011 | | protocolo Fusion |
| 80 / 443 | | GUI web |
| 445 | | SMB (cerrar si no se usa) |

## Tailscale

| | |
|---|---|
| Nodo | `TODO` = `100.x.x.x` |
| Subnet routes | `TODO` |

## Cómo conectarse

```bash
# BD
PGPASSWORD=<ver CREDENCIALES.md> psql -h <host> -U <user> -d <db>
# SSH
ssh <user>@<host>
# Synergy (con el bridge detenido)
echo -n "00012|5|2||ECHO||||^" | nc -v -w3 <ip-synergy> 3011
```

⚠️ El protocolo Fusion admite **una sola** conexión persistente: si el FusionBridge está arriba,
las sondas manuales no responden.
