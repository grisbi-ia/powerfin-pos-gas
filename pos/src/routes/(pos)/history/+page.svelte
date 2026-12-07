<script lang="ts">
	import { onMount, onDestroy } from 'svelte';
	import { get } from 'svelte/store';
	import { goto } from '$app/navigation';
	import Header from '$lib/components/Header.svelte';
	import { auth } from '$lib/stores/auth';
	import { shift } from '$lib/stores/shift';
	import { config, configLoaded } from '$lib/stores/config';
	import { configStore } from '$lib/stores/config';
	import * as powerfin from '$lib/api/powerfin';
	import * as bridge from '$lib/api/bridge';
	import type { DispatchOrder, CashMovement } from '$lib/api/types';

	let dispatches: DispatchOrder[] = [];
	let movements: CashMovement[] = [];
	let loading = true;
	let error = '';
	let activeTab: 'dispatches' | 'cash' = 'dispatches';
	let printing: string | null = null; // order_id being printed
	let printError: string | null = null;
	let reprintingCashId: number | null = null;
	let refreshTimer: ReturnType<typeof setInterval> | null = null;
	let dispatchCount = 0;
	// If no open shift, load last closed shift for reprint access
	let closedShift: { shift_id: number; status: string; user_name: string; opened_at: string } | null = null;

	async function loadClosedShift() {
		if (!$auth.token) return;
		try {
			const res = await fetch('/api/pos/shifts?limit=5', { headers: { Authorization: `Bearer ${$auth.token}` } });
			if (res.ok) {
				const all = await res.json();
				closedShift = all.find((s: any) => s.status === 'CLOSED') || null;
			}
		} catch { /* ignore */ }
	}

	async function loadData() {
		if (!$auth.token) return;
		const shiftId = $shift?.shift_id || closedShift?.shift_id;
		if (!shiftId) { loading = false; return; }

		// Ensure config is loaded (otherwise reprint fails silently)
		if (!get(configLoaded) && get(auth).token) {
			try {
				const appConfig = await powerfin.fetchConfig(get(auth).token!);
				configStore.setConfig(appConfig);
			} catch { /* config load best-effort, proceed without it */ }
		}

		try {
			[dispatches, movements] = await Promise.all([
				powerfin.getShiftDispatches($auth.token, shiftId),
				powerfin.getCashMovements($auth.token, shiftId)
			]);

			// Sort dispatches newest first
			dispatches.sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime());

			// Calculate count for tab label
			dispatchCount = dispatches.filter(d => d.status === 'COMPLETED' || d.status === 'COLLECTED').length;

			error = '';
		} catch {
			error = 'Error al cargar historial';
		} finally {
			loading = false;
		}
	}

	function formatCurrency(value: number | string | undefined | null): string {
		const num = typeof value === 'number' ? value : Number(value ?? 0);
		return '$ ' + num.toFixed(2);
	}

	function formatTime(iso: string): string {
		const d = new Date(iso);
		return d.toLocaleTimeString('es-EC', { hour: '2-digit', minute: '2-digit' });
	}

	function formatDate(iso: string): string {
		const d = new Date(iso);
		return d.toLocaleDateString('es-EC', { day: '2-digit', month: 'short' }) + ' ' +
			d.toLocaleTimeString('es-EC', { hour: '2-digit', minute: '2-digit' });
	}

	function statusColor(status: string): string {
		switch (status) {
			case 'COMPLETED': return 'bg-green-100 text-green-700';
			case 'COLLECTED': return 'bg-blue-100 text-blue-700';
			case 'CANCELLED': return 'bg-red-100 text-red-600';
			case 'FUELLING': return 'bg-yellow-100 text-yellow-700';
			case 'AUTHORIZED': return 'bg-orange-100 text-orange-700';
			default: return 'bg-gray-100 text-gray-600';
		}
	}

	function statusLabel(status: string): string {
		switch (status) {
			case 'COMPLETED': return 'Completado';
			case 'COLLECTED': return 'Cobrado';
			case 'CANCELLED': return 'Cancelado';
			case 'FUELLING': return 'Despachando';
			case 'AUTHORIZED': return 'Autorizado';
			case 'PENDING': return 'Pendiente';
			default: return status;
		}
	}

	function movementIcon(type: string): string {
		switch (type) {
			case 'INCOME': return '💰';
			case 'EXPENSE': return '💸';
			case 'TRANSFER_OUT': return '📤';
			case 'TRANSFER_IN': return '📥';
			case 'SAFE_DROP': return '🏦';
			case 'DEPOSIT': return '🏦';
			default: return '📋';
		}
	}

	function movementLabel(type: string): string {
		switch (type) {
			case 'INCOME': return 'Ingreso';
			case 'EXPENSE': return 'Egreso';
			case 'TRANSFER_OUT': return 'Transferencia enviada';
			case 'TRANSFER_IN': return 'Transferencia recibida';
			case 'SAFE_DROP': return 'Depósito caja fuerte';
			case 'DEPOSIT': return 'Depósito';
			default: return type;
		}
	}

	async function handleReprint(order: DispatchOrder) {
		console.log('[reprint] called, config:', $config ? 'loaded' : 'NULL', 'dispensers:', $config?.dispensers?.length ?? 0);
		if (!$config) { console.error('[reprint] config is null, cannot print'); return; }
		const dispenser = $config.dispensers.find(d => d.dispenser_id === order.dispenser_id);
		console.log('[reprint] dispenser:', dispenser?.dispenser_id, 'printer_ip:', dispenser?.printer_ip);
		const printerIp = dispenser?.printer_ip || '';
		const printerPort = dispenser?.printer_port || 9100;
		const loc = $config.location;
		// Reprint must respect the dispatch's original date/time, not the reprint moment
		const dispatchTime = order.created_at ? new Date(order.created_at) : new Date();

		printing = order.order_id;
		printError = null;
		try {
			await bridge.printReceipt({
				type: 'FUEL_RECEIPT',
				printerIp,
				printerPort,
				dispenserId: order.dispenser_id,
				fuelData: {
					dispenserId: order.dispenser_id,
					hoseId: order.hose_id,
					orderId: order.order_id,
					volume: order.final_volume ?? '0',
					amount: Number(order.final_amount ?? 0).toFixed(2),
					unitPrice: Number(order.unit_price ?? 0).toFixed(7),
					priceWithoutSubsidy: order.price_without_subsidy != null ? Number(order.price_without_subsidy).toFixed(4) : '',
					subsidyPerUnit: order.subsidy_per_unit != null ? Number(order.subsidy_per_unit).toFixed(4) : '',
					subsidyAmount: order.subsidy_amount != null ? Number(order.subsidy_amount).toFixed(2) : '',
					paymentMethod: order.payment_method_name || '',
					grade: order.grade,
					customerName: order.customer_name,
					customerId: order.customer_id ?? '',
					customerAddress: order.customer_address ?? '',
					customerPhone: order.customer_phone ?? '',
					customerEmail: order.customer_email ?? '',
					plate: order.plate ?? '',
					invoiceId: order.invoice_number ?? '',
					invoiceAuth: order.access_key ?? '',
					// Computed financials (IVA 15%)
					subtotal: (order.final_amount && order.final_amount > 0)
						? (order.final_amount / 1.15).toFixed(2) : '0.00',
					taxLabel: 'IVA 15%',
					taxAmount: (order.final_amount && order.final_amount > 0)
						? (order.final_amount - order.final_amount / 1.15).toFixed(2) : '0.00',
					// Location from config
					locationName: loc?.name ?? '',
					locationAddress: loc?.address ?? '',
					locationRuc: loc?.ruc ?? '',
					locationPhone: loc?.phone ?? '',
					locationCity: loc?.city ?? '',
					locationProvince: loc?.province ?? '',
					locationCountry: loc?.country ?? '',
					fiscalRegime: loc?.fiscal_regime ?? '',
					sriEnvironment: loc?.sri_environment ?? 0,
					emissionType: loc?.emission_type ?? 0,
					// Date/time — from the dispatch record, not the reprint moment
					date: dispatchTime.toLocaleDateString('es-EC'),
					time: dispatchTime.toLocaleTimeString('es-EC'),
					shiftId: String(order.shift_id ?? ''),
					cashierName: order.cashier_name ?? '',
					creditStatus: order.credit_status ?? '',
					creditContractId: order.credit_contract_id ?? 0,
					contractCode: order.contract_code ?? '',
					isBulkInvoice: order.credit_status === 'PENDING_BULK_INVOICE',
					isReprint: true,
				}
			});
		} catch (err) {
			console.error('[reprint] ERROR:', err);
			printError = order.order_id;
		} finally {
			printing = null;
		}
	}

	async function reprintCashMovement(m: CashMovement) {
		if (!$config) return;
		reprintingCashId = m.movement_id;
		try {
			const loc = $config?.location;
			const defaultIp = $config?.cash_printer_ip || '';
			const defaultPort = $config?.cash_printer_port || 9100;
			await bridge.printReceipt({
				type: 'CASH_MOVEMENT',
				printerIp: defaultIp,
				printerPort: defaultPort,
				cashData: {
					movementType: m.type === 'TRANSFER_IN' ? 'INCOME' : m.type,
					movementId: String(m.movement_id),
					shiftId: String(m.shift_id),
					date: new Date(m.created_at).toLocaleDateString('es-EC'),
					time: new Date(m.created_at).toLocaleTimeString('es-EC'),
					userName: (($shift || closedShift) as any)?.user_name || '',
					amount: Number(m.amount ?? 0).toFixed(2),
					observation: m.observation,
					locationName: loc?.name || '',
					locationAddress: loc?.address || '',
					locationRuc: loc?.ruc || '',
					locationPhone: loc?.phone || '',
					isReprint: true,
				}
			});
		} catch { /* non-blocking */ }
		finally { reprintingCashId = null; }
	}


	async function reprintClose() {
		if (!$auth.token) return;
		const sid = $shift?.shift_id || closedShift?.shift_id;
		if (!sid) return;
		printing = 'shift-close';
		try {
			const raw = await powerfin.getShiftReceiptData($auth.token, sid);
			const cfg = get(config);
			const loc = cfg?.location;
			const printerIp = cfg?.cash_printer_ip || (cfg?.dispensers?.[0]?.printer_ip) || '';
			const printerPort = cfg?.cash_printer_port || (cfg?.dispensers?.[0]?.printer_port) || 9100;
			// Map backend snake_case to FusionBridge camelCase
			// Reprint must respect the shift's close date/time, not the reprint moment
			const closeTime = (raw as any).closed_at ? new Date((raw as any).closed_at) : new Date();
			const data: Record<string, unknown> = {
				date: closeTime.toLocaleDateString('es-EC'),
				time: closeTime.toLocaleTimeString('es-EC'),
				locationName: loc?.name || '',
				locationAddress: loc?.address || '',
				locationRuc: loc?.ruc || '',
				locationPhone: loc?.phone || '',
				shiftId: String(raw.shift_id ?? ''),
				userName: (raw as any).accounting_cash_code || '',
				openedAt: (raw as any).opened_at || '',
				closedAt: raw.closed_at || '',
				openingCash: String(raw.opening_cash ?? '0'),
				salesCash: String(raw.sales_cash ?? '0'),
				salesCashCount: String(raw.sales_cash_count ?? '0'),
				income: String(raw.cash_income ?? '0'),
				incomeCount: String(raw.cash_income_count ?? '0'),
				expense: String(raw.cash_expense ?? '0'),
				expenseCount: String(raw.cash_expense_count ?? '0'),
				deposits: String(raw.cash_deposits ?? '0'),
				depositsCount: String(raw.cash_deposits_count ?? '0'),
				transfersOut: String(raw.cash_transfers_out ?? '0'),
				transfersOutCount: String(raw.cash_transfers_out_count ?? '0'),
				transfersIn: String(raw.cash_transfers_in ?? '0'),
				transfersInCount: String(raw.cash_transfers_in_count ?? '0'),
				safeDrops: String(raw.cash_safe_drops ?? '0'),
				safeDropsCount: String(raw.cash_safe_drops_count ?? '0'),
				totalCash: String(raw.total_cash ?? '0'),
				surplus: String(raw.surplus ?? ''),
				shortage: String(raw.shortage ?? ''),
				totalSales: String(raw.total_sales ?? '0'),
				nonCashSales: raw.non_cash_sales || [],
				isReprint: true,
			};
			await bridge.printReceipt({ type: 'SHIFT_CLOSE', printerIp, printerPort, shiftData: data });
		} catch (err) { console.error(err); }
		finally { printing = null; }
	}
	onMount(async () => {
		if (!$shift) await loadClosedShift();
		loadData();
		refreshTimer = setInterval(loadData, 15_000);
	});

	onDestroy(() => {
		if (refreshTimer) clearInterval(refreshTimer);
	});
</script>

<Header title="Historial" showBack={true} onBack={() => goto('/')} />

<main class="flex-1 px-4 py-4 pb-24">
	{#if !$shift && !closedShift}
		<div class="card p-6 text-center mt-8">
			<div class="text-3xl mb-3">🔒</div>
			<h2 class="text-lg font-bold text-gray-800 mb-2">Sin turnos</h2>
			<p class="text-sm text-gray-500 mb-4">No se encontraron turnos. Abra uno primero.</p>
			<button class="touch-btn bg-primary text-white rounded-xl px-6 py-3 text-sm font-semibold" on:click={() => goto('/')}>
				Ir al inicio
			</button>
		</div>
	{:else if loading}
		<div class="text-center text-gray-500 py-8">Cargando...</div>
	{:else if error}
		<div class="bg-red-50 text-red-600 text-sm text-center rounded-xl py-3">{error}</div>
	{:else}
		<!-- Resumen -->
		{@const ds = $shift || closedShift}
		{#if ds}
		<div class="card p-4 mb-4">
			<div class="text-xs text-gray-500 mb-2">Turno #{ds.shift_id} · {ds.status === 'OPEN' ? 'En curso' : 'Cerrado'}</div>
			<div class="grid grid-cols-2 gap-3">
				<div class="bg-gray-50 rounded-lg p-3">
					<div class="text-xs text-gray-400 mb-1">Usuario</div>
					<div class="text-sm font-semibold text-gray-800">{ds.user_name}</div>
				</div>
				<div class="bg-gray-50 rounded-lg p-3">
					<div class="text-xs text-gray-400 mb-1">Apertura</div>
					<div class="text-sm font-semibold text-gray-800">{new Date(ds.opened_at).toLocaleDateString('es-EC', { day: '2-digit', month: 'short', year: 'numeric' }) + ' ' + new Date(ds.opened_at).toLocaleTimeString('es-EC', { hour: '2-digit', minute: '2-digit' })}</div>
				</div>
			</div>
		</div>

		{#if ds.status === 'CLOSED'}
			<div class="mb-4">
				<button class="touch-btn w-full py-3 rounded-xl border-2 border-gray-300 text-gray-600 text-sm font-semibold hover:bg-gray-50" on:click={reprintClose} disabled={printing != null}>
					{printing != null ? '⏳' : '🖨'} Reimprimir cierre de turno
				</button>
			</div>
		{/if}
		{/if}

		<!-- Tabs -->
		<div class="flex border-b border-gray-200 mb-4">
			<button
				class="flex-1 py-3 text-sm font-semibold border-b-2 transition
					{activeTab === 'dispatches' ? 'border-primary text-primary' : 'border-transparent text-gray-400'}"
				on:click={() => { activeTab = 'dispatches'; }}
			>
				⛽ Despachos ({dispatchCount})
			</button>
			<button
				class="flex-1 py-3 text-sm font-semibold border-b-2 transition
					{activeTab === 'cash' ? 'border-primary text-primary' : 'border-transparent text-gray-400'}"
				on:click={() => { activeTab = 'cash'; }}
			>
				💰 Caja ({movements.length})
			</button>
		</div>

		<!-- Tab: Despachos -->
		{#if activeTab === 'dispatches'}
			{#if dispatches.length === 0}
				<div class="text-center text-sm text-gray-400 py-8">
					<div class="text-3xl mb-2">⛽</div>
					Sin despachos en este turno
				</div>
			{:else}
				<div class="space-y-3">
					{#each dispatches as order (order.order_id)}
						<div class="card p-4">
							<div class="flex items-start justify-between mb-2">
								<div class="flex-1 min-w-0">
									<div class="flex items-center gap-2 mb-1">
										<span class="text-xs font-mono text-gray-400">{order.order_id}</span>
										<span class="px-2 py-0.5 rounded-full text-xs font-medium {statusColor(order.status)}">
											{statusLabel(order.status)}
										</span>
									</div>
									<div class="text-xs text-gray-400">
										Surtidor {order.dispenser_id} · Lado {order.side} · Pistola {order.hose_id}
									</div>
								</div>
								<div class="text-right ml-3">
									<div class="text-sm font-bold text-gray-800">
										{formatCurrency(order.final_amount)}
									</div>
									<div class="text-xs text-gray-400">
										{order.final_volume ?? '—'} L · {Number(order.unit_price ?? 0).toFixed(3)} /L
									</div>
								</div>
							</div>

							<div class="flex items-center gap-3 text-xs text-gray-400 border-t border-gray-100 pt-2">
								<span>{formatDate(order.created_at)}</span>
								<span>·</span>
								<span>{order.payment_method_name || ''}</span>
								{#if order.customer_name}
									<span>·</span>
									<span class="truncate">{order.customer_name}</span>
								{/if}
								{#if order.plate}
									<span>·</span>
									<span class="font-mono">{order.plate}</span>
								{/if}
							</div>

							{#if order.invoice_number}
								<div class="text-xs text-gray-400 mt-1">
									Factura: <span class="font-mono text-gray-500">{order.invoice_number}</span>
								</div>
							{/if}

							<!-- Reprint button (only for completed/collected) -->
							{#if order.status === 'COMPLETED' || order.status === 'COLLECTED'}
								<div class="mt-2 pt-2 border-t border-gray-100">
									{#if printError === order.order_id}
										<div class="text-xs text-red-500 mb-1">⚠️ Error al imprimir</div>
									{/if}
									<button
										class="touch-btn flex items-center gap-1 text-xs text-primary hover:text-blue-800 font-medium
											disabled:opacity-50"
										on:click={() => handleReprint(order)}
										disabled={printing === order.order_id}
									>
										{printing === order.order_id ? '🖨 Imprimiendo...' : '🖨 Reimprimir ticket'}
									</button>
								</div>
							{/if}
						</div>
					{/each}
				</div>
			{/if}
		{/if}

		<!-- Tab: Caja -->
		{#if activeTab === 'cash'}
			{#if movements.length === 0}
				<div class="text-center text-sm text-gray-400 py-8">
					<div class="text-3xl mb-2">💰</div>
					Sin movimientos de caja en este turno
				</div>
			{:else}
				<div class="space-y-2">
					{#each movements as m (m.movement_id)}
						<div class="card p-3 flex items-center gap-3">
							<div class="text-xl">{movementIcon(m.type)}</div>
							<div class="flex-1 min-w-0">
								<div class="text-sm font-medium text-gray-800">{movementLabel(m.type)}</div>
								<div class="flex gap-2 text-xs text-gray-400">
									<span>{formatDate(m.created_at)}</span>
									{#if m.observation}
										<span class="truncate">— {m.observation}</span>
									{/if}
									{#if m.related_user_name}
										<span>→ {m.related_user_name}</span>
									{/if}
								</div>
							</div>
							<div class="text-sm font-semibold {m.type === 'INCOME' || m.type === 'TRANSFER_IN' ? 'text-green-600' : 'text-red-600'} text-right">
								<div>{m.type === 'INCOME' || m.type === 'TRANSFER_IN' ? '+' : '-'}{formatCurrency(m.amount)}</div>
								<button
								class="touch-btn text-gray-400 hover:text-blue-600 px-1 text-sm"
								title="Reimprimir comprobante"
								on:click|stopPropagation={() => reprintCashMovement(m)}
								disabled={reprintingCashId === m.movement_id}
							>
								{reprintingCashId === m.movement_id ? '⏳' : '🖨'}
							</button>
							</div>
						</div>
					{/each}
				</div>
			{/if}
		{/if}
	{/if}
</main>
