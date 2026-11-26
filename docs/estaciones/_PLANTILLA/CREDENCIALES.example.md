# CREDENCIALES — plantilla (sí versionada)

Copiar a `CREDENCIALES.md` (ignorado por git) y completar. **Este archivo no lleva secretos reales.**

> Regla: si la credencial vive en otro sistema (BD, `system_config`, túnel), se anota **dónde**
> y **cómo rotarla**. Nunca se pega el valor en un archivo versionado.

---

## Base de datos — PRODUCCIÓN

| Campo | Valor |
|---|---|
| Host (Tailscale) | `100.97.47.123` |
| Host (LAN) | `192.168.1.25` |
| Puerto | `5432` |
| Base | `powerfin_gas` |
| Usuario | `agent_llm` |
| Contraseña | `<PEGAR>` |
| Permisos | lectura + escritura |

## Base de datos — DESARROLLO (local)

| Campo | Valor |
|---|---|
| Host | `localhost:5433` |
| Usuario / contraseña | `<PEGAR>` |
| Bases | `powerfin_gas`, `powerfin_gas_test` |

## SSH del servidor

| Campo | Valor |
|---|---|
| Usuario | `app` |
| Host | `100.97.47.123` (Tailscale) · `192.168.1.25` (LAN) |
| Método | llave pública — ¿qué llave? `<RUTA/COMENTARIO>` |
| Estado | `<OK / roto / pendiente>` |

## Tailscale

| Campo | Valor |
|---|---|
| Tailnet | `<cuenta>` |
| Nodo de la estación | `<hostname>` = `<IP 100.x>` |
| Auth key | **no se guarda** — se genera de un solo uso en la consola de Tailscale |
| Subnet routes | `<sí/no>` |

## Cloudflare Tunnel

| Campo | Valor |
|---|---|
| Nombre del túnel | `<nombre>` |
| UUID | `<uuid>` |
| Dominio | `<subdominio.dominio>` |
| Credenciales del túnel | en el servidor: `<ruta del .json>` |

## Servicios de terceros

| Servicio | Dónde vive el secreto | Notas |
|---|---|---|
| Key49 (SRI) | `system_config.key49_api_key` | base URL `https://key49.apx5.com/v1` |
| Sercobaco / SRI identidad | `<archivo o system_config>` | ⚠️ hoy hardcodeado en `identity_service.py` |
| Correo / SMTP | `<pendiente>` | |

## Usuarios de la aplicación

**Sin contraseñas acá.** Solo el inventario de roles y quién los tiene.

| Rol | Cantidad | Notas |
|---|---|---|
| `ADMIN` | `<n>` | |
| `SUPERVISOR` | `<n>` | |
| `DISPATCHER` | `<n>` | usuarios de isla |

## Rotación

| Qué | Cada | Última rotación |
|---|---|---|
| Contraseña `agent_llm` | `<periodo>` | `<fecha>` |
| API key Key49 | `<periodo>` | `<fecha>` |
| Credenciales del túnel | `<periodo>` | `<fecha>` |
