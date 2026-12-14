"""Shift management — open, current, close."""

from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.config import ECUADOR_TZ
from app.database import get_db
from app.models import (
    CashMovement,
    Dispatch,
    DispatchPayment,
    MechanicalMeter,
    MeterReading,
    Shift,
)
from app.models.dispenser import Dispenser, Hose
from app.models.payment import PaymentMethod
from app.models.user import User
from app.services.money import money
from app.schemas import (
    CloseShiftRequest,
    CloseShiftResponse,
    MeterReadingItem,
    OpenShiftRequest,
    SaveMeterReadingsRequest,
    ShiftMeterPair,
    ShiftMeterReadingsResponse,
    ShiftResponse,
)

router = APIRouter(prefix="/api/pos/shifts", tags=["shifts"])


@router.get("", response_model=list)
async def list_shifts(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    limit: int = 10,
):
    """List current user's shifts (newest first)."""
    result = await db.execute(
        select(Shift)
        .where(Shift.user_id == current_user.user_id)
        .order_by(Shift.shift_id.desc())
        .limit(limit)
    )
    shifts = result.scalars().all()
    return [
        {
            "shift_id": s.shift_id,
            "status": s.status,
            "user_name": current_user.name,
            "opened_at": s.opened_at.isoformat() if s.opened_at else None,
            "closed_at": s.closed_at.isoformat() if s.closed_at else None,
            "opening_cash": float(s.opening_cash or 0),
        }
        for s in shifts
    ]


async def _save_meter_readings(
    db: AsyncSession,
    shift_id: int,
    readings: list[MeterReadingItem],
    reading_type: str,
    user_id: int,
) -> list[str]:
    """Save meter readings for a shift. Returns list of warning messages.

    Rules:
    - OPENING: write-once. If already exists, raises 409.
    - CLOSING: editable while shift is open. Updates updated_at.
    - Validates continuity: opening >= previous shift's closing (warning).
    """
    from datetime import datetime
    from decimal import Decimal, ROUND_HALF_UP
    from app.config import ECUADOR_TZ
    warnings: list[str] = []
    now = datetime.now(ECUADOR_TZ)
    TWO_DECIMALS = Decimal('0.01')

    for item in readings:
        # Quantize to exactly 2 decimal places (banker's rounding HALF_UP)
        value = item.reading_value.quantize(TWO_DECIMALS, rounding=ROUND_HALF_UP)
        existing = (await db.execute(
            select(MeterReading).where(
                MeterReading.meter_id == item.meter_id,
                MeterReading.shift_id == shift_id,
                MeterReading.reading_type == reading_type,
            )
        )).scalar_one_or_none()

        if reading_type == "OPENING" and existing is not None:
            raise HTTPException(
                status_code=409,
                detail=f"La lectura de apertura del medidor ID={item.meter_id} ya fue registrada "
                       f"({float(existing.reading_value):,.2f}) y no puede modificarse."
            )

        if reading_type == "CLOSING" and existing is not None:
            existing.reading_value = value
            existing.recorded_by = user_id
            existing.updated_at = now
        elif existing is None:
            db.add(MeterReading(
                meter_id=item.meter_id,
                shift_id=shift_id,
                reading_type=reading_type,
                reading_value=value,
                recorded_by=user_id,
            ))

        # Continuity validation for OPENING: compare with previous shift's CLOSING
        if reading_type == "OPENING":
            prev_closing = (await db.execute(
                select(MeterReading).join(
                    Shift, MeterReading.shift_id == Shift.shift_id
                ).where(
                    MeterReading.meter_id == item.meter_id,
                    MeterReading.reading_type == "CLOSING",
                    Shift.status == "CLOSED",
                    Shift.shift_id < shift_id,
                ).order_by(Shift.shift_id.desc()).limit(1)
            )).scalar_one_or_none()

            if prev_closing is not None:
                prev_val = float(prev_closing.reading_value)
                new_val = float(value)
                if new_val < prev_val:
                    warnings.append(
                        f"⚠️ Medidor ID={item.meter_id}: lectura de apertura ({new_val:,.2f}) "
                        f"es menor que el cierre del turno anterior ({prev_val:,.2f}). "
                        f"¿Es correcto?"
                    )

    await db.flush()
    return warnings


async def _build_meter_pairs(
    db: AsyncSession,
    shift_id: int,
) -> list[ShiftMeterPair]:
    """Build ShiftMeterPair list for a shift: opening + closing reading per meter."""
    # Get all active meters (we show all, even if no readings)
    meters = (await db.execute(
        select(MechanicalMeter).where(MechanicalMeter.is_active == True)
        .order_by(MechanicalMeter.dispenser_id, MechanicalMeter.sort_order)
    )).scalars().all()

    # Get all readings for this shift
    readings_result = (await db.execute(
        select(MeterReading).where(MeterReading.shift_id == shift_id)
    )).scalars().all()
    readings_map: dict[int, dict[str, MeterReading]] = {}
    for r in readings_result:
        readings_map.setdefault(r.meter_id, {})[r.reading_type] = r

    pairs = []
    for m in meters:
        open_r = readings_map.get(m.meter_id, {}).get("OPENING")
        close_r = readings_map.get(m.meter_id, {}).get("CLOSING")

        # Resolve display names
        dispenser_name = None
        grade_name = None
        hose_side = None

        if m.dispenser_id:
            d = await db.get(Dispenser, m.dispenser_id)
            if d:
                dispenser_name = d.name

        if m.meter_type == "PRODUCT" and m.grade_id:
            from app.models.product import Grade as GradeModel
            g = await db.get(GradeModel, m.grade_id)
            if g:
                grade_name = g.name
        elif m.meter_type == "HOSE" and m.hose_id:
            h = await db.get(Hose, m.hose_id)
            if h:
                hose_side = h.side
                from app.models.product import Grade as GradeModel
                g_result = await db.execute(
                    select(GradeModel).where(GradeModel.code == h.grade_id)
                )
                g = g_result.scalar_one_or_none()
                if g:
                    grade_name = g.name

        # Calculate reference price (use grade's default price)
        reference_price = None
        if grade_name:
            from app.models.product import Grade as GradeModel
            from app.models.pricing import PriceList, PriceListItem
            g_result = await db.execute(
                select(GradeModel).where(GradeModel.name == grade_name)
            )
            g = g_result.scalar_one_or_none()
            if g:
                from app.models.product import Product
                product = await db.get(Product, g.product_id)
                if product:
                    reference_price = float(product.base_price)

        open_val = open_r.reading_value if open_r else None
        close_val = close_r.reading_value if close_r else None
        diff = None
        ref_value = None
        if open_val is not None and close_val is not None:
            from decimal import Decimal
            diff = Decimal(str(close_val)) - Decimal(str(open_val))
            if reference_price is not None:
                ref_value = diff * Decimal(str(reference_price))

        pairs.append(ShiftMeterPair(
            meter_id=m.meter_id,
            meter_name=m.name,
            dispenser_name=dispenser_name,
            meter_type=m.meter_type,
            grade_name=grade_name,
            hose_side=hose_side,
            opening_reading=open_val,
            closing_reading=close_val,
            difference=diff,
            reference_price=reference_price,
            reference_value=ref_value,
        ))

    return pairs


@router.post("/open", response_model=ShiftResponse, status_code=201)
async def open_shift(
    body: OpenShiftRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Open a new shift for the authenticated user."""
    # Close any existing open shift for this user
    existing = await db.execute(
        select(Shift).where(
            Shift.user_id == current_user.user_id,
            Shift.status == "OPEN",
        )
    )
    for s in existing.scalars().all():
        s.status = "CLOSED"
        s.closed_at = datetime.now(ECUADOR_TZ)

    shift = Shift(
        user_id=current_user.user_id,
        opening_cash=float(body.opening_cash),
        status="OPEN",
    )
    db.add(shift)
    await db.flush()  # flush to get shift_id without committing

    # Save opening meter readings if provided
    warnings: list[str] = []
    if body.meter_readings:
        warnings = await _save_meter_readings(
            db, shift.shift_id, body.meter_readings, "OPENING", current_user.user_id
        )

    await db.commit()
    await db.refresh(shift)

    return ShiftResponse(
        shift_id=shift.shift_id,
        user_id=shift.user_id,
        user_name=body.user_name or current_user.name,
        opened_at=shift.opened_at,
        accounting_date=str(shift.accounting_date),
        status=shift.status,
        opening_cash=shift.opening_cash,
        warnings=warnings,
    )


@router.get("/current", response_model=ShiftResponse | None)
async def get_current_shift(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get the currently open shift for the authenticated user."""
    result = await db.execute(
        select(Shift).where(
            Shift.user_id == current_user.user_id,
            Shift.status == "OPEN",
        )
    )
    shift = result.scalar_one_or_none()
    if not shift:
        return None

    return ShiftResponse(
        shift_id=shift.shift_id,
        user_id=shift.user_id,
        user_name=current_user.name,
        opened_at=shift.opened_at,
        accounting_date=str(shift.accounting_date),
        status=shift.status,
        opening_cash=shift.opening_cash,
    )


@router.get("/{shift_id}/receipt-data", response_model=CloseShiftResponse)
async def get_shift_receipt_data(
    shift_id: int,
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """Get shift close receipt data for reprinting (any authenticated user).

    Only a CLOSED shift has a close receipt. An open shift has closed_at = NULL,
    which the response schema cannot represent (it used to raise a Pydantic
    ValidationError, i.e. a bare 500). Refuse explicitly instead.
    """
    result = await db.execute(select(Shift).where(Shift.shift_id == shift_id))
    shift = result.scalar_one_or_none()
    if not shift:
        raise HTTPException(status_code=404, detail="Turno no encontrado")

    if shift.status != "CLOSED" or shift.closed_at is None:
        raise HTTPException(
            status_code=409,
            detail=(
                "El turno sigue abierto: no hay recibo de cierre para reimprimir. "
                "Cierra el turno primero."
            ),
        )

    # Cashier name for the ticket (USUARIO). The shift belongs to its owner,
    # not necessarily to whoever presses close.
    from app.models.user import User as UserModel
    owner = (await db.execute(
        select(UserModel.name, UserModel.accounting_cash_code)
        .where(UserModel.user_id == shift.user_id)
    )).one_or_none()
    cashier_name = (owner.name if owner else "") or ""
    cashier_code = owner.accounting_cash_code if owner else None

    # Recompute financial summary from DB (same queries as close_shift)
    summary = await _compute_shift_summary(db, shift_id)

    # Read surplus/shortage from the shift record (set during close)
    surplus = float(shift.surplus or 0)
    shortage = float(shift.shortage or 0)

    meter_pairs = await _build_meter_pairs(db, shift_id)

    return CloseShiftResponse(
        shift_id=shift_id,
        closed_at=shift.closed_at,
        opened_at=shift.opened_at,
        opening_cash=shift.opening_cash,
        surplus=surplus,
        shortage=shortage,
        total_sales=round(summary["sales_cash"] + sum(n["total"] for n in summary["non_cash_sales"]), 2),
        total_volume=0,
        dispatch_count=summary["dispatch_count"],
        accounting_cash_code=cashier_code,
        cashier_name=cashier_name,
        accounting_branch_code=summary.get("branch_code"),
        cash_income=round(summary["income"], 2),
        cash_income_count=summary["income_count"],
        cash_expense=round(summary["expense"], 2),
        cash_expense_count=summary["expense_count"],
        cash_deposits=round(summary["deposits"], 2),
        cash_deposits_count=summary["deposit_count"],
        cash_transfers_out=round(summary["transfers_out"], 2),
        cash_transfers_out_count=summary["transfer_out_count"],
        cash_transfers_in=round(summary["transfers_recv_amount"], 2),
        cash_transfers_in_count=summary["transfers_recv_count"],
        cash_safe_drops=round(summary["safe_drops"], 2),
        cash_safe_drops_count=summary["safe_drop_count"],
        total_cash=summary["total_cash"],
        sales_cash=round(summary["sales_cash"], 2),
        sales_cash_count=summary["sales_cash_count"],
        non_cash_sales=summary["non_cash_sales"],
        meter_readings=meter_pairs,
    )


@router.post("/{shift_id}/close", response_model=CloseShiftResponse)
async def close_shift(
    shift_id: int,
    body: CloseShiftRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Close a shift with cash count and summary."""
    result = await db.execute(
        select(Shift).where(Shift.shift_id == shift_id)
    )
    shift = result.scalar_one_or_none()
    if not shift:
        raise HTTPException(status_code=404, detail="Turno no encontrado")

    # Guard: block close if there are uncollected (COMPLETED) dispatches
    pending_result = await db.execute(
        select(func.count()).select_from(Dispatch).where(
            Dispatch.shift_id == shift_id,
            Dispatch.status == "COMPLETED"
        )
    )
    pending_count = pending_result.scalar() or 0
    if pending_count > 0:
        raise HTTPException(
            status_code=409,
            detail=f"No puedes cerrar el turno: hay {pending_count} despacho(s) pendiente(s) de cobro. "
                   "Cobra o cancela todos los despachos antes de cerrar."
        )

    # Guard: block close while a dispatch is still authorised on the pump.
    # A fuelling sale can stay AUTHORIZED for a long time (nozzle badly seated,
    # phone lost, PAY_IN missing): closing the shift would leave the money
    # outside the cuadre because the dispatch would be collected afterwards.
    in_progress_result = await db.execute(
        select(func.count()).select_from(Dispatch).where(
            Dispatch.shift_id == shift_id,
            Dispatch.status == "AUTHORIZED"
        )
    )
    in_progress_count = in_progress_result.scalar() or 0
    if in_progress_count > 0:
        raise HTTPException(
            status_code=409,
            detail=f"No puedes cerrar el turno: hay {in_progress_count} despacho(s) en curso "
                   "(autorizado, sin cerrar en el surtidor). Asienta la pistola o cancela el "
                   "despacho antes de cerrar."
        )

    shift.status = "CLOSED"
    shift.closed_at = datetime.now(ECUADOR_TZ)

    # Save closing meter readings if provided
    if body.meter_readings:
        await _save_meter_readings(
            db, shift_id, body.meter_readings, "CLOSING", current_user.user_id
        )

    # Build financial summary
    summary = await _compute_shift_summary(db, shift_id)

    # Calculate surplus/shortage from expected balance. Single source of truth:
    # `_compute_shift_summary` adds transfers received exactly once.
    expected = summary["total_cash"]

    if expected > 0:
        shift.shortage = round(expected, 2)
        shift.surplus = 0
    elif expected < 0:
        shift.surplus = round(abs(expected), 2)
        shift.shortage = 0
    else:
        shift.surplus = 0
        shift.shortage = 0

    await db.commit()

    meter_pairs = await _build_meter_pairs(db, shift_id)

    from app.models.user import User as UserModel
    owner = (await db.execute(
        select(UserModel.name).where(UserModel.user_id == shift.user_id)
    )).one_or_none()

    return CloseShiftResponse(
        shift_id=shift_id,
        closed_at=shift.closed_at,
        opened_at=shift.opened_at,
        opening_cash=shift.opening_cash,
        surplus=shift.surplus or 0,
        shortage=shift.shortage or 0,
        total_sales=round(summary["sales_cash"] + sum(n["total"] for n in summary["non_cash_sales"]), 2),
        total_volume=0,
        dispatch_count=summary["dispatch_count"],
        accounting_cash_code=current_user.accounting_cash_code,
        cashier_name=(owner.name if owner else "") or None,
        accounting_branch_code=summary["branch_code"],
        cash_income=round(summary["income"], 2),
        cash_income_count=summary["income_count"],
        cash_expense=round(summary["expense"], 2),
        cash_expense_count=summary["expense_count"],
        cash_deposits=round(summary["deposits"], 2),
        cash_deposits_count=summary["deposit_count"],
        cash_transfers_out=round(summary["transfers_out"], 2),
        cash_transfers_out_count=summary["transfer_out_count"],
        cash_transfers_in=round(summary["transfers_recv_amount"], 2),
        cash_transfers_in_count=summary["transfers_recv_count"],
        cash_safe_drops=round(summary["safe_drops"], 2),
        cash_safe_drops_count=summary["safe_drop_count"],
        total_cash=summary["total_cash"],
        sales_cash=round(summary["sales_cash"], 2),
        sales_cash_count=summary["sales_cash_count"],
        non_cash_sales=summary["non_cash_sales"],
        meter_readings=meter_pairs,
    )


@router.get("/{shift_id}/meter-readings", response_model=ShiftMeterReadingsResponse)
async def get_shift_meter_readings(
    shift_id: int,
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """Get all meter readings for a shift (opening + closing pairs)."""
    result = await db.execute(select(Shift).where(Shift.shift_id == shift_id))
    shift = result.scalar_one_or_none()
    if not shift:
        raise HTTPException(status_code=404, detail="Turno no encontrado")

    meter_pairs = await _build_meter_pairs(db, shift_id)
    return ShiftMeterReadingsResponse(
        shift_id=shift_id,
        meters=meter_pairs,
    )


@router.put("/{shift_id}/meter-readings", response_model=ShiftMeterReadingsResponse)
async def update_shift_meter_readings(
    shift_id: int,
    body: SaveMeterReadingsRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Save or update meter readings for an existing shift (opening or closing).

    Use this when the dispatcher skipped readings during shift open and wants
    to register them later, or wants to edit readings before closing.
    """
    result = await db.execute(select(Shift).where(Shift.shift_id == shift_id))
    shift = result.scalar_one_or_none()
    if not shift:
        raise HTTPException(status_code=404, detail="Turno no encontrado")

    if shift.status == "CLOSED":
        raise HTTPException(status_code=400, detail="No se pueden modificar lecturas de un turno cerrado")

    if body.reading_type == "CLOSING" and shift.status != "OPEN":
        raise HTTPException(status_code=400, detail="El turno debe estar abierto para registrar lecturas de cierre")

    warnings = await _save_meter_readings(
        db, shift_id, body.meter_readings, body.reading_type, current_user.user_id
    )
    await db.commit()

    meter_pairs = await _build_meter_pairs(db, shift_id)
    return ShiftMeterReadingsResponse(
        shift_id=shift_id,
        meters=meter_pairs,
    )


@router.get("/{shift_id}/dispatches", response_model=list)
async def get_shift_dispatches(
    shift_id: int,
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """Get all dispatches for a shift (used for multi-device reconciliation)."""
    from app.models.dispenser import Hose
    from app.models.dispatch import DispatchDetail
    
    result = await db.execute(
        select(Dispatch).where(Dispatch.shift_id == shift_id).order_by(Dispatch.created_at.desc())
    )
    dispatches = result.scalars().all()

    # Build hose lookup for side resolution
    hose_ids = [d.hose_id for d in dispatches if d.hose_id]
    hose_map = {}
    if hose_ids:
        hoses_result = await db.execute(select(Hose).where(Hose.hose_id.in_(hose_ids)))
        for h in hoses_result.scalars():
            hose_map[h.hose_id] = h

    # Build detail lookup for unit_price and quantity
    dispatch_ids = [d.dispatch_id for d in dispatches]
    detail_map = {}
    if dispatch_ids:
        details_result = await db.execute(
            select(DispatchDetail).where(DispatchDetail.dispatch_id.in_(dispatch_ids))
        )
        for det in details_result.scalars():
            detail_map[det.dispatch_id] = det

    # Build person lookup for customer info
    person_ids = [d.person_id for d in dispatches if d.person_id]
    person_map = {}
    if person_ids:
        from app.models import Person as PersonModel
        persons_result = await db.execute(
            select(PersonModel).where(PersonModel.person_id.in_(person_ids))
        )
        for p in persons_result.scalars():
            person_map[p.person_id] = p

    # Build vehicle lookup for plate
    vehicle_ids = [d.vehicle_id for d in dispatches if d.vehicle_id]
    vehicle_map = {}
    if vehicle_ids:
        from app.models.person import Vehicle as VehicleModel
        vehicles_result = await db.execute(
            select(VehicleModel).where(VehicleModel.vehicle_id.in_(vehicle_ids))
        )
        for v in vehicles_result.scalars():
            vehicle_map[v.vehicle_id] = v

    # Build payment method name lookup
    dispatch_ids = [d.dispatch_id for d in dispatches]
    pay_method_map = {}
    if dispatch_ids:
        pay_result = await db.execute(
            select(DispatchPayment.dispatch_id, PaymentMethod.name)
            .join(PaymentMethod, DispatchPayment.payment_method_id == PaymentMethod.payment_method_id)
            .where(DispatchPayment.dispatch_id.in_(dispatch_ids))
        )
        for did, pname in pay_result:
            pay_method_map[did] = pname

    # Cashier of this shift (the ticket's "CAJERO"). Without it a reprint from
    # history printed "CAJERO:" empty, because the field never reached the POS.
    from app.models.user import User as UserModel
    cashier_name = await db.scalar(
        select(UserModel.name)
        .join(Shift, Shift.user_id == UserModel.user_id)
        .where(Shift.shift_id == shift_id)
    ) or ""

    # Build contract code lookup (for credit dispatches)
    contract_ids = [d.credit_contract_id for d in dispatches if d.credit_contract_id]
    contract_map = {}
    if contract_ids:
        from app.models.credit import CreditContract
        cc_result = await db.execute(
            select(CreditContract.contract_id, CreditContract.contract_code)
            .where(CreditContract.contract_id.in_(contract_ids))
        )
        for cid, ccode in cc_result:
            contract_map[cid] = ccode

    return [
        {
            "order_id": d.order_id,
            "dispenser_id": d.dispenser_id,
            "hose_id": d.hose_id or 1,
            "side": hose_map[d.hose_id].side if d.hose_id and d.hose_id in hose_map else "A",
            "grade": d.grade_id or "DIESEL",
            "preset_type": d.preset_type or "MONEY",
            "preset_value": d.preset_value or "0",
            "unit_price": detail_map[d.dispatch_id].unit_price if d.dispatch_id in detail_map else (d.total or 0),
            "price_without_subsidy": float(detail_map[d.dispatch_id].price_without_subsidy) if d.dispatch_id in detail_map and detail_map[d.dispatch_id].price_without_subsidy is not None else None,
            "subsidy_per_unit": float(detail_map[d.dispatch_id].subsidy_amount / detail_map[d.dispatch_id].quantity) if d.dispatch_id in detail_map and detail_map[d.dispatch_id].quantity and detail_map[d.dispatch_id].quantity > 0 else 0.0,
            "subsidy_amount": float(detail_map[d.dispatch_id].subsidy_amount) if d.dispatch_id in detail_map and detail_map[d.dispatch_id].subsidy_amount is not None else 0.0,
            "quantity": detail_map[d.dispatch_id].quantity if d.dispatch_id in detail_map else 0,
            "payment_method": "",
            "payment_method_name": pay_method_map.get(d.dispatch_id, ""),
            "customer_id": person_map[d.person_id].id_number if d.person_id and d.person_id in person_map else None,
            "customer_name": person_map[d.person_id].name if d.person_id and d.person_id in person_map else None,
            "customer_address": person_map[d.person_id].address if d.person_id and d.person_id in person_map else None,
            "customer_phone": person_map[d.person_id].phone if d.person_id and d.person_id in person_map else None,
            "customer_email": person_map[d.person_id].email if d.person_id and d.person_id in person_map else None,
            "plate": vehicle_map[d.vehicle_id].plate if d.vehicle_id and d.vehicle_id in vehicle_map else None,
            "status": d.status,
            "created_at": d.created_at.isoformat() if d.created_at else None,
            "shift_id": d.shift_id,
            "cashier_name": cashier_name,
            "authorized_by_user_id": d.authorized_by_user_id,
            "final_amount": float(d.total or 0),
            "final_volume": str(detail_map[d.dispatch_id].quantity) if d.dispatch_id in detail_map and detail_map[d.dispatch_id].quantity else None,
            "invoice_number": d.sequential_number,
            "access_key": d.access_key,
            "credit_contract_id": d.credit_contract_id,
            "credit_status": d.credit_status,
            "contract_code": contract_map.get(d.credit_contract_id, "") if d.credit_contract_id else "",
            "sri_status": d.sri_status,
            "key49_access_key": d.key49_access_key,
        }
        for d in dispatches
    ]


async def _compute_shift_summary(db: AsyncSession, shift_id: int) -> dict:
    """Compute shift financial summary. Shared by close_shift and reprint."""
    from app.models.company import SystemConfig

    opening = await db.scalar(
        select(func.coalesce(Shift.opening_cash, 0)).where(Shift.shift_id == shift_id)
    ) or 0.0

    dispatch_count = await db.scalar(
        select(func.count()).where(
            Dispatch.shift_id == shift_id, Dispatch.status != "CANCELLED"
        )
    ) or 0

    # Cash sales (payment_method_id = 1)
    sales_cash = await db.scalar(
        select(func.coalesce(func.sum(DispatchPayment.amount), 0))
        .select_from(DispatchPayment)
        .join(Dispatch, DispatchPayment.dispatch_id == Dispatch.dispatch_id)
        .where(Dispatch.shift_id == shift_id, Dispatch.status == "COLLECTED",
               DispatchPayment.payment_method_id == 1)
    ) or 0.0
    sales_cash_count = await db.scalar(
        select(func.count())
        .select_from(DispatchPayment)
        .join(Dispatch, DispatchPayment.dispatch_id == Dispatch.dispatch_id)
        .where(Dispatch.shift_id == shift_id, Dispatch.status == "COLLECTED",
               DispatchPayment.payment_method_id == 1)
    ) or 0

    # Cash movements. `income` is INCOME only: incoming transfers are reported
    # separately (`transfers_recv_amount`) and enter the balance once through
    # `total_cash`. Summing them into `income` made the ticket and the summary
    # show the same money twice.
    income = await db.scalar(
        select(func.coalesce(func.sum(CashMovement.amount), 0))
        .where(CashMovement.shift_id == shift_id,
               CashMovement.type == "INCOME")
    ) or 0.0
    expense = await db.scalar(
        select(func.coalesce(func.sum(CashMovement.amount), 0))
        .where(CashMovement.shift_id == shift_id, CashMovement.type == "EXPENSE")
    ) or 0.0
    deposits = await db.scalar(
        select(func.coalesce(func.sum(CashMovement.amount), 0))
        .where(CashMovement.shift_id == shift_id, CashMovement.type == "DEPOSIT")
    ) or 0.0
    transfers_out = await db.scalar(
        select(func.coalesce(func.sum(CashMovement.amount), 0))
        .where(CashMovement.shift_id == shift_id, CashMovement.type == "TRANSFER_OUT")
    ) or 0.0
    safe_drops = await db.scalar(
        select(func.coalesce(func.sum(CashMovement.amount), 0))
        .where(CashMovement.shift_id == shift_id, CashMovement.type == "SAFE_DROP")
    ) or 0.0

    income_count = await db.scalar(
        select(func.count())
        .where(CashMovement.shift_id == shift_id,
               CashMovement.type == "INCOME")
    ) or 0
    expense_count = await db.scalar(
        select(func.count())
        .where(CashMovement.shift_id == shift_id, CashMovement.type == "EXPENSE")
    ) or 0
    deposit_count = await db.scalar(
        select(func.count())
        .where(CashMovement.shift_id == shift_id, CashMovement.type == "DEPOSIT")
    ) or 0
    transfer_out_count = await db.scalar(
        select(func.count())
        .where(CashMovement.shift_id == shift_id, CashMovement.type == "TRANSFER_OUT")
    ) or 0
    safe_drop_count = await db.scalar(
        select(func.count())
        .where(CashMovement.shift_id == shift_id, CashMovement.type == "SAFE_DROP")
    ) or 0
    transfers_recv_amount = await db.scalar(
        select(func.coalesce(func.sum(CashMovement.amount), 0))
        .where(CashMovement.shift_id == shift_id, CashMovement.type == "TRANSFER_IN")
    ) or 0.0
    transfers_recv_count = await db.scalar(
        select(func.count())
        .where(CashMovement.shift_id == shift_id, CashMovement.type == "TRANSFER_IN")
    ) or 0

    # Non-cash sales
    non_cash_sales = []
    pay_breakdown = await db.execute(
        select(PaymentMethod.code, PaymentMethod.name,
               func.coalesce(func.sum(DispatchPayment.amount), 0), func.count())
        .select_from(DispatchPayment)
        .join(Dispatch, DispatchPayment.dispatch_id == Dispatch.dispatch_id)
        .join(PaymentMethod, DispatchPayment.payment_method_id == PaymentMethod.payment_method_id)
        .where(Dispatch.shift_id == shift_id, Dispatch.status == "COLLECTED",
               DispatchPayment.payment_method_id != 1)
        .group_by(PaymentMethod.code, PaymentMethod.name)
    )
    for row in pay_breakdown:
        non_cash_sales.append({
            "method_code": row[0], "method_name": row[1],
            "total": float(row[2] or 0), "count": int(row[3] or 0),
        })

    branch_code = await db.scalar(
        select(SystemConfig.value)
        .where(SystemConfig.key == "accounting_branch_code")
    )

    # Expected cash in the drawer — the ONE place the formula lives, so the
    # ticket, the reprint and surplus/shortage can never disagree. Transfers
    # received are added here (once) and are NOT part of `income`.
    total_cash = float(
        Decimal(str(opening))
        + Decimal(str(sales_cash))
        + Decimal(str(income))
        + Decimal(str(transfers_recv_amount))
        - Decimal(str(expense))
        - Decimal(str(deposits))
        - Decimal(str(transfers_out))
        - Decimal(str(safe_drops))
    )

    return {
        "opening": float(opening),
        "dispatch_count": dispatch_count,
        "sales_cash": float(sales_cash),
        "sales_cash_count": sales_cash_count,
        "income": float(income),
        "income_count": income_count,
        "expense": float(expense),
        "expense_count": expense_count,
        "deposits": float(deposits),
        "deposit_count": deposit_count,
        "transfers_out": float(transfers_out),
        "transfer_out_count": transfer_out_count,
        "transfers_recv_amount": float(transfers_recv_amount),
        "transfers_recv_count": transfers_recv_count,
        "safe_drops": float(safe_drops),
        "safe_drop_count": safe_drop_count,
        "non_cash_sales": non_cash_sales,
        "branch_code": branch_code,
        "total_cash": money(total_cash),
    }
