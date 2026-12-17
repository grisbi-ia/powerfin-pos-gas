# NEOGUAYAS PAUTE — bitácora

Registro cronológico de lo ejecutado en campo. Lo más reciente arriba.
Cada entrada dice **qué se hizo**, **cómo se verificó** y **qué quedó pendiente**.

---

## 2026-12-16 — deploy `v0.46.13` (solo fusion-bridge) + llave SSH `NEOGUAYAS_PAUTE`

- **Llave SSH**: la anterior (`~/.ssh/id_ed25519`) se perdió en la reorganización del 16-dic. Se creó
  `~/.ssh/NEOGUAYAS_PAUTE` (`powerfin-neoguayas-paute-deploy`) + alias `neoguayas-paute` en
  `~/.ssh/config`; instalada con `ssh-copy-id`. Verificado con `BatchMode=yes` y
  `estacion.sh paute check`.
- **Pre-chequeo**: 0 despachos en curso (`AUTHORIZED`/`COMPLETED`), 8 surtidores `IDLE`,
  `fusionConnected:true`, último despacho 21:47:33 (COLLECTED). Sin archivo
  `/var/lib/powerfin/pos/receipt-template.txt` (usaba plantilla embebida).
- **Deploy**: `./scripts/estacion.sh paute deploy fusion --host remote --yes` (~22:01 hora
  servidor). Solo fusion-bridge; backend/frontend/admin sin cambios. Reinicio en 0,44 s y reconexión
  TCP al Synergy OK.
- **Verificación**: `fusion-bridge` y `pos-backend` activos · `/health` UP con
  `fusionConnected:true` · 8 surtidores `IDLE` · `GET /api/print/template` con **0** ocurrencias de
  `BOLD` · `journalctl` sin errores (`Using default receipt template`) · `md5sum` de
  `quarkus-run.jar` y `app/fusion-bridge-0.1.0-SNAPSHOT.jar` idéntico servidor == local.
- **Efecto**: todos los tickets (despacho, caja, cierre de turno y prueba) se imprimen en peso
  normal, sin `ESC E 1` ni `ESC !` con negrita; `===` ya no activa negrita.

---

## 2026-12-15 — `sudo` sin contraseña + deploy v0.46.7 → v0.46.11 + limpieza de `pos/src`

### 1. `app` con `sudo` sin contraseña (lo ejecutó el humano, una vez, con la contraseña de `app`)

PAUTE tenía `app` en el grupo `sudo` → `sudo` pedía contraseña y el deploy no se podía automatizar.
Se dejó **igual que Naranjal**:

```bash
echo 'app ALL=(ALL:ALL) NOPASSWD: ALL' | sudo tee /etc/sudoers.d/powerfin
sudo chmod 0440 /etc/sudoers.d/powerfin
sudo visudo -c                 # /etc/sudoers, README y powerfin: parsed OK
sudo gpasswd -d app sudo       # simetría con Naranjal (allá app NO está en el grupo sudo)
```

**Verificado**: `id` sin el grupo `sudo` · `sudo -n true` → OK · `sudo -n -l` → `(ALL : ALL)
NOPASSWD: ALL` · `sudo -n whoami` → `root` · drop-in `-r--r----- root root`.

### 2. Deploy `v0.46.7` → `v0.46.11` (backend + frontend)

`admin` y `fusion` **no** se desplegaron (sin cambios → el bridge no se reinició y el TCP con el
Synergy `192.168.1.20` siguió vivo).

**Comando**: `./scripts/estacion.sh paute deploy backend frontend --host remote --yes` → **28,7 s**
(corte ~1 s backend + ~3 s POS). Alembic no-op (head `c9d0e1f2a3b4` = BD). `package.json` idéntico
al local (sin `npm install`); el venv ya tenía `psycopg2`, `reportlab`, `openpyxl` y `Pillow`
(el `requirements.txt` del servidor estaba desactualizado y quedó sincronizado por el deploy).

**Qué se desplegó**:

| Versión | Cambio |
|---|---|
| v0.46.11 | Ticket de cierre de turno: **USUARIO** (`cashier_name` nuevo), **APERTURA**/**CIERRE** desde `opened_at`/`closed_at`, `FECHA`/`HORA` del cierre en `America/Guayaquil`; cierre y reimpresión con un solo builder (`shift-close-ticket.ts`). Antes `USUARIO:` y `APERTURA:` salían vacíos y la reimpresión imprimía ISO crudo y `SOBRANTE: $ 0`. |

**Verificación**: `systemctl is-active` OK · `/health` ok · `openapi.json` y bundle del POS con
`cashier_name` · `journalctl -u pos-backend` 0 tracebacks + los 3 loops · `md5sum` servidor == local
en los 5 archivos del fix · proxy de vite `:5173 → backend` responde 401 sin token.
Dos `ECONNREFUSED` en el journal del frontend (21:02:31/33) = la ventana de ~1 s del restart del
backend; después, cero errores.

### 3. Limpieza: 2 archivos sueltos e inútiles en `pos/src/`

`src/powerfin.ts` (md5 `9b5580f2…`) y `src/SaleWizard.svelte` (md5 `b7e065b0…`), ambos del 17-jun:
copias viejas de `lib/api/powerfin.ts` y `lib/components/SaleWizard.svelte` dejadas en la raíz de
`src/` por un copiado manual; no estaban en git, no las importaba nadie y no entraban al bundle.
Se borraron el 2026-12-16; después `pos/src` de PAUTE quedó **idéntico al local** (53 archivos, 0
diferencias, 0 sobrantes) y `:5173` siguió en 200 sin errores en el journal.

**Pendiente**: lo fiscal propio de PAUTE sigue abierto (37 ventas CNT EP, 101 `FAILED`, 23 facturas
jun/jul) — ver `NEXT_SESSION.md`. El deploy de v0.46.11 no tocó nada de eso.

---
