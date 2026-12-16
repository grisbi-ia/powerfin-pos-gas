#!/usr/bin/env python3
"""Correct the payment method (and reference) of an already-collected dispatch.

Why: the cashier picks the wrong button (e.g. EFECTIVO when the customer actually
paid by transfer). The money is not in the drawer, so the shift would close with a
shortage. The payment lives in exactly one place — `dispatch_payments` — and that
same row feeds the cash drawer (`payment_method_id == 1` = cash), the shift closing
ticket, the reprint and the Key49 payload. Fixing it here fixes all of them.

What it does NOT do: it never re-issues or cancels the SRI invoice. If the invoice
was already authorized, the document at the SRI keeps the payment method that was
sent at collect time; only a credit note (issued from the ERP) can change that.
The script warns loudly when the dispatch is already invoiced.

Safety
------
* Dry-run by default; `--apply` writes.
* Before writing, dumps the current `dispatch_payments` rows to a CSV backup under
  `~/.powerfin_backups/` (persistent, NOT /tmp).
* Refuses: CANCELLED dispatches, dispatches that are not COLLECTED, unknown or
  inactive payment methods, a method that requires a reference with no reference,
  and a target method equal to the current one (nothing to do).
* Idempotent: re-running with the same values is a no-op.

Connection: pass `--dsn` or export the usual libpq variables
(`PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD`).

Usage
-----
    cd pos_backend && source venv/bin/activate

    # Naranjal (dry-run, read-only)
    PGPASSWORD='...' python ../scripts/fix_payment_method.py \\
        --sequential 002-201-000000133 \\
        --method-code TRANSFERENCIA --reference 63554178

    # Apply after reviewing the dry-run
    ... --apply
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import os
from datetime import datetime, timedelta, timezone

DEFAULT_BACKUP_DIR = os.path.expanduser("~/.powerfin_backups")
# Ecuador timezone (UTC-5) — same constant as app/config.py.
ECUADOR_TZ = timezone(timedelta(hours=-5))


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    target = p.add_mutually_exclusive_group(required=True)
    target.add_argument("--sequential", help="dispatches.sequential_number (exact)")
    target.add_argument("--dispatch-id", type=int, help="dispatches.dispatch_id")
    p.add_argument("--method-code", required=True,
                   help="payment_methods.code of the target method (e.g. TRANSFERENCIA)")
    p.add_argument("--reference", default=None,
                   help="Reference / voucher number stored in reference_code")
    p.add_argument("--apply", action="store_true", help="Actually write (default: dry-run)")
    p.add_argument("--dsn", default=None,
                   help="postgresql://user:pass@host:port/db (default: libpq env vars)")
    p.add_argument("--backup-dir", default=DEFAULT_BACKUP_DIR)
    return p.parse_args()


async def main() -> int:
    args = _parse_args()

    import asyncpg

    kwargs = {"dsn": args.dsn} if args.dsn else {}

    conn = await asyncpg.connect(**kwargs)
    try:
        # 1) Locate the dispatch.
        if args.sequential:
            rows = await conn.fetch(
                "SELECT * FROM dispatches WHERE sequential_number = $1", args.sequential
            )
        else:
            rows = await conn.fetch(
                "SELECT * FROM dispatches WHERE dispatch_id = $1", args.dispatch_id
            )

        print(f"=== Corregir forma de pago — {'APPLY' if args.apply else 'DRY-RUN'} ===")
        if len(rows) != 1:
            print(f"ABORT: se esperaba 1 despacho y se encontraron {len(rows)}.")
            for r in rows:
                print(f"  #{r['dispatch_id']} {r['order_id']} {r['sequential_number']}")
            return 2

        d = rows[0]
        print(f"Despacho  #{d['dispatch_id']} · {d['order_id']} · "
              f"sec={d['sequential_number']} · ${float(d['total'] or 0):,.2f}")
        print(f"Estado    {d['status']} · sri_status={d['sri_status']} · "
              f"key49_invoice_id={d['key49_invoice_id']} · shift={d['shift_id']}")
        created = d["created_at"].astimezone(ECUADOR_TZ)
        print(f"Creado    {created:%Y-%m-%d %H:%M} (Ecuador)")

        if d["status"] == "CANCELLED":
            print("\nABORT: el despacho está CANCELLED.")
            return 2
        if d["status"] != "COLLECTED":
            print(f"\nABORT: el despacho está {d['status']}, no COLLECTED "
                  "(todavía no se ha cobrado).")
            return 2

        # 2) Current payments.
        pays = await conn.fetch(
            "SELECT dp.payment_id, dp.payment_method_id, pm.code, pm.name, pm.sri_code, "
            "       dp.amount, dp.reference_code "
            "FROM dispatch_payments dp "
            "JOIN payment_methods pm USING (payment_method_id) "
            "WHERE dp.dispatch_id = $1 ORDER BY dp.payment_id",
            d["dispatch_id"],
        )
        print("\nPago(s) registrado(s):")
        for p in pays:
            print(f"  #{p['payment_id']} · {p['code']} {p['name']} (SRI {p['sri_code']}) · "
                  f"${float(p['amount'] or 0):,.2f} · ref={p['reference_code'] or '-'}")

        # 3) Target method.
        # Stations name these differently (`47505445` in Naranjal, `TRANSFERENCIA`
        # elsewhere), so resolve by code first and fall back to the name.
        tm = await conn.fetchrow(
            "SELECT payment_method_id, code, name, sri_code, is_active, "
            "       is_counter_payment, credit_contract_type, requires_reference "
            "FROM payment_methods WHERE upper(code) = upper($1) "
            "   OR upper(name) = upper($1) "
            "ORDER BY (upper(code) = upper($1)) DESC, payment_method_id LIMIT 1",
            args.method_code,
        )
        if tm is None:
            print(f"\nABORT: no existe la forma de pago code/name={args.method_code}.")
            return 2
        print(f"\nDestino   {tm['code']} {tm['name']} (SRI {tm['sri_code']}) · "
              f"id={tm['payment_method_id']} · active={tm['is_active']} · "
              f"requires_reference={tm['requires_reference']}")
        if not tm["is_active"]:
            print("\nABORT: la forma de pago destino está inactiva.")
            return 2
        if tm["credit_contract_type"]:
            print(f"\nABORT: {tm['code']} es una forma de pago de crédito "
                  f"({tm['credit_contract_type']}); no se usa para corregir un cobro.")
            return 2
        if tm["requires_reference"] and not args.reference:
            print(f"\nABORT: {tm['code']} exige referencia (usa --reference).")
            return 2
        if args.reference and len(args.reference) > 100:
            print("\nABORT: la referencia supera los 100 caracteres de la columna.")
            return 2

        already = all(p["payment_method_id"] == tm["payment_method_id"] for p in pays)
        if already:
            print("\nNada que hacer: todas las filas ya usan esa forma de pago.")
            return 0
        if len(pays) > 1:
            print(f"\nAVISO: el despacho tiene {len(pays)} pagos (pago mixto). "
                  "Se reasignará TODOS al método destino y se conservarán los montos.")

        # 4) Cash impact on the shift (payment_method_id == 1 = cash).
        shift_id = d["shift_id"]
        before = await _expected_cash(conn, shift_id)
        delta_cash = 0.0
        for p in pays:
            if p["payment_method_id"] == 1 and tm["payment_method_id"] != 1:
                # Money leaves the drawer: the sale was never cash.
                delta_cash -= float(p["amount"] or 0)
            elif p["payment_method_id"] != 1 and tm["payment_method_id"] == 1:
                delta_cash += float(p["amount"] or 0)
        after = None if before is None else round(before + delta_cash, 2)
        if before is not None:
            print(f"\nTurno {shift_id}: efectivo esperado {before:,.2f} -> "
                  f"{after:,.2f} (delta {delta_cash:+,.2f})")
            st = await conn.fetchrow(
                "SELECT status FROM shifts WHERE shift_id = $1", shift_id
            )
            if st and st["status"] != "OPEN":
                print("  AVISO: el turno ya está CLOSED; el cierre impreso y el "
                      "sobrante/faltante registrado NO cambian (quedará desfase histórico).")

        # 5) SRI warning.
        if d["sri_status"] in ("AUTHORIZED", "NOTIFIED", "SENT", "SIGNED", "CREATED"):
            print("\n" + "!" * 72)
            print("AVISO FISCAL: la factura ya fue enviada/authorizada por el SRI.")
            print("Se corrige SOLO la base local (caja, cierre, reimpresión, reportes).")
            print("El comprobante autorizado conserva la forma de pago enviada al cobrar;")
            print("cambiarla en el SRI requiere nota de crédito (se emite desde el ERP).")
            print("!" * 72)

        if not args.apply:
            print("\nDRY-RUN: no se escribió nada. Repetir con --apply.")
            return 0

        # 6) Backup.
        os.makedirs(args.backup_dir, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = os.path.join(
            args.backup_dir, f"forma_pago_dispatch{d['dispatch_id']}_{stamp}.csv"
        )
        with open(backup_path, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(pays[0].keys())
            for p in pays:
                w.writerow(list(p.values()))
        print(f"\nRespaldo: {backup_path} ({len(pays)} fila(s))")

        # 7) Apply inside one transaction.
        async with conn.transaction():
            for p in pays:
                await conn.execute(
                    "UPDATE dispatch_payments SET payment_method_id = $1, "
                    "reference_code = $2 WHERE payment_id = $3",
                    tm["payment_method_id"],
                    args.reference,
                    p["payment_id"],
                )

        after_rows = await conn.fetch(
            "SELECT dp.payment_id, pm.code, pm.name, pm.sri_code, dp.amount, "
            "       dp.reference_code "
            "FROM dispatch_payments dp JOIN payment_methods pm USING (payment_method_id) "
            "WHERE dp.dispatch_id = $1 ORDER BY dp.payment_id",
            d["dispatch_id"],
        )
        print("\nEstado tras el cambio:")
        for p in after_rows:
            print(f"  #{p['payment_id']} · {p['code']} {p['name']} (SRI {p['sri_code']}) · "
                  f"${float(p['amount'] or 0):,.2f} · ref={p['reference_code'] or '-'}")
        final_cash = await _expected_cash(conn, shift_id)
        if final_cash is not None:
            print(f"Turno {shift_id}: efectivo esperado ahora {final_cash:,.2f}")
        return 0
    finally:
        await conn.close()


async def _expected_cash(conn, shift_id) -> float | None:
    """Expected cash in the drawer, mirroring _compute_shift_summary (shifts.py)."""
    row = await conn.fetchrow(
        """
        SELECT (SELECT opening_cash FROM shifts WHERE shift_id = $1) AS opening,
               (SELECT coalesce(sum(dp.amount), 0) FROM dispatch_payments dp
                  JOIN dispatches d USING (dispatch_id)
                 WHERE d.shift_id = $1 AND d.status = 'COLLECTED'
                   AND dp.payment_method_id = 1) AS sales_cash,
               (SELECT coalesce(sum(amount), 0) FROM cash_movements
                 WHERE shift_id = $1 AND type = 'INCOME') AS income,
               (SELECT coalesce(sum(amount), 0) FROM cash_movements
                 WHERE shift_id = $1 AND type = 'TRANSFER_IN') AS transf_in,
               (SELECT coalesce(sum(amount), 0) FROM cash_movements
                 WHERE shift_id = $1 AND type = 'EXPENSE') AS expense,
               (SELECT coalesce(sum(amount), 0) FROM cash_movements
                 WHERE shift_id = $1 AND type = 'DEPOSIT') AS deposits,
               (SELECT coalesce(sum(amount), 0) FROM cash_movements
                 WHERE shift_id = $1 AND type = 'TRANSFER_OUT') AS transf_out,
               (SELECT coalesce(sum(amount), 0) FROM cash_movements
                 WHERE shift_id = $1 AND type = 'SAFE_DROP') AS safe_drops
        """,
        shift_id,
    )
    if row is None or row["opening"] is None:
        return None
    return round(
        float(row["opening"]) + float(row["sales_cash"]) + float(row["income"])
        + float(row["transf_in"]) - float(row["expense"]) - float(row["deposits"])
        - float(row["transf_out"]) - float(row["safe_drops"]),
        2,
    )


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
