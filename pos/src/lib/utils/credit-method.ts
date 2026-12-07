import type { PaymentMethodConfig } from '$lib/api/types';

/** Contract types that a credit-only payment method can be bound to. */
export type CreditContractType = 'INDEFINIDO' | 'NO_INDEFINIDO';

/**
 * Payment methods the cashier may pick by hand.
 *
 * Before v0.46.0 the payment screen rendered every `is_active` method, so
 * "CRÉDITO SERCOP" appeared as a button. Picking it on a normal sale stamped
 * the sale as credit — and a credit payment never reaches the cash drawer
 * (`payment_method_id == 1` drives the drawer), so the shift closed short.
 *
 * `is_counter_payment` is the explicit flag. `undefined` (an old backend) is
 * treated as `true` to keep the screen working during a rolling deploy.
 */
export function counterMethods(methods: PaymentMethodConfig[]): PaymentMethodConfig[] {
	return methods.filter(m => m.is_counter_payment !== false);
}

/**
 * The credit method for a contract type, resolved by `credit_contract_type`.
 *
 * There is deliberately NO fallback between CREDITPU and CREDITPR: they mean
 * different things (public sector vs direct credit) and mixing them produced
 * 35 public-sector invoices stamped as TARJETA and 181 stamped with the wrong
 * credit method in PAUTE. If the method is missing, the caller must fail with
 * a visible error.
 */
export function pickCreditMethod(
	methods: PaymentMethodConfig[],
	contractType: string | null | undefined
): PaymentMethodConfig | null {
	if (!contractType) return null;
	return methods.find(m => m.credit_contract_type === contractType) ?? null;
}

/** Human label for the credit panel: the two concepts are not the same. */
export function creditPanelLabel(contractType: string | null | undefined): string {
	return contractType === 'NO_INDEFINIDO' ? 'Sector Público' : 'Crédito Directo';
}
