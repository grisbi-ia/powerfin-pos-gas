/**
 * Builds the SHIFT_CLOSE payload FusionBridge expects (camelCase, see
 * ReceiptBuilder.ShiftCloseData.fromMap).
 *
 * Single builder on purpose: the just-closed ticket (`shift/close`) and the
 * reprint from history used to assemble this object twice, and they drifted:
 *
 *   - close: `userName` came from the shift store the page had ALREADY cleared
 *     (`shift.clear()`), and `openedAt` was hardcoded `''` → `USUARIO:` and
 *     `APERTURA:` printed blank.
 *   - close: `date`/`time` were `new Date()` (print moment) instead of the
 *     closing moment.
 *   - reprint: `openedAt`/`closedAt` went out as raw ISO strings
 *     (`2026-12-13T21:56:03.605054-05:00`), and `surplus: "0"` slipped past the
 *     bridge's `{#surplus}` guard (it only skips `"0.00"`/empty), printing
 *     "SOBRANTE: $ 0" on every reprint.
 *
 * Both paths now go through here, so the ticket is the same object either way
 * (the reprint only adds `isReprint: true`).
 */

import type { CloseShiftResponse } from '$lib/api/types';
import {
	formatTicketDate,
	formatTicketDateTime,
	formatTicketTime
} from './ticket-datetime';

export interface TicketLocation {
	name?: string | null;
	address?: string | null;
	ruc?: string | null;
	phone?: string | null;
}

export interface ShiftCloseTicketData {
	locationName: string;
	locationAddress: string;
	locationRuc: string;
	locationPhone: string;
	date: string;
	time: string;
	userName: string;
	shiftId: string;
	openedAt: string;
	closedAt: string;
	openingCash: string;
	salesCash: string;
	salesCashCount: string;
	income: string;
	incomeCount: string;
	expense: string;
	expenseCount: string;
	deposits: string;
	depositsCount: string;
	transfersOut: string;
	transfersOutCount: string;
	transfersIn: string;
	transfersInCount: string;
	safeDrops: string;
	safeDropsCount: string;
	surplus: string;
	shortage: string;
	totalCash: string;
	totalSales: string;
	nonCashSales: { method_name: string; count: number; total: string }[];
	meterReadings: {
		meter_name: string;
		dispenser_name: string;
		grade_name: string;
		hose_side: string;
		opening: string;
		closing: string;
		difference: string;
	}[];
	isReprint?: boolean;
}

function money(v: number | string | null | undefined): string {
	return Number(v ?? 0).toFixed(2);
}

/** Only a positive difference prints; zero/empty leaves the line out of the ticket. */
function difference(v: number | string | null | undefined): string {
	const n = Number(v ?? 0);
	return n > 0 ? n.toFixed(2) : '';
}

/** Backend Decimal → fixed 2 decimals; missing value prints as an em dash. */
function meterValue(v: number | string | null | undefined): string {
	return v == null ? '—' : Number(v).toFixed(2);
}

export function buildShiftCloseTicketData(
	result: CloseShiftResponse,
	location: TicketLocation | null | undefined,
	opts: { isReprint?: boolean } = {}
): ShiftCloseTicketData {
	const closedAt = result.closed_at;
	const totalSales =
		Number(result.sales_cash ?? 0) +
		(result.non_cash_sales ?? []).reduce((sum, n) => sum + Number(n.total ?? 0), 0);

	const data: ShiftCloseTicketData = {
		locationName: location?.name || '',
		locationAddress: location?.address || '',
		locationRuc: location?.ruc || '',
		locationPhone: location?.phone || '',
		// Header date/time is the CLOSING moment, not the printing moment.
		date: formatTicketDate(closedAt),
		time: formatTicketTime(closedAt),
		userName: result.cashier_name || '',
		shiftId: String(result.shift_id),
		openedAt: formatTicketDateTime(result.opened_at),
		closedAt: formatTicketDateTime(closedAt),
		openingCash: money(result.opening_cash),
		salesCash: money(result.sales_cash),
		salesCashCount: String(result.sales_cash_count ?? 0),
		income: money(result.cash_income),
		incomeCount: String(result.cash_income_count ?? 0),
		expense: money(result.cash_expense),
		expenseCount: String(result.cash_expense_count ?? 0),
		deposits: money(result.cash_deposits),
		depositsCount: String(result.cash_deposits_count ?? 0),
		transfersOut: money(result.cash_transfers_out),
		transfersOutCount: String(result.cash_transfers_out_count ?? 0),
		transfersIn: money(result.cash_transfers_in),
		transfersInCount: String(result.cash_transfers_in_count ?? 0),
		safeDrops: money(result.cash_safe_drops),
		safeDropsCount: String(result.cash_safe_drops_count ?? 0),
		surplus: difference(result.surplus),
		shortage: difference(result.shortage),
		totalCash: money(result.total_cash),
		totalSales: money(totalSales),
		nonCashSales: (result.non_cash_sales ?? []).map((n) => ({
			method_name: n.method_name,
			count: n.count,
			total: money(n.total)
		})),
		meterReadings: (result.meter_readings ?? []).map((pair) => ({
			meter_name: pair.meter_name,
			dispenser_name: pair.dispenser_name || '',
			grade_name: pair.grade_name || '',
			hose_side: pair.hose_side || '',
			opening: meterValue(pair.opening_reading),
			closing: meterValue(pair.closing_reading),
			difference: meterValue(pair.difference)
		}))
	};

	if (opts.isReprint) data.isReprint = true;
	return data;
}
