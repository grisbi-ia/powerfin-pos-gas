import { describe, it, expect } from 'vitest';
import { buildShiftCloseTicketData } from './shift-close-ticket';
import type { CloseShiftResponse } from '$lib/api/types';

const LOCATION = {
	name: 'NEOGUAYAS NARANJAL',
	address: 'Vía Naranjal',
	ruc: '0190411826001',
	phone: '0999999999'
};

function closeResponse(overrides: Partial<CloseShiftResponse> = {}): CloseShiftResponse {
	return {
		shift_id: 44,
		closed_at: '2026-12-14T04:52:59.282049Z', // 2026-12-13 23:52:59 Ecuador
		opened_at: '2026-12-14T02:56:03.605054Z', // 2026-12-13 21:56:03 Ecuador
		cashier_name: 'Omar Pástor López',
		opening_cash: 0,
		surplus: 0,
		shortage: 0,
		total_sales: 500,
		total_volume: 0,
		dispatch_count: 10,
		cash_income: 0,
		cash_income_count: 0,
		cash_expense: 0,
		cash_expense_count: 0,
		cash_deposits: 100,
		cash_deposits_count: 1,
		cash_transfers_out: 0,
		cash_transfers_out_count: 0,
		cash_transfers_in: 105,
		cash_transfers_in_count: 1,
		cash_safe_drops: 0,
		cash_safe_drops_count: 0,
		total_cash: 293.99,
		sales_cash: 1368.99,
		sales_cash_count: 134,
		non_cash_sales: [
			{ method_code: '47505445', method_name: 'TRANSFERENCIA', total: 503, count: 3 },
			{ method_code: 'CAJ000003', method_name: 'TARJETA', total: 141, count: 6 }
		],
		meter_readings: [],
		...overrides
	};
}

describe('buildShiftCloseTicketData', () => {
	it('prints USUARIO from cashier_name (not from the cleared shift store)', () => {
		const data = buildShiftCloseTicketData(closeResponse(), LOCATION);
		expect(data.userName).toBe('Omar Pástor López');
	});

	it('prints APERTURA and CIERRE from the shift instants, in Ecuador time', () => {
		const data = buildShiftCloseTicketData(closeResponse(), LOCATION);
		expect(data.openedAt).toBe('13/12/2026 21:56:03');
		expect(data.closedAt).toBe('13/12/2026 23:52:59');
	});

	it('prints header date/time from the CLOSING moment, not the print moment', () => {
		const data = buildShiftCloseTicketData(closeResponse(), LOCATION);
		expect(data.date).toBe('13/12/2026');
		expect(data.time).toBe('23:52:59');
	});

	it('leaves surplus/shortage empty when zero, so no "SOBRANTE: $ 0" line', () => {
		const data = buildShiftCloseTicketData(closeResponse(), LOCATION);
		expect(data.surplus).toBe('');
		expect(data.shortage).toBe('');
	});

	it('keeps a real difference and totals formatted to 2 decimals', () => {
		const data = buildShiftCloseTicketData(
			closeResponse({ shortage: 178, total_cash: 293.99 }),
			LOCATION
		);
		expect(data.shortage).toBe('178.00');
		expect(data.surplus).toBe('');
		expect(data.totalCash).toBe('293.99');
		// sales_cash + non-cash (503 + 141)
		expect(data.totalSales).toBe('2012.99');
		expect(data.nonCashSales).toEqual([
			{ method_name: 'TRANSFERENCIA', count: 3, total: '503.00' },
			{ method_name: 'TARJETA', count: 6, total: '141.00' }
		]);
	});

	it('marks the reprint and keeps the same data', () => {
		const fresh = buildShiftCloseTicketData(closeResponse(), LOCATION);
		const reprint = buildShiftCloseTicketData(closeResponse(), LOCATION, {
			isReprint: true
		});
		expect(fresh.isReprint).toBeUndefined();
		expect(reprint.isReprint).toBe(true);
		expect({ ...reprint, isReprint: undefined }).toEqual({ ...fresh, isReprint: undefined });
	});

	it('survives a response without optional fields', () => {
		const data = buildShiftCloseTicketData(
			closeResponse({ cashier_name: null, opened_at: null, non_cash_sales: [] }),
			null
		);
		expect(data.userName).toBe('');
		expect(data.openedAt).toBe('');
		expect(data.locationName).toBe('');
		expect(data.nonCashSales).toEqual([]);
	});
});
