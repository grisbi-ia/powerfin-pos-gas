"""Seed de la sucursal NEOGUAYAS NARANJAL — topología levantada en campo.

Datos de topología verificados el 2026-11-25/26 contra la consola Wayne Synergy
(`192.168.0.20`) levantando cada pistola y leyendo `ST=CALLING` con `HO` y `GR`.

Uso (base local, nunca producción):

    cd pos_backend && source venv/bin/activate
    DATABASE_NAME=powerfin_gas_naranjal python seed_naranjal.py

Notas:
- Los PRECIOS son los vigentes al 2026-11-26 leídos de la consola. NO se comparan ni
  se copian de otra sucursal: cada estación tiene los suyos y cambian mes a mes.
- Key49 / SRI quedan DESHABILITADOS a propósito (es una base local de pruebas) y
  `sri_environment = 1` (pruebas).
- Datos marcados `# CONFIRMAR` son supuestos heredados de la empresa, no verificados.
"""

import asyncio

from sqlalchemy import delete, select

from app.database import async_session
from app.models import (
    CompanyInfo,
    Dispenser,
    DispatchType,
    EmissionPoint,
    Grade,
    Hose,
    PaymentMethod,
    PriceList,
    PriceListItem,
    Product,
    ProductCategory,
    Role,
    SystemConfig,
    TaxType,
    User,
)

# ─────────────────────────────────────────────────────────────
# Topología real (verificada en campo)
#   COM40 → armario 1 → pumps 1-2  → diésel (1 pistola por lado)
#   COM41 → armario 2 → pumps 3-4  → SUPER + EXTRA-ECO (2 por lado)
#   COM42 → armario 3 → pumps 5-6  → EXTRA-ECO + DIESEL (2 por lado)
#   Convención: side A = lado izquierdo, B = lado derecho (visto desde la isla)
# ─────────────────────────────────────────────────────────────
HOSES = [
    # (dispenser_id, side, fusion_pump_id, fusion_hose_id, grade_id)
    (1, "A", 1, 1, "DIESEL"),
    (1, "B", 2, 1, "DIESEL"),
    (2, "A", 3, 1, "SUPER"),
    (2, "A", 3, 2, "ECO_PAIS"),
    (2, "B", 4, 1, "SUPER"),
    (2, "B", 4, 2, "ECO_PAIS"),
    (3, "A", 5, 1, "ECO_PAIS"),
    (3, "A", 5, 2, "DIESEL"),
    (3, "B", 6, 1, "ECO_PAIS"),
    (3, "B", 6, 2, "DIESEL"),
]

# Precios vigentes al 2026-11-26 (leídos de la consola de Naranjal)
PRICES = {"DIESEL": 3.063, "SUPER": 5.489, "ECO_PAIS": 3.124}


async def seed():
    async with async_session() as db:
        # ── Idempotencia: si ya hay datos, no duplicar ────────────────────
        existing = (await db.execute(select(CompanyInfo))).scalars().first()
        if existing:
            print("La base ya tiene company_info — abortando para no duplicar.")
            return

        # ── System config ────────────────────────────────────────────────
        # Key49 / SRI OFF: base local de pruebas, no debe emitir comprobantes.
        db.add_all([
            SystemConfig(key="accounting_branch_code", value="001"),
            SystemConfig(key="default_currency", value="USD"),
            SystemConfig(key="fusion_bridge_url", value="http://127.0.0.1:8090"),
            SystemConfig(key="printer_policy", value="ASK"),
            SystemConfig(key="invoice_footer_message", value="Gracias por su compra"),
            SystemConfig(key="max_cash_in_hand", value="300"),
            SystemConfig(key="powerfin_system_provider_ruc", value="0190411826001"),
            # Mismas claves que PAUTE (15). Pendientes por desconocer el dato:
            #   cash_printer_ip  → IP de la impresora de caja de la estación
            #   key49_api_key    → secreto; no se carga mientras SRI esté apagado
            SystemConfig(key="cash_printer_port", value="9100"),
            SystemConfig(key="key49_base_url", value="https://key49.apx5.com/v1"),
            SystemConfig(key="key49_enabled", value="false"),
            SystemConfig(key="sri_monitor_enabled", value="false"),
            SystemConfig(key="sri_retry_enabled", value="false"),
            SystemConfig(key="sri_sync_enabled", value="false"),
        ])

        # ── Empresa ──────────────────────────────────────────────────────
        # CONFIRMAR: misma razón social/RUC que PAUTE; el establecimiento de
        # Naranjal y su punto de emisión SRI todavía no están definidos.
        db.add(CompanyInfo(
            ruc="0993230839001",
            name="NEOGUAYAS SA",
            commercial_name="NEOGUAYAS",
            address="NARANJAL",          # CONFIRMAR dirección exacta
            city="NARANJAL",             # CONFIRMAR
            province="GUAYAS",           # CONFIRMAR
            country="ECUADOR",
            phone="0984892781",          # CONFIRMAR (heredado de la empresa)
            email="dmarin@efc-consultores.com.ec",
            fiscal_regime="OBLIGADO A LLEVAR CONTABILIDAD",
            sri_environment=1,           # 1 = PRUEBAS (base local)
            emission_type=1,
            is_active=True,
        ))

        # ── Roles ────────────────────────────────────────────────────────
        db.add_all([
            Role(code="ADMIN", name="Administrador", permissions_json={"all": True}),
            Role(code="SUPERVISOR", name="Supervisor",
                 permissions_json={"sales": True, "reports": True, "close_shift": True}),
            Role(code="DISPATCHER", name="Despachador",
                 permissions_json={"sales": True, "close_shift": True}),
        ])
        await db.flush()

        # ── Usuarios (PIN 1234 — cambiar antes de operar) ────────────────
        import bcrypt
        pin_hash = bcrypt.hashpw(b"1234", bcrypt.gensalt()).decode()
        db.add_all([
            User(username="admin", pin_hash=pin_hash, name="Administrador",
                 role_id=1, accounting_cash_code="CAJA-001"),
            User(username="desp1", pin_hash=pin_hash, name="Despachador 1",
                 role_id=3, accounting_cash_code="CAJA-N01"),
            User(username="desp2", pin_hash=pin_hash, name="Despachador 2",
                 role_id=3, accounting_cash_code="CAJA-N02"),
        ])

        # ── Tipos de despacho (referencia OBLIGATORIA) ──────────────────
        # Sin estas filas, POST /api/pos/dispatches falla con
        # "Tipo de despacho inválido: SALE" (valida dispatch_type_code).
        # OJO: `CREDIT` debe tener dispatch_type_id = 2 (el código lo compara).
        db.add_all([
            DispatchType(code="SALE", name="Venta Normal",
                         requires_customer=True, affects_cash=True),
            DispatchType(code="CREDIT", name="Venta a Crédito",
                         requires_customer=True, affects_cash=False),
            DispatchType(code="CALIBRATION", name="Calibración",
                         requires_customer=False, affects_cash=False),
            DispatchType(code="TEST", name="Prueba",
                         requires_customer=False, affects_cash=False),
        ])

        # ── Impuestos y categorías ───────────────────────────────────────
        db.add_all([
            TaxType(code="IVA_15", name="IVA 15%", rate=0.15),
            TaxType(code="IVA_0", name="IVA 0%", rate=0.0),
            TaxType(code="ICE", name="ICE", rate=0.0),
        ])
        await db.flush()
        db.add_all([
            ProductCategory(code="FUEL", name="Combustibles", is_fuel=True),
            ProductCategory(code="OIL", name="Aceites y Lubricantes", is_fuel=False),
            ProductCategory(code="ADDITIVE", name="Aditivos", is_fuel=False),
            ProductCategory(code="AMBIENTAL", name="Ambientales", is_fuel=False),
        ])
        await db.flush()

        # ── Productos (combustibles de esta estación) ────────────────────
        db.add_all([
            Product(code="DIESEL", name="Diesel", category_id=1, unit="GAL",
                    base_price=PRICES["DIESEL"], tax_type_id=2, is_active=True),
            Product(code="SUPER", name="Gasolina Super", category_id=1, unit="GAL",
                    base_price=PRICES["SUPER"], tax_type_id=2, is_active=True),
            # CONFIRMAR código del grado 2: la consola lo llama "EXTRA-ECO".
            # Se usa ECO_PAIS para mantener consistencia con el catálogo existente.
            Product(code="ECO_PAIS", name="Eco País (Extra-Eco)", category_id=1, unit="GAL",
                    base_price=PRICES["ECO_PAIS"], tax_type_id=2, is_active=True),
        ])
        await db.flush()

        # ── Grados (su `code` es lo que se guarda en hoses.grade_id) ─────
        db.add_all([
            Grade(code="DIESEL", name="Diesel", product_id=1),
            Grade(code="SUPER", name="Gasolina Super", product_id=2),
            Grade(code="ECO_PAIS", name="Eco País", product_id=3),
        ])

        # ── Listas de precio ─────────────────────────────────────────────
        db.add_all([
            PriceList(code="STANDARD", name="Precio Normal", is_default=True),
            PriceList(code="VIP", name="Cliente VIP"),
            PriceList(code="EMPLOYEE", name="Empleados"),
            PriceList(code="FAMILY", name="Familia"),
        ])
        await db.flush()
        db.add_all([
            PriceListItem(price_list_id=1, product_id=1, unit_price=PRICES["DIESEL"]),
            PriceListItem(price_list_id=1, product_id=2, unit_price=PRICES["SUPER"]),
            PriceListItem(price_list_id=1, product_id=3, unit_price=PRICES["ECO_PAIS"]),
        ])

        # ── Formas de pago (placeholder, 3 básicas) ──────────────────────
        db.add_all([
            PaymentMethod(code="EFECTIVO", name="EFECTIVO", sri_code="01"),
            PaymentMethod(code="TARJETA", name="TARJETA CREDITO/DEBITO",
                          sri_code="19", requires_reference=True),
            PaymentMethod(code="CREDITO", name="CREDITO DIRECTO", sri_code="20"),
        ])

        # ── Punto de emisión (placeholder para pruebas locales) ──────────
        db.add(EmissionPoint(
            establishment="001", emission_point="001",
            current_sequential=1, sequential_start=1, sequential_end=999999999,
            doc_type="FACTURA", authorization_number="PENDIENTE",
        ))
        await db.flush()

        # ── Dispensadores: 3 armarios físicos ────────────────────────────
        # Sin impresoras asignadas todavía (no están en la red de la estación).
        db.add_all([
            Dispenser(emission_point_id=1, code="SURT-01", name="1 Diésel",
                      printer_port=9100, sort_order=1),
            Dispenser(emission_point_id=1, code="SURT-02", name="2 Súper / Eco",
                      printer_port=9100, sort_order=2),
            Dispenser(emission_point_id=1, code="SURT-03", name="3 Eco / Diésel",
                      printer_port=9100, sort_order=3),
        ])
        await db.flush()

        # ── Pistolas: 10, con el mapeo verificado ────────────────────────
        db.add_all([
            Hose(dispenser_id=d, side=s, fusion_pump_id=p,
                 fusion_hose_id=h, grade_id=g)
            for d, s, p, h, g in HOSES
        ])

        await db.commit()

    print("Seed NARANJAL aplicado.")

    # ── Verificación ─────────────────────────────────────────────────────
    async with async_session() as db:
        rows = (await db.execute(
            select(Dispenser.code, Hose.side, Hose.fusion_pump_id,
                   Hose.fusion_hose_id, Hose.grade_id)
            .join(Hose, Hose.dispenser_id == Dispenser.dispenser_id)
            .order_by(Hose.fusion_pump_id, Hose.fusion_hose_id)
        )).all()
        print(f"\n{'surtidor':10} {'lado':5} {'pump':5} {'pistola':8} grado")
        for code, side, pump, hose, grade in rows:
            print(f"{code:10} {side:5} {pump:<5} {hose:<8} {grade}")
        print(f"\nTotal pistolas: {len(rows)}")


if __name__ == "__main__":
    asyncio.run(seed())
