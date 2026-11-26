#!/usr/bin/env python3
"""Prueba de preset controlada contra un Wayne Fusion/Synergy.

Autoriza UNA pistola de UN pump, escucha los eventos resultantes y (por defecto)
cancela el preset al terminar. Muestra los errores del Fusion en texto claro
(RES_GENERIC_ERROR / MSG=SSF_TRANS_ERR_*) en vez de ocultarlos.

Uso:
  python3 preset_test.py --pump 5 --hose 1                    # 1 galón
  python3 preset_test.py --pump 5 --hose 1 --ty MONEY --va 1.00
  python3 preset_test.py --pump 5 --hose 1 --keep             # no cancelar
  python3 preset_test.py --status                             # solo estado

OJO: el protocolo Fusion admite UNA sola conexión persistente.
Si FusionBridge está corriendo contra el mismo equipo, esto no va a responder.
"""
import argparse
import socket
import time

DEFAULT_IP = "192.168.0.20"
PORT = 3011


def build(event, params="", destination="", origin=""):
    body = f"2||POST|{event}|{destination}|{origin}|{params}|^"
    return f"{len(body):05d}|5|{body}"


def build_subscribe(event_pattern="ALL"):
    body = f"2||SUBSCRIBE|{event_pattern}||||^"
    return f"{len(body):05d}|5|{body}"


class Fusion:
    def __init__(self, ip):
        self.sock = socket.socket()
        self.sock.settimeout(1.0)
        self.sock.connect((ip, PORT))
        # Sin suscripción el Fusion NO emite eventos (ver MANDATORY_SUBSCRIPTIONS)
        self.send(build_subscribe("ALL"))

    def send(self, raw):
        self.sock.sendall(raw.encode("ascii"))

    def drain(self, seconds):
        """Lee lo que llegue durante `seconds` y devuelve los mensajes."""
        end = time.time() + seconds
        buf = b""
        while time.time() < end:
            try:
                chunk = self.sock.recv(65536)
                if not chunk:
                    break
                buf += chunk
            except socket.timeout:
                continue
        return [m.strip() for m in buf.decode("ascii", "replace").split("^") if m.strip()]

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


def parse(msg):
    parts = msg.split("|")
    if len(parts) < 6:
        return None, {}
    event = parts[5]
    params = {}
    for p in parts[9:]:
        if "=" in p:
            k, v = p.split("=", 1)
            params[k] = v
    return event, params


def show(msgs, debug=False, stamp=False):
    pump_state = {}
    for m in msgs:
        if debug:
            print(f"   RAW| {m}^")
        event, params = parse(m)
        if not event:
            continue
        if event.startswith("EVT_PUMP_STATUS_CHANGE_ID_"):
            pump = event.rsplit("_", 1)[-1]
            st = params.get("ST", "?")
            extra = " ".join(
                f"{k}={params[k]}" for k in ("SU", "HO", "PR", "PR_HO", "AM", "GR")
                if params.get(k)
            )
            prefix = time.strftime("[%H:%M:%S] ") if stamp else ""
            print(f"   {prefix}pump {pump}: ST={st} {extra}")
            pump_state[pump] = st
        elif event == "EVT_PUMP_NEW_TRANSACTION":
            print(
                f"   NEW_TRANSACTION SA={params.get('SA')} PM={params.get('PM')} "
                f"HO={params.get('HO')} VO={params.get('VO')} AM={params.get('AM')} "
                f"PU={params.get('PU')}"
            )
        elif event.startswith("RES_GENERIC_ERROR") or "MSG" in params:
            print(f"   ❌ {event} MSG={params.get('MSG', params)}")
        else:
            print(f"   · {event} {params if params else ''}")
    return pump_state


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ip", default=DEFAULT_IP)
    ap.add_argument("--pump", type=int)
    ap.add_argument("--hose", type=int, default=1)
    ap.add_argument("--ty", default="VOLUME", choices=["VOLUME", "MONEY"])
    ap.add_argument("--va", default="1.00", help="valor del preset (1.00 = 1 galón / $1)")
    ap.add_argument("--listen", type=float, default=8.0, help="segundos de escucha")
    ap.add_argument("--keep", action="store_true", help="no cancelar el preset al terminar")
    ap.add_argument("--status", action="store_true", help="solo consultar estado")
    ap.add_argument("--watch", type=float, default=0,
                    help="solo escuchar eventos N segundos (para levantar pistolas: ST=CALLING con HO y GR)")
    ap.add_argument("--debug", action="store_true", help="imprimir los mensajes crudos")
    args = ap.parse_args()

    if not args.pump and not args.status and not args.watch:
        ap.error("indicá --pump N (o usá --status / --watch)")

    f = Fusion(args.ip)
    print(f"conectado a {args.ip}:{PORT}")

    if args.watch:
        print(f"\n=== ESCUCHANDO {args.watch:.0f}s — levanten las pistolas una por una")
        print("   (se muestra HO = pistola y GR = grado reportados por el surtidor)\n")
        show(f.drain(args.watch), args.debug, stamp=True)
        f.close()
        return

    if args.status:
        f.send(build("REQ_PUMP_STATUS_ID_000"))
        show(f.drain(5), args.debug)
        f.close()
        return

    print(f"\n=== ESTADO PREVIO")
    f.send(build("REQ_PUMP_STATUS_ID_000"))
    show(f.drain(4), args.debug)

    preset = (
        f"TY={args.ty}|VA={args.va}|HO={args.hose}|LV=1|FTS=YES|"
        f"PAY_IN=DIAGNOSTICO=POWERFIN~PUMP={args.pump}"
    )
    raw = build(f"REQ_PUMP_PRESET_ID_{args.pump:03d}", preset)
    print(f"\n=== PRESET → pump {args.pump}, pistola {args.hose}")
    print(f"  {raw}")
    f.send(raw)

    print(f"\n=== EVENTOS ({args.listen:.0f}s)")
    state = show(f.drain(args.listen), args.debug)

    if not args.keep:
        print(f"\n=== CANCELAR preset")
        f.send(build(f"REQ_PUMP_CLEAR_PRESET_ID_{args.pump:03d}"))
        show(f.drain(4), args.debug)

    print(f"\n=== ESTADO FINAL")
    f.send(build("REQ_PUMP_STATUS_ID_000"))
    final = show(f.drain(4), args.debug)
    f.close()

    print("\n--- veredicto")
    if any(v == "AUTHORIZED" for v in state.values()):
        print("  ✅ PRESET ACEPTADO (Transaction Engine con parámetros válidos)")
    elif any(v == "ERROR" for v in state.values()):
        print("  ⚠️  algún pump quedó en ERROR — revisar comunicación")
    else:
        print("  ℹ️  no se vio AUTHORIZED; revisar las líneas de error de arriba")
    print(f"  pumps finales: {final}")


if __name__ == "__main__":
    main()
