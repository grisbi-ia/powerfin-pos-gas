# Manual de operaciones — Despacho, caja y conciliación

**Powerfin GAS · Estaciones de servicio**

| | |
|---|---|
| **Dirigido a** | Despachadores · Administradores de estación · Contadores |
| **Propósito** | Que ninguna diferencia de dinero quede sin explicación, y que cuando aparezca se sepa **quién** responde y **en cuánto tiempo** |
| **Versión** | 1.0 |
| **Cómo usarlo** | Cada rol lee su capítulo (§2, §3, §4). Los §0, §5 y §6 los leen todos |

> **Este manual describe cómo debe operarse la estación.** No describe el sistema
> informático por dentro: describe **qué hace cada persona, con qué frecuencia y con
> qué evidencia**. Cuando el sistema facilita un control, se indica la pantalla exacta.

---

## §0 · Resumen de una página

### El modelo: **turno neutro en efectivo**

Nadie recibe caja del negocio. El efectivo entra al turno cuando un compañero se lo
entrega, y sale completo cuando se lo entrega al siguiente (o lo deposita en la caja
fuerte).

```
TURNO A                    TURNO B                    TURNO C
abre en $0  ──entrega──▶  abre en $0  ──entrega──▶  abre en $0
            (transfiere)              (transfiere)
cierra en $0               cierra en $0               cierra en $0
```

> **El turno no es el día contable.** Puede abrir a las 22:00 y cerrar a las 06:00: sigue
> siendo **un turno**. Las facturas llevan la **fecha real** y los informes diarios se hacen
> **por fecha**, no por horario de turno (§1.6).

### Las 5 reglas de oro

1. **Se abre en CERO y se cierra en CERO.** Si al cerrar queda efectivo en tu poder,
   el sistema lo registra como faltante. No hay excepciones.
2. **Nunca se copia el número de la pantalla: se cuenta el dinero.** El monto que se
   transfiere o deposita es el que **contaste**, no el que dice el sistema.
3. **El que recibe cuenta en el momento.** El ticket que firma el que entrega es la
   prueba. Si no cuenta, el faltante aparecerá a su nombre.
4. **La factura y el dinero son de quien cobra.** No hay surtidores asignados a
   despachadores ni facturas de otros turnos que cobrar (§1.7).
5. **Cada uno entra con SU usuario y CIERRA SESIÓN al terminar.** La sesión abierta es
   la firma de todo lo que se registre en ese dispositivo: ventas, cobros, movimientos y
   el cierre (§2.1, §2.6).

### Los 5 controles que sostienen todo

| Control | Quién | Frecuencia |
|---|---|---|
| Movimientos de caja (ingresos/egresos/depósitos) | Administrador | Diario |
| Despachos a crédito y cupos | Administrador | Diario / semanal |
| Conteo de caja fuerte contra tickets de depósito | Responsable de caja fuerte | Diario |
| Depósitos de la caja fuerte al banco + aviso a contabilidad | Administrador | Diario |
| Contabilidad y conciliaciones **en el ERP** | Contador | Diario (con 1 día de desfase) |

---

## §1 · El modelo, y por qué funciona

### 1.1 Por qué el turno empieza en cero

Si el turno abriera con un fondo de cambio, ese fondo tendría que contarse al abrir y al
cerrar, y cualquier error se arrastraría de turno en turno sin dueño. Empezando en cero,
**todo el efectivo del turno tiene un origen registrado**: o vino de una transferencia
de un compañero, o entró por una venta en efectivo, o entró por un ingreso declarado.

### 1.2 Por qué el turno termina en cero

Porque así **el turno no se "hereda"**: al cerrar en cero, cualquier diferencia es de
ese turno y de esa persona. No hay dudas de a quién preguntarle.

### 1.3 Qué significa cada resultado del cierre

| Resultado | Qué significa en la práctica |
|---|---|
| **CUADRADO** | Entregaste exactamente lo que el sistema esperaba. Nada que explicar |
| **SOBRANTE** | Entregaste **más** de lo esperado. Hay dinero que entró y no está registrado (vuelto no entregado, venta no registrada, cobro de más) |
| **FALTANTE** | Entregaste **menos** de lo esperado. Hay dinero que salió y no está justificado |

> **Importante:** hoy el sistema **no pregunta cuánto contaste al cerrar**. Asume que
> entregaste todo. Por eso: si te queda efectivo en el bolsillo o en la gaveta al
> cerrar, **el cierre lo mostrará como faltante**. Entregar todo no es una sugerencia.

### 1.4 Las dos únicas fuentes de diferencia

1. **Un conteo mal hecho en una entrega** (el que entrega o el que recibe).
2. **Un movimiento registrado que no corresponde** (un egreso "de la nada", un depósito
   que no llegó a la caja fuerte).

Todo lo demás —ventas, autorizaciones, facturas— lo genera el sistema y no se puede
alterar desde el POS. El control humano se concentra, por tanto, **en las entregas y en
los movimientos**.

### 1.5 Dónde queda la contabilidad

- El POS **captura** la operación. El **Powerfin ERP** es donde queda **contabilizada**.
- Se migran al ERP: **ventas, ventas a crédito, transferencias entre despachadores,
  ingresos, egresos, depósitos (caja fuerte) y los descuadres de caja** (sobrantes y
  faltantes).
- La información del día **D** está completa en el ERP el día **D+1** (un día de desfase).
- Consecuencia práctica: **el administrador controla el día en curso en el POS**, y **el
  contador revisa el día anterior en el ERP**. Nadie duplica el trabajo del otro.

### 1.6 El turno NO es el día contable

Un turno puede abrirse a las **22:00 y cerrarse a las 06:00 del día siguiente**. El turno
es una **unidad de custodia de efectivo**, no una unidad de tiempo contable.

- Las **facturas y los movimientos se registran con la fecha y hora reales** en que
  ocurrieron.
- El turno puede cruzar la medianoche sin ninguna consecuencia: **no cambia de fecha, no se
  parte en dos, no se reasigna nada**.
- **Los reportes de ventas para informes diarios se hacen por FECHA, nunca por horario de
  turno.** Cruzar los turnos con el día calendario produce los dos errores clásicos:
  - ventas de la madrugada que "desaparecen" del día en que se facturaron, y
  - totales del día que mezclan dos turnos y no cuadran contra nada.

**Regla práctica:** para un **informe diario**, filtrar **por fecha de la factura** (o del
movimiento). Para un **cuadre de efectivo**, filtrar **por turno**. Nunca mezclar los dos
criterios en la misma tabla.

> **Consecuencia para el contador:** la revisión diaria se hace por **fecha de la
> operación**, no por "turnos del día". Un turno que abrió ayer y cerró hoy aporta cada
> venta al día en que se emitió su factura, y su cierre a la fecha en que se cerró.

### 1.7 De quién es la factura y de quién es el dinero

**El dueño de la factura es siempre el despachador que cobra la venta.**

- **No hay asignación de dispensadores a despachadores.** Cualquier despachador puede
  operar cualquier surtidor: el surtidor no tiene dueño.
- **No hay "facturas del turno anterior" que alguien deba cobrar por otro.** La venta que
  se cobra queda registrada a nombre de **quien la cobra**, con su turno.
- **La plata y el registro del cobro son del que cobra.** No se "cruza" dinero para
  cubrir facturas ajenas, ni se le pasa una factura a un compañero para que la cierre.

**Por eso el cierre funciona:** cada despachador responde por el efectivo de las ventas
que **él cobró**, no por las de su compañero ni por las del surtidor que le tocó.

> **Lo que NO existe:** un "estado de cuenta del surtidor", un "faltante por manguera" ni
> una "deuda entre despachadores por facturas". Si algo así aparece en la operación, es un
> error de procedimiento, no del sistema.

---

## §2 · MANUAL DEL DESPACHADOR

### 2.1 Inicio de sesión y apertura de turno

**Iniciar sesión**

1. Abrir el POS e **iniciar sesión con tu usuario y tu PIN**. Nunca con el usuario de un
   compañero, ni con un usuario genérico de la estación.
2. **Verificar tu nombre** en pantalla antes de continuar. Si aparece el nombre de otra
   persona, **cierra sesión y vuelve a entrar**: el dispositivo quedó con la sesión del
   turno anterior.

> ⚠️ **La sesión abierta es tu firma.** Todo lo que se registre en ese dispositivo
> —ventas, cobros, ingresos, egresos, depósitos y el cierre— queda a nombre de **quien
> tenga la sesión abierta**, no de quien está físicamente en la cabina. Si entras con el
> usuario de un compañero o dejas la sesión de otro abierta, **el faltante aparecerá en la
> cuenta de la persona equivocada** y el control se pierde.

**Apertura de turno**

3. Verificar que **no tienes otro turno abierto**. Si tienes uno abierto, ciérralo primero.
4. Abrir turno. La caja inicial es **$0.00** — no se digita.
5. Si el sistema lo pide, registrar las **lecturas de los medidores mecánicos**.

✅ **Terminado cuando:** el POS muestra el turno abierto, **tu nombre** y el efectivo
    esperado en $0.00.

### 2.2 Recibir la entrega del compañero que sale

**Este es el momento más importante del turno.** Un error aquí te acompaña todo el día.

1. El compañero que cierra **te transfiere** el dinero y te entrega el **ticket impreso**.
2. **Cuenta el dinero en presencia del compañero**, billete por billete.
3. **Compara el conteo con el ticket.**
   - **Coincide** → firma el ticket del compañero. Fin del paso.
   - **No coincide** → **no firmes**. Se resuelve ahora, entre los dos, contando otra vez.
     Si persiste la diferencia, se llama al administrador **antes** de que el compañero
     cierre el turno.
4. Verifica en tu pantalla de **Caja → Movimientos** que la transferencia aparezca
   registrada por el monto del ticket.

> ⚠️ **Sin firma no hay entrega válida.** El sistema registra la transferencia
> automáticamente cuando el compañero la hace, pero **solo tu conteo demuestra que el
> dinero llegó**. Si firmas sin contar, cualquier faltante será tuyo.
>
> Si el ticket muestra un **número de usuario** en lugar del nombre del compañero, anota
> el nombre a mano al lado del número y firma: el ticket es la evidencia.

### 2.3 Ventas

1. Autorizar el despacho solo con el cliente presente y el vehículo identificado.
2. Verificar el **monto o los galones** en el surtidor antes de confirmar.
3. Registrar la **forma de pago correcta**. Es la decisión de mayor impacto del turno:

| Forma de pago | Cuándo se usa | Qué pasa en el sistema | Qué se pide |
|---|---|---|---|
| **Efectivo** | El cliente paga en billetes | Entra al efectivo esperado de tu turno | — |
| **Tarjeta crédito/débito** | El cliente paga en el datáfono | **No** entra al efectivo; se liquida en el banco | Voucher |
| **Transferencia** | El cliente transfiere a la cuenta de la estación | **No** entra al efectivo; se verifica en el estado de cuenta | N° de comprobante y cuenta de origen |
| **Cheque** | El cliente paga con cheque | **No** entra al efectivo; se hace efectivo al depositarlo | Banco y N° de cheque |
| **Plataformas externas** (DeUna, JepFast y las que habilite la estación) | El cliente paga por app, QR o link de pago | **No** entra al efectivo; se verifica en la liquidación del proveedor | Código de la transacción |
| **Crédito** | El cliente tiene contrato con cupo | **No** entra al efectivo; se carga a su contrato | Contrato y cupo disponible |

> **Solo el efectivo entra a tu gaveta.** Las otras cinco formas de pago **no** aumentan
> el efectivo esperado de tu turno, así que tampoco te generan un faltante. Pero tampoco
> te protegen: si registras "transferencia" un pago que fue en efectivo, ese dinero no
> aparece en tu caja ni en el banco, y tu cierre sale limpio. Es la falta más grave del
> proceso.

**Reglas por forma de pago:**

1. **Efectivo:** se registra **efectivo**, sin excepción. El que cobra en billetes y
   registra otra cosa está sacando el dinero del sistema.
2. **Transferencia:** verificar que el dinero **esté acreditado** antes de que el cliente
   se retire, y anotar cuenta de origen y número de comprobante. Una captura de pantalla
   del cliente **no** es un pago.
3. **Cheque:** anotar banco y número. La venta queda cobrada en el sistema, pero el dinero
   **no existe** hasta que el cheque se cobra: está sujeto a provisión de fondos.
4. **Plataformas externas:** confirmar la transacción **en la aplicación de la estación**,
   no en el teléfono del cliente, y anotar el código de la transacción.
5. **Todas las formas que no son efectivo exigen referencia verificable.** Sin referencia,
   la venta no tiene respaldo: es una venta que el contador no va a poder conciliar.
6. **La referencia se escribe completa y correcta.** No se inventa, no se deja vacía, no se
   pone "pendiente".
7. **Crédito:** solo con contrato y cupo disponible. Nunca "a cuenta" de un cliente que
   no tiene contrato.

**Vuelto y comprobante.** Entregar el **vuelto** y el comprobante. El vuelto se calcula
en pantalla, pero el dinero que sale de la gaveta **se cuenta con la mano**.

**El cobro es definitivo.** Una vez cobrado no se cambia la forma de pago ni el cliente.
Si hubo un error, se avisa al administrador y se corrige por el procedimiento
administrativo (nota de crédito / ajuste), nunca "arreglándolo" con un movimiento de
caja. Al confirmar el cobro, **la factura y el dinero quedan a tu nombre** (§1.7): la venta
es tuya y el efectivo también.

### 2.4 Movimientos de caja

Cuatro operaciones, y **todas dejan ticket**:

| Movimiento | Para qué | Efecto en tu caja |
|---|---|---|
| **Ingreso** | Entra efectivo que no es venta (ej. cobro de una deuda anterior) | Suma |
| **Egreso** | Sale efectivo (compra de insumos, pago a proveedor) | Resta |
| **Depósito (Caja Fuerte)** | Llevas efectivo a la caja fuerte de la estación | Resta |
| **Transferencia** | Entregas efectivo a un compañero con turno abierto | Resta al que envía / suma al que recibe |

> **El banco no es un movimiento del POS.** Llevar efectivo al banco lo hace la caja
> fuerte / administración, no el despachador: se respalda con el **comprobante del banco**
> y lo concilia el contador (§4.7). El despachador solo entrega el efectivo de dos
> formas: al compañero (**transferencia**) o a la caja fuerte (**depósito**).

**Reglas:**

1. **Todo egreso lleva documento.** Sin factura, recibo o comprobante, no se registra.
2. **Todo egreso lleva una observación que un tercero pueda entender** ("factura 001-002-123
   de ferretería", no "gastos").
3. **El monto es exacto.** Un egreso de $20 cuando fueron $25 es un faltante de $5 con
   tu nombre.
4. **Nunca se registra un movimiento para "cuadrar".** Si te falta dinero, se declara el
   faltante. Inventar un egreso para tapar la diferencia es fraude, aunque el dinero
   aparezca después.
5. **Un movimiento no se puede editar ni borrar.** Si te equivocaste, avisa al
   administrador **el mismo día**: se corrige con otro movimiento documentado.

### 2.5 Efectivo en mano y depósitos a caja fuerte

1. Cuando el POS muestre la **alerta de límite de efectivo en caja**, realizar un
   **Depósito a Caja Fuerte** (con conteo ciego, la alerta avisa del límite **sin mostrar el
   monto**: §8.F).
2. El depósito se registra desde la pantalla de **Caja** y **genera ticket**. Se imprime
   siempre.
3. Depositar **el monto contado**. El responsable de la caja fuerte contará y firmará la
   recepción del ticket.
4. No acumular efectivo durante horas: el riesgo es del despachador, no del sistema.

### 2.6 Cierre de turno

**Antes de pedir el cierre, el sistema verificará:**

- No tener **despachos pendientes de cobro** (COMPLETED). Se cobran o se cancelan.
- No tener **despachos en curso en el surtidor** (AUTHORIZED). Pistola asentada.

**Procedimiento:**

1. **Contar** todo el efectivo en tu poder. **Ese es el número.**
2. Entregarlo **completo**: transferencia al compañero entrante o **Depósito a Caja
   Fuerte**. Pueden ser varias operaciones si el monto es alto.
3. Verificar que el **efectivo esperado quede en $0.00**. Si no queda en cero, **no
   cierres todavía**: revisa qué falta entregar.
4. Cerrar el turno e **imprimir el ticket de cierre**.
5. Revisar el ticket: **CUADRADO** es lo normal. Si dice sobrante o faltante, no se
   "arregla": se informa al administrador **en el momento**, con el ticket en mano.
   El ticket debe mostrar tu **nombre** (USUARIO), la **hora de apertura** y la **hora de
   cierre** del turno, y la fecha/hora del encabezado es la del cierre (no la de
   impresión). Si alguno de esos campos sale vacío, es un error del sistema: avisa al
   administrador y reimprime desde **Historial → Reimprimir cierre**.
6. **CERRAR SESIÓN.** Al terminar el turno, y siempre que te retires del dispositivo,
   cerrar sesión y **verificar que el POS vuelva a la pantalla de inicio de sesión**.

> ⚠️ **Cerrar el turno no cierra la sesión.** Son dos cosas distintas. Si te retiras sin
> salir, el siguiente compañero queda operando **bajo tu usuario**: sus ventas, sus cobros y
> su cierre se registran a tu nombre, y cualquier diferencia aparecerá en **tu** cuenta. La
> sesión permanece válida hasta 8 horas en ese dispositivo si no la cierras.

> **Puedes cerrar a cualquier hora.** Si abriste a las 22:00 y cierras a las 06:00, el turno
> es el mismo: no cambia de fecha ni se parte en dos. Lo que se registra con fecha real son
> las **facturas** y los **movimientos**, no el turno (§1.6).

> **Si la estación opera con conteo ciego (§8.F)**, el efectivo esperado **no se muestra**
> mientras el turno está abierto: cuentas tu dinero, entregas **lo contado** y el sistema
> calcula la diferencia al cerrar. En ese modo, contar no es opcional.

### 2.7 Prohibiciones

- ❌ Prestar el PIN o dejar la sesión abierta en un dispositivo.
- ❌ Entrar con el usuario de un compañero, o "usar el que quedó abierto".
- ❌ Retirarse sin cerrar sesión después de cerrar el turno.
- ❌ Registrar movimientos sin documento.
- ❌ Registrar un egreso para tapar un faltante.
- ❌ Registrar una venta en efectivo como tarjeta, transferencia, cheque, plataforma o crédito.
- ❌ Recibir una transferencia sin contar el dinero y sin firmar el ticket.
- ❌ Cerrar el turno con efectivo en el bolsillo.
- ❌ Cerrar el turno de un compañero, o pedirle a otro que cierre el tuyo.
- ❌ Cobrar una venta que no atendiste, o pasarle una factura tuya a un compañero.
- ❌ Cuadrar tu caja con dinero de una venta que no es tuya.

### 2.8 Si algo no cuadra

1. **No cerrar el turno todavía.**
2. Recontar el efectivo.
3. Revisar los movimientos del turno en **Caja → Movimientos**: montos, horas, observaciones.
4. Revisar si falta entregar algo (transferencia al compañero o depósito a caja fuerte).
5. Si la diferencia persiste: llamar al administrador **antes** de cerrar y dejar
   constancia escrita.

> El cierre con diferencia **no se evita** dejando de cerrar: el turno abierto impide
> operar y el faltante aparece igual. Lo único que cambia es si la diferencia se
> explica el mismo día o se descubre una semana después.

---

## §3 · MANUAL DEL ADMINISTRADOR

### 3.1 Rutina diaria (20 minutos)

| Momento | Qué revisar | Dónde |
|---|---|---|
| **Mañana** | Turnos abiertos y quién los abrió | Admin → Reportes → Turnos (filtro: hoy, estado OPEN) |
| **Mañana** | Movimientos de caja del día anterior | Admin → Reportes → Caja (fecha de ayer) |
| **Durante el día** | Despachos a crédito autorizados | Admin → Dashboard / Reportes → Ventas (filtro crédito) |
| **Durante el día** | Despachos pendientes de cobro o en curso al cerrar | Admin → Reportes → Despachos |
| **Cierre** | Turnos cerrados con **sobrante o faltante** | Admin → Reportes → Turnos (columnas Sobrante / Faltante) |
| **Cierre** | Egresos y depósitos del día | Admin → Reportes → Caja |
| **Cierre** | Llevar la caja fuerte al banco y **avisar a contabilidad** | Comprobante bancario (§3.6) |

> **Todos estos reportes se filtran por FECHA, nunca por horario de turno** (§1.6). Un turno
> que abrió a las 22:00 y cerró a las 06:00 es un solo turno, pero sus ventas pertenecen a
> la fecha en que se facturaron.

### 3.2 Control de movimientos de caja

La pantalla **Reportes → Caja** muestra: Fecha · Turno · Usuario · Tipo · Monto ·
Observación. Filtros disponibles: rango de fechas, tipo de movimiento, y búsqueda por
usuario u observación. Se puede exportar a Excel y PDF.

**Qué revisar en cada egreso:**

1. ¿**Existe el documento**? Sin factura o recibo, el egreso es una salida de dinero sin
   respaldo.
2. ¿**La observación permite identificar** la compra o el proveedor?
3. ¿**El monto es razonable** para la operación descrita?
4. ¿**La hora es coherente**? Un egreso a las 3 de la mañana con la estación cerrada
   exige explicación.
5. ¿**Se repite** el mismo monto, el mismo día, con la misma observación? Es el patrón
   más común de un egreso "de relleno".

**Qué revisar en cada depósito (Caja Fuerte):**

1. ¿**El ticket de depósito existe** y coincide en monto, fecha y turno?
2. ¿**El responsable de la caja fuerte firmó la recepción** del ticket?
3. ¿**El monto contado coincide** con lo declarado en el ticket? Este cruce lo cierra el
   conteo de la caja fuerte (§4.7).
4. ¿**Se registró el mismo día** en que se llevó el dinero? Un depósito registrado días
   después deja el efectivo "en la calle" sin control.

**Qué revisar en los ingresos:**

1. Un **ingreso** aumenta el efectivo esperado del turno. Si no tiene un origen
   identificable (cobro de deuda, venta previa), es una alerta.

> **Criterio de trabajo:** el administrador no necesita autorizar cada egreso por
> adelantado, pero **sí debe poder explicar cada uno** al final del día. Un egreso que
> no se puede explicar es un hallazgo, y se documenta.

### 3.3 Control de despachos a crédito

> **No hay dispensadores asignados a despachadores.** La factura es de quien cobra (§1.7);
> el control del crédito se hace sobre el **cliente y el contrato**, nunca sobre el surtidor.

1. **Cupo**: cada contrato tiene un cupo disponible. Un despacho nunca debe superar el
   cupo. Revisar semanalmente los contratos cerca del límite.
2. **Titular**: el despacho a crédito debe corresponder al vehículo o al titular del
   contrato. Un cambio de titular después del despacho debe quedar justificado.
3. **Sector público (facturación masiva)**: las ventas del sector público **no se
   facturan una por una**; quedan pendientes para facturación y liquidación posterior.
   Revisar semanalmente que esas ventas estén **pendientes de facturar** y no perdidas.
4. **Liquidación**: al cierre del período, el total cargado a cada contrato debe
   coincidir con lo facturado y con lo cobrado. Diferencias se investigan antes de
   emitir la siguiente factura.
5. **Formas de pago**: los métodos de crédito **no deben aparecer como botón de
   mostrador**. Si un despachador puede elegir "crédito" en una venta de mostrador, la
   configuración está mal y hay que corregirla.

### 3.4 Control de faltantes y sobrantes

| Situación | Acción |
|---|---|
| Diferencia menor (hasta el umbral acordado) | Pedir explicación escrita el mismo día, adjuntar ticket de cierre |
| Diferencia mayor | Investigar el turno completo: movimientos, transferencias, ventas del día |
| **Reincidencia** (3 diferencias en 30 días) | Revisión formal del procedimiento con el despachador |
| **Patrón** (siempre el mismo tipo de diferencia) | Revisar si el problema es del procedimiento, no de la persona |

**No se "compensa" una diferencia con un movimiento de caja.** Si el despachador
registra el egreso que faltaba al día siguiente, el registro queda en el turno
equivocado y el faltante del día anterior ya no se puede explicar.

### 3.5 Control de usuarios y accesos

1. **Un usuario por persona.** Nada de usuarios compartidos: si dos personas usan el
   mismo usuario, ningún turno tiene dueño y todo el control se cae.
2. **PIN personal de 4 dígitos.** Se cambia al ingreso, al egreso y ante cualquier
   sospecha. **No se comparte.**
3. **Baja inmediata** del usuario que deja de trabajar en la estación.
4. **Roles**: quien no despacha no debe tener acceso al POS; quien no administra no debe
   tener acceso al panel de administración.
5. **Sesiones cerradas al cambiar de turno.** En los dispositivos compartidos (cabina,
   oficina), verificar que el POS vuelva a la pantalla de inicio de sesión antes de que
   entre el siguiente despachador. Una sesión abierta **no se nota**: el POS no vuelve solo
   al login, y la sesión sigue válida hasta 8 horas.
6. **Cierre de sesión de todos los dispositivos al final del día**, y revisar al día
   siguiente que ninguna venta o movimiento aparezca a nombre de quien no estaba.

> El sistema hoy **no bloquea la cuenta después de varios intentos fallidos**, **no cierra
> la sesión por inactividad** y **no invalida la sesión al salir** (el permiso del equipo
> dura hasta 8 horas). Por eso entrar y salir es responsabilidad de cada persona y de
> quien supervisa el dispositivo.

### 3.6 Depósitos de la caja fuerte al banco

**El administrador es responsable de llevar el efectivo de la caja fuerte al banco.**

1. **Depositar con frecuencia.** No acumular efectivo en la caja fuerte más de lo
   necesario.
2. **Nunca usar el efectivo de la caja fuerte** para pagar gastos, cambiar cheques o
   "prestar" a un turno. Un gasto se registra como **egreso**; la caja fuerte no es una
   cuenta de gastos.
3. **Informar a contabilidad el mismo día**: monto, fecha, cuenta bancaria y comprobante.
   **Sin ese aviso el contador no puede dar de baja la caja fuerte**, y el saldo queda
   abierto sin responsable.
4. **Guardar el comprobante** del depósito y entregarlo (o fotografiarlo) a contabilidad.
5. Verificar que el depósito **aparezca en el estado de cuenta**. Si no aparece, se
   resuelve ese mismo día.

> **Regla:** un retiro de caja fuerte que no llega al banco es un faltante, y el
> responsable es quien lo retiró.

### 3.7 Lo que el administrador no puede delegar

- Contar la caja fuerte contra los tickets de depósito.
- Llevar la caja fuerte al banco e informar a contabilidad con el comprobante.
- Revisar los egresos del día.
- Preguntar por cada diferencia el mismo día en que ocurrió.

---

## §4 · MANUAL DEL CONTADOR

El contador **no trabaja en el POS**. Trabaja en el **Powerfin ERP**, que es donde queda la
contabilidad. El POS captura la operación; el ERP la contabiliza.

### 4.1 Dónde y cómo trabaja el contador

| | |
|---|---|
| **Sistema de trabajo** | Powerfin ERP |
| **Origen de los datos** | Ventas, turnos, movimientos de caja y cierres de caja migrados desde el POS |
| **Desfase** | **Un día**: la información contable del día D está completa en el ERP el día D+1 |
| **Ya viene contabilizado** | Ventas · Ventas a crédito · Transferencias entre despachadores · Ingresos y egresos · Depósitos (Caja Fuerte) · Descuadres de caja (sobrantes y faltantes) |

**Consecuencias del desfase de un día:**

1. La revisión del contador es **sobre el día anterior**, no sobre el día en curso.
2. Un descuadre que se detecta hoy **ocurrió ayer**: ya no se puede preguntar "en
   caliente" al despachador. Por eso el administrador revisa los cierres **el mismo día**
   (§3.1): el contador **confirma**, no descubre.
3. Si un dato del POS no aparece en el ERP al día siguiente, **no se corrige a mano**: se
   reporta como incidente de integración.
4. La revisión es **por fecha de la operación**, no por turno (§1.6): un turno que cruzó la
   medianoche no obliga a partir nada ni a "repartir" sus ventas entre dos días.

> **Regla de oro:** el ERP ya calculó. Si un número no cuadra, el trabajo es **explicar la
> diferencia**, no recalcularla en un Excel.

### 4.2 Rutina diaria: los 5 controles

| # | Control | Qué significa "está bien" |
|---|---|---|
| 1 | **Cuenta de sobrantes y faltantes** | Saldo **cero** |
| 2 | **Cuentas CAJA de cada despachador** | Saldo **cero** (o neteado) |
| 3 | **Caja fuerte vs depósitos al banco** | El saldo de caja fuerte es igual a lo que aún no se deposita |
| 4 | **Ventas por cobrar** (transferencia, cheque, crédito) | Sin documentos vencidos y sin gestión |
| 5 | **Tarjetas y plataformas externas** | Lote liquidado = ventas registradas − comisiones |

Los cinco se revisan **por excepción**: si el saldo es el esperado, no hay trabajo.

### 4.3 Sobrantes y faltantes: la cuenta debe estar en CERO

Un saldo distinto de cero en la cuenta de sobrantes/faltantes significa que **hay un turno
cuyo efectivo no cuadró** y que todavía no tiene responsable.

**Cuando la cuenta no está en cero:**

1. **Identificar el turno y el despachador** al que corresponde el saldo.
2. **Leer el ticket de cierre** de ese turno (sobrante o faltante, monto, hora).
3. **Consultar al administrador**: ¿el caso ya se explicó? ¿existe un formato de
   diferencia de caja (§8.B)?
4. **Regularizar**, con decisión documentada de gerencia, a la cuenta que corresponda:
   - **Descuento al empleado** (cuenta por cobrar al trabajador), o
   - **Gasto** (asumido por la estación).
5. **Cerrar el caso** con la evidencia completa: ticket + explicación + decisión.

**Reglas:**

- **No se regulariza sin ticket y sin explicación del administrador.**
- **No se compensa** un sobrante de un turno con un faltante de otro: cada diferencia es
  de un turno y de una persona.
- **No se deja acumular.** Una cuenta de sobrantes/faltantes con meses de saldo deja de
  ser un control y se vuelve un renglón más del balance.
- **La reincidencia es un hallazgo de operación, no un asiento contable.** Tres
  diferencias del mismo despachador en 30 días no se regularizan: se investigan.

### 4.4 Cuentas CAJA de los despachadores

Cada despachador tiene **su cuenta de caja en el balance**. Es el reflejo contable del
modelo de turno neutro: **deben quedar siempre en CERO al cerrar el turno**.

| Si la cuenta queda... | Significa | Qué hacer |
|---|---|---|
| **En cero** | El turno entregó todo el efectivo | Nada |
| **Con saldo deudor** | El despachador **no entregó** efectivo, o la entrega no se registró | Buscar la entrega; si no existe, tratarlo como faltante (§4.3) |
| **Con saldo acreedor** | Entregó **más** de lo esperado, o falta registrar una venta o un ingreso | Revisar el turno: hay dinero sin origen |
| **Pendiente de neteo** | Hay transferencias entre compañeros no reflejadas en el ERP | Netear contra la cuenta del despachador que figura en la transferencia |

**Reglas:**

- **El neteo se hace contra la cuenta del despachador que figura en la transferencia**, no
  "contra el turno de al lado". Que el turno haya cruzado la medianoche no cambia nada
  (§1.6): lo que empareja las dos cuentas es **la transferencia**, no la fecha.
- **Nunca se netea "a ojo"**: sin la transferencia identificada, el saldo se investiga.
- Una cuenta de caja con saldo **no es un tema contable**: es efectivo que está (o no
  está) en el bolsillo de alguien.
- **Antigüedad**: una cuenta de caja con saldo por **más de un día** se escala al
  administrador; por más de una semana, a gerencia.

### 4.5 Ventas por Cobrar: transferencias, cheques y crédito

Las facturas cobradas con **transferencia** o **cheque** quedan contabilizadas como
**Ventas por Cobrar**, no como efectivo. Lo mismo las de contrato **INDEFINIDO**
(crédito directo).

> **La cuenta por cobrar es del CLIENTE, no de un compañero.** El dueño de la factura es el
> despachador que la cobró (§1.7), pero la deuda se gestiona contra el **cliente**. Si
> aparece una "cuenta por cobrar entre despachadores", es un error de procedimiento.

**Transferencia**

1. La factura está emitida y el dinero **no está confirmado**: está por cobrar.
2. Solicitar el **comprobante de transferencia** al cliente o al administrador.
3. Confirmar el crédito en el estado de cuenta.
4. **Dar de baja** la cuenta por cobrar contra el banco.
5. Si el comprobante no llega, es una factura sin cobro: se reclama y se trata como
   cuenta por cobrar vencida.

**Cheque**

1. La factura está emitida y el cheque **no está efectivizado**.
2. Hacer seguimiento de la **fecha de depósito y de efectivización**.
3. Si se cobra: dar de baja contra el banco.
4. Si **rebota**: revertir el cobro, volver a la cuenta por cobrar y gestionar el pago (o
   la nota de crédito, si la venta se anula).

**Contrato INDEFINIDO (crédito directo)**

1. Solicitar el **pago del período** al cliente (o al administrador, según el acuerdo).
2. Dar de baja a medida que se cobra.
3. Todo saldo vencido se gestiona: no se deja crecer sin reclamo.

**Reglas:**

- **Nunca se da de baja una factura sin comprobante** (transferencia confirmada, cheque
  efectivizado o cobro registrado).
- **Nunca se "cruza" una factura por cobrar con otro asiento** para que el balance cuadre.
- **Antigüedad mínima**: 0–7 días, 8–30 días, más de 30 días. Lo vencido se informa a
  gerencia.

### 4.6 Conciliación de tarjetas y plataformas externas

Aquí el ERP **no puede solo**: hay que cruzar contra el reporte del proveedor externo.

| Canal | Se compara contra |
|---|---|
| **Tarjeta crédito/débito** | Lote liquidado por el adquirente y su abono en el banco |
| **Cheques** | Depósito y efectivización en el banco |
| **Plataformas externas** (DeUna, JepFast y otras) | Liquidación del proveedor: monto neto, comisión y fecha de abono |

**Método:**

1. Total de ventas registradas por ese canal en el período.
2. Menos comisiones y retenciones del proveedor.
3. Igual al monto que debe llegar.
4. Comparar contra el **abono real**.

**Diferencias típicas y qué significan:**

| Diferencia | Causa probable | Acción |
|---|---|---|
| Faltan ventas en el lote | Venta registrada y no cobrada, o cobrada por otro canal | Revisar con el administrador |
| Sobran ventas en el lote | Venta cobrada que no está en el sistema | Investigar: puede ser una venta en efectivo no registrada |
| Comisión o retención distinta | Cambio de tarifa del proveedor | Actualizar la tarifa contable |
| Contracargo | Venta disputada | Registrar la pérdida y revisar el procedimiento de cobro |
| Desfase de abono | Liquidación en lote o de otro día | Comparar por período, no por día |

### 4.7 Caja fuerte y depósitos al banco

**La caja fuerte no es un fondo perdido: es efectivo de la estación esperando ir al banco.**

1. El **administrador** lleva el efectivo de la caja fuerte al banco.
2. El administrador **informa a contabilidad el mismo día**: monto, fecha, cuenta y
   comprobante del depósito.
3. El contador **da de baja la caja fuerte contra el depósito bancario**.
4. Si la cuenta de caja fuerte **no baja** con el depósito: salió dinero de la caja fuerte
   sin llegar al banco → investigar con el administrador.
5. Si el depósito **no aparece** en el estado de cuenta: el comprobante no corresponde, o
   el dinero no se depositó.

### 4.8 Conciliación tributaria

1. **Ventas cobradas = facturas emitidas.** Toda venta cobrada genera comprobante.
2. **Facturas emitidas = ventas del sistema.** Una factura sin venta, o una venta sin
   factura, se investiga.
3. **Claves de acceso y secuenciales** únicos y correlativos.
4. Ventas **canceladas** no llevan comprobante asociado.
5. **Sector público**: las ventas pendientes de facturación masiva se facturan por período
   completo; ninguna venta del período debe quedar sin facturar.

### 4.9 Cierre mensual

| Conciliación | Contra qué |
|---|---|
| Sobrantes y faltantes | Cuenta en cero, o regularizada con evidencia |
| Cuentas CAJA de despachadores | Todas en cero o neteadas |
| Caja fuerte | Depósitos al banco informados por el administrador |
| Tarjeta | Lotes del adquirente |
| Cheques | Efectivización bancaria |
| Plataformas externas | Liquidaciones del proveedor |
| Ventas por cobrar | Antigüedad y gestión de cobro |
| Crédito | Contratos, facturación, cobranza |
| Tributario | Facturación emitida y declaraciones |
| Combustible | Galones despachados vs galones comprados |
| Utilidad | Ventas netas − costo de ventas |

### 4.10 Lo que el contador no debe hacer

- ❌ Recalcular en Excel lo que el ERP ya contabilizó.
- ❌ Pedir reportes del POS para armar tablas que el ERP ya entrega.
- ❌ Regularizar un sobrante o faltante sin ticket ni explicación del administrador.
- ❌ Netear cuentas de caja sin identificar la transferencia.
- ❌ Dar de baja una factura sin comprobante de cobro.
- ❌ Compensar entre turnos, entre personas o entre días.
- ❌ Esperar el cierre del mes para revisar sobrantes y faltantes.

## §5 · Señales de alerta y qué hacer

### 5.1 Banderas rojas

| Señal | Riesgo | Quién la ve |
|---|---|---|
| Egreso sin documento o con observación genérica ("gastos", "varios") | Salida de dinero no justificada | Administrador |
| Varios egresos pequeños y repetidos el mismo día | Salida fraccionada para no llamar la atención | Administrador |
| Egreso registrado minutos antes del cierre | Egreso de "cuadre" | Administrador |
| Ingreso sin origen identificable | Inflar el efectivo esperado | Administrador |
| Venta en efectivo registrada como tarjeta, transferencia, cheque o plataforma | El efectivo no entra a la caja | Contador |
| Venta con tarjeta, transferencia o plataforma **sin referencia** | Cobro no verificable | Contador |
| **Referencia repetida** en dos ventas distintas | La misma transacción usada dos veces | Contador |
| **Referencia que no existe** en el estado de cuenta o en la plataforma | Venta sin dinero real detrás | Contador |
| Cheque registrado y **no depositado**, o devuelto por el banco | Venta dada por cobrada que no se cobró | Contador |
| Depósito (caja fuerte) registrado que no aparece en el conteo | Dinero que no llegó a la caja fuerte | Contador / administrador |
| Diferencia entre tickets de depósito y conteo físico de la caja fuerte | Faltante oculto en la caja fuerte | Contador / responsable de caja fuerte |
| Transferencia recibida sin firma del receptor | Faltante mal atribuido | Administrador |
| Turno cerrado con faltante **y** un egreso del mismo monto | Intento de justificar la salida | Administrador |
| Turno abierto y cerrado en pocos minutos | Turno de prueba o de "arreglo" | Administrador |
| Un usuario con diferencias repetidas | Problema de procedimiento o de conducta | Administrador |
| Despacho a crédito fuera del horario o sin cliente presente | Cargo a un cliente que no vino | Administrador |
| PIN compartido o sesión abierta en el POS | No hay responsable identificable | Administrador |
| **Cuenta de sobrantes y faltantes con saldo** | Turno descuadrado sin responsable asignado | Contador (ERP) |
| **Cuenta CAJA de un despachador con saldo** | Efectivo no entregado, o entrega no registrada | Contador (ERP) / Administrador |
| **Factura por cobrar vencida** (transferencia, cheque, crédito) | Cobro no confirmado o no gestionado | Contador (ERP) |
| **Total de tarjeta en el ERP distinto del lote del adquirente** | Venta cobrada por otro canal, o no registrada | Contador (ERP) |
| **Retiro de caja fuerte sin depósito bancario** | Efectivo fuera de la estación sin respaldo | Contador (ERP) / Administrador |

> **Quién ve la señal primero importa.** El administrador la ve en el POS **el mismo día**;
> el contador la ve en el ERP **al día siguiente**. La única que todavía permite preguntar
> "en caliente" al despachador es la del administrador (§3.1). Por eso su rutina diaria no
> es opcional.

### 5.2 Regla de atribución

Toda diferencia se atribuye **al turno donde se originó**, no al turno donde se
descubrió. Por eso:

- Un faltante de una transferencia es del **que no contó al recibir** (si contó y el
  conteo no coincidía con el ticket, el responsable es el que entregó: por eso **no se
  firma** hasta que cuadre, §2.2).
- Un egreso sin documento es del **turno que lo registró**.
- Una venta en efectivo registrada como tarjeta, transferencia o plataforma es del
  **turno que la cobró**.
- Un depósito a caja fuerte que no aparece en el conteo físico es del **turno que lo
  registró**, y lo detecta el conteo de la caja fuerte.
- **Una factura pertenece a quien la cobró** (§1.7). Si aparece cobrada por alguien que no
  la atendió —o cobrada en un turno que no era el del cobrador— es un hallazgo.

---

## §6 · Protocolo de actuación (primeros 60 minutos)

Cuando aparece una diferencia que no se explica:

**Minuto 0–10 · No confrontar, preservar evidencia**

1. **No** hablar con el despachador todavía.
2. Exportar los reportes del período a Excel: **Ventas**, **Turnos** y **Caja**.
3. Guardar los **tickets** físicos del turno (cierre, transferencias, egresos).

**Minuto 10–30 · Reconstruir el turno**

4. Revisar **Caja → Movimientos** del turno: tipo, monto, hora, observación.
5. Revisar las **transferencias** del turno (enviadas y recibidas) y sus tickets firmados.
6. Revisar las **ventas** del turno por forma de pago.
7. Identificar en qué momento exacto el efectivo esperado dejó de cuadrar.

**Minuto 30–50 · Revisar el patrón**

8. ¿Le pasó antes al mismo despachador? Exportar 30 días de **Turnos** y ordenar por
   diferencia.
9. ¿Otros turnos tienen el mismo tipo de diferencia? Si son varios, el problema puede
   ser del **procedimiento**, no de la persona.
10. ¿Los egresos tienen documento? ¿Los depósitos tienen ticket firmado y están en la
    caja fuerte?

**Minuto 50–60 · Decidir y dejar constancia**

11. Si hay indicio de fraude: **notificar a gerencia y al contador**, no resolverlo
    entre el administrador y el despachador.
12. **Avisar al contador el mismo día** para que la cuenta de sobrantes y faltantes **no se
    regularice** antes de cerrar el caso. La información llega al ERP con un día de
    desfase: si nadie avisa, el contador solo ve un saldo sin explicación.
13. Registrar el hallazgo por escrito: fecha, turno, monto, evidencia, personas.
14. Suspender el acceso del usuario **solo con autorización de gerencia**.
15. Si la diferencia se explica: dejarla documentada en el turno. **Explicar no es
    borrar.**

> **Principio:** un faltante explicado y documentado vale más que un faltante
> "resuelto" con un movimiento de caja. El segundo esconde el primero.

---

## §7 · Lo que el sistema NO controla hoy

Es importante que la estación lo sepa, para no confiar en algo que no existe:

| No existe hoy | Por eso lo cubre |
|---|---|
| Conteo declarado al cerrar el turno | La regla de entregar todo (§2.6) y la revisión de diferencias |
| Acuse de recibo firmado en el sistema | El ticket firmado en papel (§2.2) |
| Bloqueo de la cuenta tras intentos fallidos de PIN | La custodia personal del PIN (§3.5) |
| **Cierre de sesión por inactividad** | Cada despachador cierra sesión al salir (§2.1, §2.6); el administrador lo verifica (§3.5) |
| **Invalidación de la sesión al salir** | La sesión del equipo dura hasta 8 h aunque se cierre la app: por eso hay que **cerrar sesión**, no solo cerrar el turno |
| **Integración contable al ERP en tiempo real** | El desfase es de **un día**; el administrador controla el día en curso (§3.1, §4.1) |
| Conciliación automática del lote de tarjeta | El contador en el ERP (§4.6) |
| Verificación automática de referencias (transferencia, cheque, plataformas) | El despachador al cobrar (§2.3) y el contador al conciliar (§4.5, §4.6) |
| Conciliación de la caja fuerte | El responsable de la caja fuerte (§3.2) y el contador en el ERP (§4.7) |
| Dar de baja automáticamente las ventas por cobrar | El contador con el comprobante del cliente (§4.5) |
| Alertas automáticas de diferencias | La rutina diaria del administrador (§3.1) y la del contador (§4.2) |
| Registro de auditoría de accesos (IP, equipo) | El control de usuarios (§3.5) |
| Aprobación previa de egresos | La revisión diaria con documento (§3.2) |

---

## §8 · Anexos

### A. Checklist diario del despachador (imprimible)

```
INICIO DE SESIÓN
[ ] Entré con MI usuario y MI PIN (no el de un compañero)
[ ] El POS muestra MI nombre

APERTURA
[ ] No tengo otro turno abierto
[ ] Turno abierto en $0.00
[ ] Lecturas de medidores (si aplica)

DURANTE EL TURNO
[ ] Conté y firmé la transferencia recibida
[ ] Cada venta con la forma de pago correcta
[ ] Cada egreso con documento y observación clara
[ ] Sin acumular efectivo: Depósito a Caja Fuerte cuando se alcanza el límite

CIERRE
[ ] 0 despachos pendientes de cobro
[ ] 0 despachos en curso en el surtidor
[ ] Conté todo el efectivo
[ ] Entregué TODO (transferencia al compañero o Depósito a Caja Fuerte)
[ ] Efectivo esperado en $0.00
[ ] Lecturas de cierre registradas
[ ] Ticket de cierre impreso y revisado
[ ] Si hay diferencia: avisé al administrador ANTES de cerrar

SALIDA
[ ] CERRÉ SESIÓN en el dispositivo
[ ] El POS volvió a la pantalla de inicio de sesión
```

### B. Formato de diferencia de caja

| Campo | |
|---|---|
| Fecha / hora | |
| Turno N° | |
| Despachador | |
| Efectivo esperado | |
| Efectivo entregado | |
| **Diferencia** | |
| Tipo | Sobrante / Faltante |
| Explicación del despachador | |
| Evidencia revisada | Movimientos · Transferencias · Ventas · Tickets |
| ¿Se identificó el origen? | Sí / No |
| Acción tomada | |
| Revisado por | |
| Fecha de cierre del caso | |

### C. Glosario de tipos de movimiento

| Tipo en el sistema | Nombre operativo | Efecto |
|---|---|---|
| `INCOME` | Ingreso | Suma al efectivo esperado |
| `EXPENSE` | Egreso | Resta |
| `DEPOSIT` | Depósito (Caja Fuerte) | Resta |
| `TRANSFER_OUT` | Transferencia enviada a un compañero | Resta |
| `TRANSFER_IN` | Transferencia recibida de un compañero | Suma |

> **Nota para el contador:** el reporte **Caja** permite filtrar por tipo, así que
> **Depósito**, **Ingreso**, **Egreso** y **Transferencia** se pueden revisar por separado.
> Un depósito a caja fuerte se respalda con el **ticket** que imprime el despachador al
> registrarlo, y se cruza con el **conteo de la caja fuerte** (§4.7).

### D. Calendario de controles

| Control | Frecuencia | Responsable | Evidencia |
|---|---|---|---|
| Movimientos de caja del día | Diario | Administrador | Reporte Caja exportado |
| Turnos con sobrante/faltante | Diario | Administrador | Reporte Turnos exportado |
| Conteo de caja fuerte | Diario | Responsable de caja fuerte | Conteo firmado + tickets de depósito |
| **Sesiones cerradas en los dispositivos al cambiar de turno** | Diario | Administrador | POS en pantalla de inicio de sesión |
| Depósito de caja fuerte al banco **+ aviso a contabilidad** | Diario | Administrador | Comprobante bancario |
| **Cuenta de sobrantes y faltantes en cero** | Diario (D+1) | Contador | ERP |
| **Cuentas CAJA de despachadores en cero** | Diario (D+1) | Contador | ERP |
| **Ventas por cobrar: transferencias y cheques** | Diario (D+1) | Contador | ERP + estado de cuenta |
| Conciliación de tarjeta | Diario / semanal | Contador | Lote del adquirente |
| Conciliación de plataformas externas | Semanal | Contador | Liquidación del proveedor |
| **Caja fuerte conciliada contra banco** | Semanal | Contador | Depósitos informados |
| Ageing de ventas por cobrar y crédito | Semanal | Contador | ERP |
| Cupos de crédito | Semanal | Administrador | Reporte de contratos |
| Facturación de sector público | Mensual | Contador | Facturas emitidas |
| Conciliación tributaria | Mensual | Contador | Declaraciones |
| Inventario de combustible | Mensual | Administrador | Galones vs compras |
| Revisión de usuarios y PIN | Mensual | Administrador | Lista de usuarios activos |

---

### E. Fórmulas de referencia del cuadre

**No se usan a diario**: el ERP las aplica automáticamente. Sirven para **auditar un turno
puntual** cuando una cuenta no cuadra.

**Efectivo esperado de un turno** (si entregó todo, debe ser **$0.00**):

```
Efectivo esperado = Caja inicial
                  + Ventas en efectivo
                  + Ingresos
                  + Transferencias recibidas
                  − Egresos
                  − Depósitos (Caja Fuerte)
                  − Transferencias enviadas
```

**Consolidado de efectivo** (las transferencias entre despachadores se cancelan entre sí):

```
Ventas en efectivo del día
  + Ingresos del día
  − Egresos del día
  − Depósitos a caja fuerte del día
  = Efectivo esperado del día

Efectivo esperado del día
  − Faltantes del día
  + Sobrantes del día
  = Efectivo que debe existir físicamente
    (gavetas de los turnos abiertos + caja fuerte)
```

**Caja fuerte** (conciliación acumulada, no por día suelto):

```
Saldo calculado = último conteo firmado
                + depósitos del período
                − retiros del período (depósitos al banco)
```

> ⚠️ **Día contable ≠ turno (§1.6).** Para **efectivo** se consolida por **turno** (o por
> la fecha en que se registró cada movimiento). Para **ventas** se consolida por **fecha de
> la factura**. Mezclar los dos criterios es lo que produce los totales que "no cuadran":
> un turno que abrió a las 22:00 y cerró a las 06:00 es **un solo turno**, pero sus ventas
> pertenecen a la fecha en que se facturaron.

---

### F. Conteo ciego de caja (posición oculta)

Modo de operación en el que **el despachador no ve el efectivo esperado** mientras el turno
está abierto. **El POS nació así**: en su primera versión no se mostraba la posición en
efectivo. Se habilitó después, **a pedido de los administradores**, que querían saber cuánto
tenían en caja para depositar. Este anexo documenta el modo original, con sus ventajas y sus
costos, para que **cada estación decida** si lo usa.

#### F.1 Cómo funciona

1. El despachador **cuenta su efectivo** y ese es su número.
2. **No consulta el sistema** para decidir cuánto entregar (transferencia o depósito a caja
   fuerte): entrega **lo que contó**.
3. Al cerrar, **el sistema calcula la diferencia** y la registra:
   - entregó **menos** de lo esperado → **faltante**
   - entregó **más** de lo esperado → **sobrante**
4. El resultado queda impreso en el ticket de cierre, con nombre y hora.

> **La clave no es "esconder un número": es que el monto se declare contando, no copiando.**
> Si el sistema autocompleta el monto de la entrega, el modo no sirve: el despachador vuelve
> a entregar exactamente lo que el sistema dice y el sobrante desaparece otra vez.

#### F.2 Qué problema resuelve

Es el **único** control que cierra el hueco del **sobrante no declarado**:

> El sistema dice que hay $100. El despachador tiene $105 (por un vuelto mal entregado o un
> cobro de más). Hoy **lee el número y transfiere $100**: cierra en **$0 y cuadrado**, y se
> queda con los $5 sin dejar rastro.

Con la posición oculta eso no se puede apuntar: si entrega de más, **sobrante**; si entrega
menos, **faltante**. En los dos casos, un renglón con su nombre.

#### F.3 Ventajas

| Ventaja | Por qué |
|---|---|
| **Cierra el único hueco sin rastro** | Cualquier diferencia entre lo contado y lo esperado queda registrada en el cierre |
| **Convierte la fidelidad en responsabilidad del despachador** | Ya no es "copiar el número", es "contar el dinero", que es su trabajo |
| **Detecta errores de terceros el mismo día** | Una transferencia mal declarada por un compañero aparece como sobrante o faltante con nombre |
| **Es medible** | Los **sobrantes por cada 100 turnos** antes y después del cambio cuantifican cuánto se estaba quedando |
| **Se defiende ante una auditoría** | Es una práctica estándar de retail (blind count), no una desconfianza inventada |
| **No cuesta dinero** | Es una decisión operativa; no requiere hardware ni software nuevo para operar |
| **Es reversible** | Se puede activar y desactivar por estación, sin tocar el resto del proceso |

#### F.4 Desventajas y riesgos

| Desventaja | Qué implica |
|---|---|
| **Se pierde el autochequeo** | Hoy el despachador ve "el sistema dice 100 y tengo 105" y corrige **durante** el turno; sin ver, lo descubre al cerrar |
| **Aumenta la fricción al cierre** | Hay que contar siempre, y un conteo mal hecho genera una diferencia real |
| **Agrava el error ajeno** | Si un compañero le declaró una transferencia de más, el faltante cae en el receptor y se descubre **tarde** |
| **Requiere acuse de recibo** | Si el receptor no cuenta al recibir, el conteo ciego **castiga al honesto** (por eso §2.2 no es opcional en este modo) |
| **Sube el número de diferencias** | Van a aparecer más sobrantes y faltantes registrados. **Eso no es un empeoramiento: es lo que estaba oculto** |
| **Es incómodo para el despachador** | Se percibe como desconfianza; si no se explica bien, genera resistencia |
| **A medias es peor que nada** | Si una sola pantalla sigue mostrando el saldo, el modo es teatro y da **falsa sensación de control** |
| **No detiene al que hace números** | Quien conoce sus ventas puede reconstruir el esperado sumando. Es **fricción, no un muro** |
| **Depende de que alguien revise** | Un sobrante registrado sin revisión no corrige conducta |

#### F.5 Para que no sea teatro: las cuatro puertas

Con el modo activo, el efectivo esperado **no puede aparecer** por ninguna de estas vías:

| Vía | Qué se hace |
|---|---|
| Pantalla de **saldo en caja** | Se muestra solo "turno abierto", sin monto |
| **Consulta del saldo del turno** | Responde sin el monto esperado |
| **Listado de movimientos** | No muestra el saldo acumulado por movimiento |
| **Alerta de límite de efectivo** | Se conserva **sin monto** (solo avisa que se alcanzó el límite para hacer el depósito) |

El saldo se muestra **después del cierre**, en el ticket, junto con la diferencia.

#### F.6 Cómo se activa

**La decisión es del administrador de la estación.** No es una regla general del sistema.

1. **Decisión escrita** del administrador (fecha, estación, motivo).
2. **Comunicación al personal** antes del primer turno: qué cambia, qué **no** cambia, y por
   qué el sobrante ya no es "suerte" sino un renglón a explicar.
3. **Medición de partida**: sobrantes y faltantes de los últimos 30 días (cantidad y monto).
4. **Puesta en marcha**, con acuse de recibo de transferencias obligatorio (§2.2).
5. **Revisión a las 2 semanas**: comparar sobrantes por cada 100 turnos.

**Dos formas de activarlo:**

| Modo | Qué es | Disponibilidad |
|---|---|---|
| **Por disciplina** | El saldo sigue visible, pero la regla es **contar y no copiar**. El administrador la exige y la revisa | **Disponible hoy**, sin desarrollo |
| **Por sistema** | El saldo se oculta mientras el turno está abierto y el monto se teclea siempre | **Pendiente de desarrollo**; es el único modo que es un control, no una norma |

> **Recomendación:** empezar por el modo disciplina durante un período corto, medir. Si la
> estación lo sostiene, pasar al modo sistema. **Lo que no funciona es declarar el modo y
dejar las pantallas como están.**

#### F.7 Qué NO resuelve

- No evita que un egreso inventado tape un faltante (§3.2): ese control es del administrador.
- No evita registrar efectivo como tarjeta o transferencia (§2.3): ese control es del
  contador.
- No evita la suplantación con el PIN de un compañero (§3.5).
- No vuelve honesto a nadie: **solo garantiza que la diferencia deje rastro**.

---

*Documento operativo. Se actualiza en el **mismo commit** de cualquier cambio que afecte caja, turnos,
formas de pago o cierre (ver «Documentación viva» en `AGENTS.md`).*

*Referencias técnicas: `docs/CUADRE_CAJA.md` (fórmulas y consultas), `docs/FORMAS_DE_PAGO.md`
(semántica de formas de pago) y `docs/CONTROL_SESION_TURNOS.md` (mejoras de sesión y turnos
**propuestas**, aún no implementadas).*
