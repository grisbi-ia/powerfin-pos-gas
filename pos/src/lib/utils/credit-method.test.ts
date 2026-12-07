import { describe, it, expect } from 'vitest';
import { counterMethods, pickCreditMethod, creditPanelLabel } from './credit-method';
import type { PaymentMethodConfig } from '$lib/api/types';

function pm(partial: Partial<PaymentMethodConfig> & { payment_method_id: number; code: string }): PaymentMethodConfig {
	return {
		name: partial.code,
		sri_code: '20',
		requires_reference: false,
		is_counter_payment: true,
		credit_contract_type: null,
		...partial
	};
}

const METHODS: PaymentMethodConfig[] = [
	pm({ payment_method_id: 1, code: 'CAJ000001', name: 'EFECTIVO' }),
	pm({ payment_method_id: 3, code: 'CREDITPU', name: 'CREDITO SERCOP', is_counter_payment: false, credit_contract_type: 'NO_INDEFINIDO' }),
	pm({ payment_method_id: 2, code: 'CREDITPR', name: 'CREDITO DIRECTO', is_counter_payment: false, credit_contract_type: 'INDEFINIDO' }),
	pm({ payment_method_id: 4, code: 'CAJ000003', name: 'TARJETA CREDITO/DEBITO', requires_reference: true })
];

describe('counterMethods', () => {
	it('excludes credit-only methods from the payment screen', () => {
		const ids = counterMethods(METHODS).map(m => m.payment_method_id);
		expect(ids).toEqual([1, 4]);
	});

	it('treats a missing flag as selectable (rolling deploy with an old backend)', () => {
		const old = [{ payment_method_id: 1, code: 'EFECTIVO', name: 'E', sri_code: '01', requires_reference: false }];
		expect(counterMethods(old)).toHaveLength(1);
	});
});

describe('pickCreditMethod', () => {
	it('resolves public sector credit by contract type', () => {
		expect(pickCreditMethod(METHODS, 'NO_INDEFINIDO')?.code).toBe('CREDITPU');
	});

	it('resolves direct credit by contract type', () => {
		expect(pickCreditMethod(METHODS, 'INDEFINIDO')?.code).toBe('CREDITPR');
	});

	it('never falls back to the other credit method', () => {
		const onlyPublic = METHODS.filter(m => m.code !== 'CREDITPR');
		expect(pickCreditMethod(onlyPublic, 'INDEFINIDO')).toBeNull();
	});

	it('returns null without a contract type', () => {
		expect(pickCreditMethod(METHODS, null)).toBeNull();
		expect(pickCreditMethod(METHODS, '')).toBeNull();
	});
});

describe('creditPanelLabel', () => {
	it('distinguishes public sector from direct credit', () => {
		expect(creditPanelLabel('NO_INDEFINIDO')).toBe('Sector Público');
		expect(creditPanelLabel('INDEFINIDO')).toBe('Crédito Directo');
	});
});
