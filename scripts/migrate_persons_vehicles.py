#!/usr/bin/env python3
"""Migración de personas y vehículos desde el Excel del ERP → POS Backend.

Fuente: un .xlsx con dos hojas:
  · `clientes`  : PERSON_ID | IDENTIFICACION | LEN | TIPO | NOMBRE | GENERO |
                  FECHA_NACIMIENTO | ESTADO_CIVIL | DOMICILIO | TELEFONO | EMAIL
  · `vehiculos` : PLACA | CANTIDAD | IDENTIFICACION_PERSONA

Decisiones (ver docs/MIGRACION_CLIENTES.md):
  · `LEN` (CED/RUC) → `persons.id_type`; `IDENTIFICACION` → `id_number`.
  · `EMAIL` placeholder (`sin-correo@powerfin.xyz`) → NULL: ese campo viaja en la
    factura del SRI y un correo falso es peor que ninguno.
  · `TELEFONO` `S/N` → NULL.
  · Filas sin identificación (12, completamente vacías) → se omiten.
  · Identificaciones duplicadas → se migra **una** (la de menor PERSON_ID) y sus
    vehículos quedan colgados de esa persona (los vehículos referencian la
    identificación, no el PERSON_ID).
  · Vehículos cuya identificación no existe en `clientes` → se omiten y se
    reportan (no se inventan personas).
  · `GENERO` / `FECHA_NACIMIENTO` / `ESTADO_CIVIL` / `PERSON_ID` / `TIPO` no
    tienen columna destino: no se migran.

Idempotente: upsert por `(id_type, id_number)` para personas y por `plate` para
vehículos (`ON CONFLICT DO NOTHING`), así se puede volver a correr sin duplicar.

Uso (desde pos_backend con su venv, que tiene openpyxl + psycopg2):

    source pos_backend/venv/bin/activate
    DATABASE_HOST=... DATABASE_PASSWORD=... \\
      python scripts/migrate_persons_vehicles.py --file clientes.xlsx            # dry-run
    DATABASE_HOST=... DATABASE_PASSWORD=... \\
      python scripts/migrate_persons_vehicles.py --file clientes.xlsx --apply    # escribe
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
from datetime import datetime
from pathlib import Path

import openpyxl
import psycopg2
from psycopg2.extras import execute_values

# ── Configuración ──────────────────────────────────────────────────────

PLACEHOLDER_EMAILS = {"sin-correo@powerfin.xyz"}
PLACEHOLDER_PHONES = {"s/n", "sn", "n/a", "na", "-"}
DEFAULT_PRICE_LIST_ID = 1  # STANDARD

# Los dos únicos tipos del archivo. `LEN` ya trae el código: CED / RUC.
ALLOWED_ID_TYPES = {"CED", "RUC"}


def norm(value) -> str:
    """Texto limpio; None → ''."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    return str(value).strip()


def upper(value) -> str:
    return norm(value).upper()


def norm_plate(value) -> str:
    """Placa normalizada igual que el POS: sin espacios, en mayúsculas."""
    return norm(value).replace(" ", "").upper()


def clean_email(value) -> str | None:
    email = norm(value)
    if not email or email.lower() in PLACEHOLDER_EMAILS:
        return None
    return email


def clean_phone(value) -> str | None:
    phone = norm(value)
    if not phone or phone.lower() in PLACEHOLDER_PHONES:
        return None
    return phone


# ── Lectura del Excel ──────────────────────────────────────────────────

def read_clients(path: Path) -> tuple[list[dict], list[dict]]:
    """Devuelve (personas_unicas, duplicados_omitidos)."""
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    rows = list(wb["clientes"].iter_rows(values_only=True))
    header, data = rows[0], rows[1:]

    idx = {name: i for i, name in enumerate(header)}
    required = ("IDENTIFICACION", "LEN", "NOMBRE")
    missing = [c for c in required if c not in idx]
    if missing:
        sys.exit(f"✖ Faltan columnas en 'clientes': {missing}")

    by_key: dict[tuple[str, str], dict] = {}
    duplicates: list[dict] = []
    skipped_empty = 0
    skipped_type = 0

    for row in data:
        ident = norm(row[idx["IDENTIFICACION"]])
        id_type = upper(row[idx["LEN"]])
        name = norm(row[idx["NOMBRE"]])

        if not ident and not name:
            skipped_empty += 1
            continue
        if id_type not in ALLOWED_ID_TYPES:
            skipped_type += 1
            continue

        person = {
            "person_id_erp": norm(row[idx["PERSON_ID"]]) if "PERSON_ID" in idx else "",
            "id_type": id_type,
            "id_number": ident.upper(),
            "name": name,
            "address": norm(row[idx["DOMICILIO"]]) if "DOMICILIO" in idx else None,
            "phone": clean_phone(row[idx["TELEFONO"]]) if "TELEFONO" in idx else None,
            "email": clean_email(row[idx["EMAIL"]]) if "EMAIL" in idx else None,
        }

        key = (person["id_type"], person["id_number"])
        existing = by_key.get(key)
        if existing is None:
            by_key[key] = person
        else:
            # Se migra UNO: el de menor PERSON_ID (determinista entre corridas)
            duplicates.append(person)
            try:
                if int(person["person_id_erp"] or 0) < int(existing["person_id_erp"] or 0):
                    by_key[key] = person
            except ValueError:
                pass  # PERSON_ID no numérico: se conserva el primero

    print(f"  clientes leídas          : {len(data)}")
    print(f"  filas vacías omitidas    : {skipped_empty}")
    if skipped_type:
        print(f"  tipo de ID no soportado  : {skipped_type}")
    print(f"  duplicados omitidos      : {len(duplicates)}")
    print(f"  personas únicas          : {len(by_key)}")

    return list(by_key.values()), duplicates


def read_vehicles(path: Path) -> list[dict]:
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    rows = list(wb["vehiculos"].iter_rows(values_only=True))
    header, data = rows[0], rows[1:]
    idx = {name: i for i, name in enumerate(header)}

    for col in ("PLACA", "IDENTIFICACION_PERSONA"):
        if col not in idx:
            sys.exit(f"✖ Falta la columna '{col}' en 'vehiculos'")

    vehicles = []
    seen: set[str] = set()
    for row in data:
        plate = norm_plate(row[idx["PLACA"]])
        ident = norm(row[idx["IDENTIFICACION_PERSONA"]]).upper()
        if not plate or plate in seen:
            continue
        seen.add(plate)
        vehicles.append({"plate": plate, "id_number": ident})

    print(f"  vehículos leídos         : {len(data)}")
    print(f"  vehículos únicos         : {len(vehicles)}")
    return vehicles


# ── BD ─────────────────────────────────────────────────────────────────

def connect():
    dsn = dict(
        host=os.environ.get("DATABASE_HOST", "localhost"),
        port=os.environ.get("DATABASE_PORT", "5432"),
        dbname=os.environ.get("DATABASE_NAME", "powerfin_gas"),
        user=os.environ.get("DATABASE_USER", "postgres"),
        password=os.environ.get("DATABASE_PASSWORD", ""),
        connect_timeout=10,
    )
    conn = psycopg2.connect(**dsn)
    conn.autocommit = False
    return conn, dsn


def migrate(conn, persons: list[dict], vehicles: list[dict]) -> dict:
    stats = {"persons_inserted": 0, "persons_existing": 0,
             "vehicles_inserted": 0, "vehicles_existing": 0,
             "vehicles_orphan": 0}
    orphans: list[dict] = []

    def count(cur, table: str) -> int:
        cur.execute(f"SELECT count(*) FROM {table}")
        return cur.fetchone()[0]

    with conn.cursor() as cur:
        persons_before = count(cur, "persons")
        vehicles_before = count(cur, "vehicles")

        # ── Personas ────────────────────────────────────────────────
        # `execute_values` pagina, así que `cur.rowcount` solo refleja el
        # último lote: el conteo real se mide con COUNT antes/después.
        execute_values(
            cur,
            """
            INSERT INTO persons (id_type, id_number, name, address, phone, email,
                                 price_list_id, is_active)
            VALUES %s
            ON CONFLICT (id_type, id_number) DO NOTHING
            """,
            [
                (p["id_type"], p["id_number"], p["name"], p["address"] or None,
                 p["phone"], p["email"], DEFAULT_PRICE_LIST_ID, True)
                for p in persons
            ],
            page_size=1000,
        )
        stats["persons_inserted"] = count(cur, "persons") - persons_before

        # ── Mapa identificación → person_id ─────────────────────────
        cur.execute("SELECT id_type, id_number, person_id FROM persons")
        by_ident = {row[1]: row[2] for row in cur.fetchall()}
        stats["persons_existing"] = len(by_ident) - stats["persons_inserted"]

        # ── Vehículos ───────────────────────────────────────────────
        rows, skipped = [], []
        for v in vehicles:
            person_id = by_ident.get(v["id_number"])
            if not person_id:
                skipped.append(v)
                continue
            rows.append((v["plate"], person_id, None, None, True, False))

        execute_values(
            cur,
            """
            INSERT INTO vehicles (plate, person_id, price_list_id, billing_person_id,
                                  is_active, allow_container_sale)
            VALUES %s
            ON CONFLICT (plate) DO NOTHING
            """,
            rows,
            page_size=1000,
        )
        stats["vehicles_inserted"] = count(cur, "vehicles") - vehicles_before
        stats["vehicles_existing"] = len(rows) - stats["vehicles_inserted"]
        stats["vehicles_orphan"] = len(skipped)
        orphans = skipped

    return stats, orphans


# ── Main ───────────────────────────────────────────────────────────────

def main() -> None:
    ap = argparse.ArgumentParser(description="Migrar personas y vehículos del ERP.")
    ap.add_argument("--file", required=True, help="Ruta al .xlsx")
    ap.add_argument("--apply", action="store_true", help="Escribe en la BD (sin esto: dry-run)")
    ap.add_argument("--report", default="backups/vehiculos_sin_dueno.csv",
                    help="CSV de vehículos sin persona válida")
    args = ap.parse_args()

    path = Path(args.file).expanduser()
    if not path.exists():
        sys.exit(f"✖ No existe el archivo: {path}")

    print(f"══ MIGRACIÓN PERSONAS + VEHÍCULOS ══\narchivo: {path}\n")

    print("── Leyendo hojas ──")
    persons, duplicates = read_clients(path)
    vehicles = read_vehicles(path)

    conn, dsn = connect()
    print(f"\n── BD: {dsn['user']}@{dsn['host']}:{dsn['port']}/{dsn['dbname']} ──")

    try:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM persons")
            persons_before = cur.fetchone()[0]
            cur.execute("SELECT count(*) FROM vehicles")
            vehicles_before = cur.fetchone()[0]
        print(f"  personas antes           : {persons_before}")
        print(f"  vehículos antes          : {vehicles_before}")

        stats, orphans = migrate(conn, persons, vehicles)

        if args.apply:
            conn.commit()
            print("\n✅ COMMIT")
        else:
            conn.rollback()
            print("\n⚠  DRY-RUN — nada escrito (rollback). Usar --apply para ejecutar.")

        print("\n── Resultado ──")
        print(f"  personas insertadas      : {stats['persons_inserted']}")
        print(f"  personas ya existentes   : {stats['persons_existing']}")
        print(f"  vehículos insertados     : {stats['vehicles_inserted']}")
        print(f"  vehículos ya existentes  : {stats['vehicles_existing']}")
        print(f"  vehículos sin dueño      : {stats['vehicles_orphan']}")

        if args.apply:
            report = Path(args.report)
            report.parent.mkdir(parents=True, exist_ok=True)
            with report.open("w", newline="", encoding="utf-8") as fh:
                writer = csv.writer(fh)
                writer.writerow(["placa", "identificacion_persona", "motivo"])
                for v in orphans:
                    writer.writerow([v["plate"], v["id_number"],
                                     "identificación inexistente en clientes"])
            print(f"\n  reporte sin dueño        : {report}")

            if duplicates:
                dup_report = report.with_name("personas_duplicadas_omitidas.csv")
                with dup_report.open("w", newline="", encoding="utf-8") as fh:
                    writer = csv.writer(fh)
                    writer.writerow(["person_id_erp_omitido", "id_type", "id_number", "nombre"])
                    for d in duplicates:
                        writer.writerow([d["person_id_erp"], d["id_type"],
                                         d["id_number"], d["name"]])
                print(f"  reporte duplicados       : {dup_report}")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()
