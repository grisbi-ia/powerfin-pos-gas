# SOP — Destrabar un surtidor en `CALLING` ("LLAMANDO")

> **Propósito**: diagnosticar y resolver un surtidor que queda en estado `CALLING`
> ("LLAMANDO") y no vuelve a `IDLE`, **sin reiniciar el Fusion** y sin inventar comandos.
> Este estado **no es una transacción bloqueada** — es una señal del propio surtidor.

```
Última actualización: 2026-10-30 (caso NEOGAS, pumps 5 y 6 del armario DIESEL I2)
Relacionado: docs/FUSION_PROTOCOL.md · docs/SOP_DESTRABAR_SURTIDOR_PAUSED.md
             docs/TOPOLOGIA_DISPENSADORES.md
```

---

## 1. Síntomas

- La consola Fusion y/o el POS muestran el surtidor en **`CALLING`** ("LLAMANDO") y no sale de ahí.
- El surtidor **no despacha**: nadie puede vender diésel/gasolina por esa pistola.
- La pantalla del surtidor muestra **`0.00`** (pantalla de reposo/llamado, **no** es una venta pendiente).
- En el log del Fusion aparece, en bucle:

```
SSFPumpGilbarco::iaReadCallingHose - Calling hose read Reported by Pump : RN[0] LN[1]
SSFBasePump::onChangeStatusToCalling - Starting perpetual calling
```

---

## 2. Qué significa `CALLING` (y qué NO significa)

`CALLING` = **la pistola está fuera del soporte** según el **switch (microswitch) del propio
surtidor**. Fusion solo lo lee y lo publica; `RN[0] LN[1]` = riser 0, línea/pistola 1.

| ❌ NO es | ✅ SÍ es |
| --- | --- |
| Una transacción bloqueada o un `LOCK` de pago retenido | Una **entrada física** (switch de pistola / soporte) |
| Un fallo de FusionBridge o del POS | Un estado que reporta **la placa del surtidor** |
| Un `PAUSED` (ver el otro SOP) | Un estado desde el que **se puede vender** (ver §5) |

**Evidencia dura (2026-10-30):** con las dos bombas en `CALLING` se enviaron CLEAR/UNLOCK y el
Wayne respondió `SSF_TRANS_PAY_ERROR_SALE_ALREADY_CLEARED` + `RES_PAYMENT_TRANSACTION_UNLOCK
ST=OK` → **no había nada bloqueado**. Los totalizadores quedaron idénticos
(`V[966647.920] M[177532.700]`) y `iaReadPumpLastSale` devolvió `Volume [0.000] Money [0.000]`
→ **cero combustible despachado sin registrar**.

---

## 3. Diagnóstico (3 minutos, todo de solo lectura)

```bash
# 1) Estado en vivo de los 8 pumps (fusionPumpId 1-8)
curl -s http://<servidor>:8090/api/dispensers | python3 -m json.tool

# 2) Cuándo entró en CALLING y si sigue emitiendo eventos
journalctl -u fusion-bridge --since "06:00" | grep -E "Dispenser [56] status"

# 3) ¿Hay alguna venta pendiente? (no debe haber despachos abiertos del armario)
#    estado COLLECTED/COMPLETED en la BD + sri_status
```

```sql
SELECT dispatch_id, order_id, dispenser_id, hose_id, status, total, created_at
FROM dispatches
WHERE dispenser_id = 3              -- armario DIESEL I2 = pumps 5 y 6 (hose 7 y 8)
ORDER BY created_at DESC LIMIT 5;
```

**Interpretación:**

| Observación | Conclusión |
| --- | --- |
| Sigue llegando `Dispenser N status: CALLING` y el display está en `0.00` con la pistola colgada | Switch de pistola / pistola mal asentada (o switch pegado) |
| **No hay eventos** de ese pump desde una hora X, y el display está encendido en `0.00` como un pump `IDLE` | **Estado congelado en Fusion** (no hubo transición) → §4.4 |
| Display **apagado**, `OFF` o `E-xx` | Falta energía/comunicación en ese lado → §4.5 |
| Hay un despacho `AUTHORIZED`/`COMPLETED` abierto de ese pump | **No es este SOP** → ver docs/DISPATCH_AUDIT.md |

---

## 4. Solución, en orden (parar en el primer paso que funcione)

### 4.1 Asentar la pistola
Sacarla y volver a colocarla a fondo en el soporte, hasta escuchar el clic del microswitch.
Si vuelve a `IDLE` en el log (`setPumpStatus [03][CALLING] → [02][IDLE]`) → resuelto.

### 4.2 Revisar que no falte combustible/estado del lado
Si el display indica falla o el surtidor está `ERROR`, resolver la causa (tanque, placa) primero.

### 4.3 Corte de energía al armario (el arreglo del caso real)
Cortar el breaker del armario afectado **30–60 s** y volver a energizar.
**Caso 2026-10-30:** el reinicio liberó **pump 5** (`09:48:55 → IDLE`) y era un **latch de la
placa del surtidor**. Es seguro: no hay venta pendiente, no se pierde nada.

### 4.4 Si el surtidor está bien pero Fusion quedó desincronizado
Síntoma: display encendido en `0.00` (igual que un pump `IDLE`), **ningún evento nuevo** desde
hace horas, y la pistola está colgada.

```bash
# SOLO cuando todos los surtidores estén IDLE (ninguno FUELLING)
curl -s http://localhost:8090/api/dispensers   # verificar
sudo systemctl restart fusion-bridge
```

Al reconectar, el bridge manda `REQ_PUMP_STATUS_ID_000` y Fusion **consulta los 8 pumps**, con
lo que el estado se resincroniza. Tarda ~2 s; el POS se reconecta solo al SSE.

### 4.5 Si el display está apagado / sin comunicación
Es eléctrico: fusible, breaker del lado, bornera o placa de ese lado del armario.
Requiere eléctrico/servicio técnico.

### 4.6 Si vuelve a `CALLING` con la pistola bien asentada
**Switch o arnés del soporte dañado.** Servicio técnico del surtidor. Ya no hay nada que
resolver por software.

---

## 5. Dato operativo importante: **en `CALLING` se puede vender**

Un preset enviado a un surtidor en `CALLING` funciona normalmente. Traza real:

```
Dispenser 5 → AUTHORIZED (MONEY_PRESET + CALL_WAITING)
Dispenser 5 → STARTING (MONEY_PRESET)
Dispenser 5 → FUELLING
```

Es decir: **el `CALLING` no bloquea la venta**. Si el surtidor está sano, una **venta de prueba
de $1** sirve para (a) confirmar que despacha y (b) sacarlo del estado en el POS.

⚠️ Si el surtidor **no** despacha, no insistir: el POS creará un despacho `AUTHORIZED` que el
cleanup cancela a los 15 min (y no hay que cerrarlo a mano).

---

## 6. Qué NO hacer

| Acción | Por qué |
| --- | --- |
| `REQ_PUMP_REAUTH` | Es **solo** para `PAUSED` (latch de pausa). Acá no hay pausa ni venta retenida |
| `REQ_PUMP_STOP` / `REQ_PUMP_CLEAR_STOP` | Solo tocan el latch de STOP (`isStopped`), no el de llamado |
| `REQ_PUMP_CLEAR_PRESET` | Solo aplica en `IDLE + SU=PRESET` |
| **CLEAR/UNLOCK "a ciegas"** (sin `SA`) | Marcaría como pagadas ventas realmente sin cobrar |
| Reiniciar el **Fusion** | No arregla nada (al reconectar lee el mismo input) y corta las 4 islas |
| Autorizar un preset "para probar" sin operador en la bomba | Deja un despacho fantasma si nadie despacha |

**`CLOSE` / `OPEN` en la consola Fusion** solo sirve como reinicio lógico: si el switch sigue
reportando pistola levantada, vuelve a `CALLING` en **~180 ms** (medido el 2026-10-30:
`clearPerpetualCalling` → `[01][ERROR] → [03][CALLING]` en 184 ms). No insitir con eso.

---

## 7. Caso de referencia — 2026-10-30, NEOGAS (pumps 5 y 6, DIESEL I2)

| Hora | Evento |
| --- | --- |
| 06:02:54 / 06:04:22 | Últimas ventas del armario (sale 32090 y 32088) → terminan en `IDLE` |
| 06:20:58 | Pump 6 → `CALLING` (y no sale) |
| 06:28:54 → 06:28:56 | Pump 5 → `CALLING` → **`IDLE`** (volvió sola) |
| 08:16 / 08:19 | Prueba `CLOSE` + `OPEN` en la consola → vuelve a `CALLING` en 184 ms |
| 08:55 | CLEAR/UNLOCK manual de `SA 32088` → `ALREADY_CLEARED` + `UNLOCK OK` (nada bloqueado) |
| 09:07–09:23 | Más pruebas `CLOSE`/`OPEN` en ambos; pump 6 no emite eventos después de 09:23:35 |
| **09:48:55** | **Corte de energía al armario → pump 5 `IDLE`** (latch de placa, resuelto) |
| 09:58 | Pump 5 vende diésel con normalidad (`AUTHORIZED(CALL_WAITING) → FUELLING`) |
| Pendiente | Pump 6: sin eventos desde 09:23:35 → estado congelado en Fusion (§4.4) |

**Lecciones:**
1. `CALLING` sostenido casi siempre es **hardware** (switch/soporte), no software.
2. El **corte de energía al armario** es la maniobra que realmente limpia el latch del surtidor.
3. Verificar **siempre** totalizadores y `iaReadPumpLastSale` antes de dar por perdida una venta.
4. Un pump sin eventos nuevos + display normal = **estado congelado en Fusion** → reiniciar el
   **bridge**, no el Fusion.

---

## 8. Prevención (pendiente, anotado en NEXT_SESSION.md)

- [ ] Alerta automática cuando un pump lleve **> 15 min en `CALLING` sin despacho `AUTHORIZED`**
      (requiere activación explícita y aprobación — AGENTS.md prohíbe automatismos silenciosos).
- [ ] Botón **"Estado real del surtidor"** en POS/Admin (releer `REQ_PUMP_STATUS_ID_XXX` bajo
      demanda) para distinguir estado congelado de switch trabado sin reiniciar nada.
- [ ] Exponer `REQ_GET_PUMP_SALES` / `REQ_GET_SALE_DETAIL` en el bridge (hoy no existen): permiten
      recuperar el `SA` de una venta sin depender del log ni de la consola.
