# NEOGUAYAS PAUTE — red y accesos

## Segmento LAN

```
RED LOCAL 192.168.1.0/24

Gateway / router      192.168.1.1
Servidor (Debian 12)  192.168.1.25      hostname neoguayas2 · usuario app
Wayne Synergy         192.168.1.20      :3011
Impresora islas 2·4   192.168.1.21      :9100  (SURT-02 y SURT-04)
Impresora islas 1·3   192.168.1.22      :9100  (SURT-01 y SURT-03)
Dispensadores         —                 comunicación serial al Synergy (COMxx)
Tablets / celulares   DHCP
```

⚠️ **Estas IPs de impresora vienen de la tabla `dispensers` de producción** (verificado
2026-11-25), no del doc `docs/INFRAESTRUCTURA.md` que dice `.31`/`.32`. Manda la BD.

## Puertos del servidor

Medido con `nmap` sobre `100.97.47.123` (Tailscale) el **2026-11-25**:

| Puerto | Estado | Servicio |
|---|---|---|
| 22 | abierto | SSH (`app`) |
| 5173 | abierto | POS (SvelteKit) |
| 5174 | abierto | Admin (SvelteKit) |
| 5432 | abierto | PostgreSQL (`powerfin_gas`) |
| 8090 | abierto | FusionBridge (Quarkus) |
| 8080 | **cerrado** | POS Backend — solo `127.0.0.1`, detrás de nginx |
| 80 / 443 | **cerrados** | todo el HTTP público entra por Cloudflare Tunnel |

## Tailscale

| | |
|---|---|
| Tailnet | `grisbi-ia@` |
| Nodo de esta estación | **`neoguayas2`** = `100.97.47.123` |
| Estado | online |
| **Subnet routes** | **ninguna** → `192.168.1.0/24` **no es alcanzable** por Tailscale |

Es decir: con Tailscale llegás al servidor, pero **no** al Synergy ni a las impresoras de la LAN.

### Nodos del tailnet que no son de estas dos estaciones

`Caja-1-WP` (100.78.99.20) · `Caja-2-WP` (100.110.224.23) · `Servidor` (100.125.103.96) ·
`servidor` (100.83.106.5) · `servidor` (100.125.255.44, offline 161 días) · `s3` ·
`dell` · `kevin-lenovo` · `vrodas-dell` · más las laptops de trabajo.

⚠️ **Sin confirmar** a qué clientes pertenecen los `Caja-*` / `Servidor*`. No asumir que son
NEOGUAYAS.

## Cómo conectarse

### Base de datos (desde cualquier lugar, vía Tailscale)

```bash
PGPASSWORD=<ver CREDENCIALES.md> psql -h 100.97.47.123 -p 5432 -U agent_llm -d powerfin_gas
```

Desde la oficina, respaldo por LAN: `-h 192.168.1.25`.
Usuario `agent_llm`: lectura **y** escritura. Es producción — validar todo `UPDATE`/`DELETE`.

### SSH al servidor

```bash
ssh app@100.97.47.123        # por Tailscale
ssh app@192.168.1.25         # LAN (solo en la oficina)
```

⚠️ **2026-11-25: desde la laptop de desarrollo NO se pudo entrar** — el agente SSH no tiene
identidades y `~/.ssh/id_rsa` está corrupto (`error in libcrypto`), `~/.ssh/id_ed25519` fue
rechazada. El script de deploy (`scripts/deploy-to-server.sh`) depende de `ssh` con credencial
implícita: **hoy el deploy no se puede correr desde esa laptop** hasta arreglar la llave o
cargar la identidad en el agente.

### Servicios HTTP

- Admin: `https://neoguayas-paute.apx5.com/`
- Bridge: `http://100.97.47.123:8090/health` (por Tailscale)
- Backend: **no expuesto**. Se consulta desde el servidor (`127.0.0.1:8080/health`).

### FusionBridge → Synergy

El servidor tiene que estar en la misma LAN que el Synergy (`192.168.1.0/24`). El bridge abre
**una sola** conexión TCP persistente a `192.168.1.20:3011`. Mientras el bridge está arriba,
`nc`/scripts de diagnóstico desde otra máquina no obtienen respuesta — es esperado, no es falla.

## Diagnóstico rápido (desde el servidor o dentro de la LAN)

```bash
ping -c2 192.168.1.20
echo -n "00012|5|2||ECHO||||^" | nc -v -w3 192.168.1.20 3011
nc -zv 192.168.1.21 9100 && nc -zv 192.168.1.22 9100
curl -s http://127.0.0.1:8080/health
curl -s http://127.0.0.1:8090/health
```
