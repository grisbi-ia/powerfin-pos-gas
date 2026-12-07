<script lang="ts">
	import { createEventDispatcher, onMount } from 'svelte';
	import { get } from 'svelte/store';
	import { config } from '$lib/stores/config';
	import { shift } from '$lib/stores/shift';
	import { currentUser, auth } from '$lib/stores/auth';
	import { pendingOrders } from '$lib/stores/pendingOrders';
	import type { HoseConfig, VehicleResult, CustomerFormData, Customer, PresetType } from '$lib/api/types';
	import type { PendingOrder } from '$lib/stores/pendingOrders';
	import * as powerfin from '$lib/api/powerfin';
	import * as bridge from '$lib/api/bridge';
	import IdTypeTabs from '$lib/components/IdTypeTabs.svelte';
	import CustomerForm from '$lib/components/CustomerForm.svelte';
	import { gradeTheme } from '$lib/utils/grade-theme';
	import { counterMethods, pickCreditMethod, creditPanelLabel } from '$lib/utils/credit-method';
	import {
		normalizeIdNumber, validateIdentification, needsIdentification,
		idNumberMaxLength, idNumberPlaceholder, idNumberInputMode, toIdType,
		type IdType
	} from '$lib/utils/id-validation';

	const dispatch = createEventDispatcher();

	function token() { return get(auth).token || ''; }

	export let dispenserId: number;
	export let side: 'A' | 'B';
	export let mode: 'sale' | 'collect' = 'sale';
	export let collectOrder: PendingOrder | null = null;

	$: dispenserConfig = $config?.dispensers?.find(d => d.dispenser_id === dispenserId);
	$: sideHoses = (dispenserConfig?.sides?.[side] ?? []) as HoseConfig[];

	type Step =
		| 'plate' | 'product' | 'billing' | 'incomplete' | 'idLookup'
		| 'registration' | 'captureId' | 'presetType' | 'presetValue' | 'authorizing'
		| 'summary' | 'payment' | 'printing' | 'done' | 'changeBilling';

	let step: Step = 'plate';
	let selectedHose: HoseConfig | null = null;
	let plate = '';
	let vehicleResult: VehicleResult | null = null;
	let confirmedOwner: VehicleResult['owner'] | Customer | null = null;
	let billingCustomer: Customer | null = null;
	let billingPersonId: number | null = null;  // person_id from lookupPerson, for saving preference
	let editingCustomer = false;
	let editName = '';
	let editEmail = '';
	let editPhone = '';
	let editAddress = '';
	let presetType: PresetType = 'MONEY';
	let presetValue = '';
	let unitPrice = 3.103;
	$: gradeUnit = $config?.grades?.find(g => g.grade_id === selectedHose?.grade_id)?.unit || 'GALONES';
	$: unitAbbr = gradeUnit === 'GALONES' ? 'gal' : 'L';
	let loading = false;
	let error = '';
	let idType: IdType = 'CED';
	let idNumber = '';
	let idLookupError = '';
	let idLookupWarning = '';  // provider (Sercobaco/SRI) unreachable → not verified
	let regWarning = '';       // shown on the manual registration form
	let idLookupFrom: 'plate' | 'billing' = 'plate';  // track where we came from
	let idLookupMode: 'id' | 'name' = 'id';  // CED/RUC vs name search
	let nameSearchQuery = '';
	let nameSearchResults: Customer[] = [];

	// Check-digit validation (mirror of pos_backend/app/services/id_validation.py).
	// Length alone is not enough: Key49 rejects cédulas with a bad check digit
	// ("Invalid identification for type 05") after the fuel is dispensed.
	$: idError = idNumber.length > 0 ? validateIdentification(idType, idNumber) : null;
	$: idValid = idNumber.length > 0 && idError === null;

	// Collection state
	let paymentMethodId = 0;
	let receivedAmount = '';
	let confirmingPayment = false;
	let referenceCode = '';
	let confirmed = false;
	let collecting = false;
	let printing = false;
	let hasPrinted = false;
	let printSent = false;  // set after successful print, triggers auto-redirect
	let printError = false;
	let receiptData: any = null;  // from collect response, DB-persisted
	let printPolicy: 'ALWAYS' | 'ASK' | 'NEVER' = 'ASK';
	let autoReturnTimer: ReturnType<typeof setTimeout> | null = null;

	// Change billing state (collect mode)
	let changeBillingIdType: IdType = 'CED';
	let changeBillingIdNumber = '';
	let changeBillingLoading = false;
	let changeBillingError = '';
	/** Lookup said "not found": offer inline registration instead of a dead end. */
	let changeBillingCanRegister = false;
	let saveBillingPreferential = false;

	// Predefined vehicles (container sales)
	let predefinedAvailable = false;
	let predefinedLoading = false;

	// ── Public Sector Credit ──
	let isPublicSector = false;
	let publicContractId = 0;
	let publicContractCode = '';
	let publicContractType = '';  // NO_INDEFINIDO or INDEFINIDO
	let publicContractAvailable: Record<string, number> = {};
	let publicContractNames: Record<string, string> = {};
	let publicCreditMethodId = 0;
	let pendingCredit = false;

	$: changeBillingValid = changeBillingIdNumber.length > 0
		&& validateIdentification(changeBillingIdType, changeBillingIdNumber) === null;

	// ── Re-capture of an invalid/cleared identification ──
	// A customer whose recorded cédula/RUC was invalid has id_number = NULL
	// (or an invalid legacy value). The dispatcher must ask for it again: the
	// billing step is blocked until a valid number is stored.
	let captureIdType: IdType = 'CED';
	let captureIdNumber = '';
	let captureError = '';
	let captureSaving = false;
	let captureTarget: { person_id: number | null; name: string } | null = null;
	$: captureIdError = captureIdNumber.length > 0 ? validateIdentification(captureIdType, captureIdNumber) : null;
	$: captureIdValid = captureIdNumber.length > 0 && captureIdError === null;

	// Effective billing person of the current step
	$: effectiveBillingOwner = billingCustomer
		?? vehicleResult?.billing_person
		?? confirmedOwner
		?? vehicleResult?.owner;
	$: billingNeedsIdentification = needsIdentification(effectiveBillingOwner);
	$: billingIsIdentified = !billingNeedsIdentification;

	// Form fields
	let incompleteEmail = '';
	let incompletePhone = '';
	let incompleteAddress = '';
	let regIdNumber = '';
	let regName = '';
	let regEmail = '';
	let regPhone = '';
	let regAddress = '';

	// Identification re-capture inside the "incomplete data" step: the recorded
	// value was cleared (NULL) because it was invalid, so the dispatcher must be
	// able to type it here. When a valid value already exists it stays read-only.
	let incompleteIdType: IdType = 'CED';
	let incompleteIdNumber = '';
	$: incompleteIdError = incompleteIdNumber.length > 0 ? validateIdentification(incompleteIdType, incompleteIdNumber) : null;
	$: incompleteIdValid = incompleteIdNumber.length > 0 && incompleteIdError === null;

	$: regIdError = regIdNumber.length > 0 ? validateIdentification(idType, regIdNumber) : null;
	$: regValid = regIdNumber.length > 0 && regIdError === null
		&& regName.trim().length > 0 && regEmail.trim().length > 0;

	$: paymentMethods = $config?.payment_methods ?? [];
	// Payment-screen buttons: credit-only methods (CREDITO SERCOP / CREDITO
	// DIRECTO) are never offered by hand — the POS resolves them from the
	// contract type. See docs/FORMAS_DE_PAGO.md.
	$: counterPaymentMethods = counterMethods(paymentMethods);
	$: selectedPaymentMethod = paymentMethods.find(m => m.payment_method_id === paymentMethodId);
	$: needsReference = selectedPaymentMethod?.requires_reference ?? false;
	$: canConfirmPayment = isPublicSector ? true : (paymentMethodId !== 0 && (!needsReference || referenceCode.trim() !== ''));
	// Método de pago para el crédito de sector público, resuelto por CÓDIGO.
	// `CREDITPU` = CREDITO SERCOP (contratos NO_INDEFINIDO). NUNCA por nombre:
	// buscar "CREDITO" en el nombre hacía match con "TARJETA CREDITO/DEBITO" y
	// la venta a crédito público quedaba grabada (e impresa) como tarjeta.
	// Si no existe el método, queda 0 y el POS avisa — no usa uno de caja.
	// Credit method resolved by contract type. No fallback between CREDITPU and
	// CREDITPR: they mean different things (public sector vs direct credit) and
	// mixing them is what stamped 35 public-sector invoices as TARJETA.
	$: creditMethod = isPublicSector
		? pickCreditMethod(paymentMethods, publicContractType)
		: null;
	$: publicCreditMethodId = creditMethod?.payment_method_id ?? 0;
	$: creditMethodMissing = isPublicSector && publicCreditMethodId === 0;

	// Credit limit for selected product (used in presetValue step)
	$: creditLimitForProduct = isPublicSector && selectedHose
		? (publicContractAvailable[selectedHose.grade_id] ?? 0)
		: 0;

	$: finalAmount = collectOrder
		? (collectOrder.finalAmount || collectOrder.presetAmount)
		: 0;
	$: finalVolume = collectOrder
		? (parseFloat(collectOrder.finalVolume) > 0
			? collectOrder.finalVolume
			: (finalAmount / (collectOrder.unitPrice || 1.5)).toFixed(3))
		: '0';

	// Product selection — always shown, regardless of hose count.
	// User explicitly selects the hose before proceeding.

	$: if (mode === 'collect') {
		step = 'summary';
		loadPrintPolicy();
		// Restore public sector credit state from pending order
		if (collectOrder?.isPublicSector) {
			isPublicSector = true;
			publicContractId = collectOrder.publicContractId ?? 0;
			publicContractType = collectOrder.publicContractType ?? '';
		}
	}

	async function loadPrintPolicy() {
		try {
			// Use printer_policy from backend config (database).
			// Fallback to bridge.getPrintPolicy() for backward compat.
			const policy = $config?.printer_policy;
			if (policy) { printPolicy = policy as 'ALWAYS' | 'ASK' | 'NEVER'; return; }
			const result = await bridge.getPrintPolicy();
			printPolicy = result.policy as 'ALWAYS' | 'ASK' | 'NEVER';
		} catch { /* */ }
	}

	function submitIncomplete() {
		const owner = vehicleResult?.owner;
		if (!owner) return;
		// When the recorded identification is NULL it MUST be captured here; an
		// existing one stays read-only and is not re-sent.
		if (!owner.id_number && !incompleteIdValid) {
			error = incompleteIdError ?? 'Ingrese una identificación válida';
			return;
		}
		error = '';
		handleIncompleteSubmit({
			id_type: (owner.id_number ? owner.id_type : incompleteIdType) as IdType,
			id_number: owner.id_number ?? normalizeIdNumber(incompleteIdNumber),
			name: owner.name,
			email: incompleteEmail || owner.email || '',
			phone: incompletePhone || owner.phone || '',
			address: incompleteAddress || owner.address || '',
			plate
		});
	}
	function submitRegistration() { if (!regValid) return; handleRegistrationSubmit({ id_type: idType, id_number: regIdNumber, name: regName.trim(), email: regEmail.trim(), phone: regPhone.trim(), address: regAddress.trim(), plate }); }

	async function selectHose(hose: HoseConfig) {
		selectedHose = hose;
		step = 'presetType';  // billing already done, go to preset

		let price = hose.unit_price || 3.103;
		const owner = billingCustomer ?? confirmedOwner ?? vehicleResult?.billing_person ?? vehicleResult?.owner;
		const priceList = vehicleResult?.price_list ?? billingCustomer?.price_list ?? 'STANDARD';
		const customerId = owner?.customer_id ?? owner?.id_number;
		if (hose.grade_id && customerId && priceList !== 'STANDARD') {
			try {
				const priceInfo = await powerfin.getCustomerPrice(token(), customerId, hose.grade_id, vehicleResult?.plate);
				if (priceInfo.unit_price > 0) price = priceInfo.unit_price;
			} catch { /* keep hose default */ }
		}
		unitPrice = price;
	}

	async function handlePlateSearch() {
		if (plate.length < 3) return;
		loading = true; error = ''; isPublicSector = false;
		try {
			const result = await powerfin.lookupVehicle(token(), plate);
			vehicleResult = result; plate = result.plate;
			billingCustomer = null;  // Reset billing override on new plate search
			if (!result.vehicle_found) { step = 'idLookup'; idLookupError = ''; idNumber = ''; idLookupFrom = 'plate'; }
			else if (result.incomplete_fields.length > 0) {
				incompleteIdType = toIdType(result.owner?.id_type);
				incompleteIdNumber = result.owner?.id_number ?? '';
				incompleteEmail = result.owner?.email ?? '';
				incompletePhone = result.owner?.phone ?? '';
				incompleteAddress = result.owner?.address ?? '';
				step = 'incomplete';
			}
			else { confirmedOwner = result.owner; step = 'billing'; }

			// Check for public sector contract (non-blocking, fire-and-forget)
			if (result.vehicle_found) checkPublicContract(plate);
		} catch { error = 'Error al buscar placa'; }
		finally { loading = false; }
	}

	async function checkPublicContract(licensePlate: string) {
		// Fire-and-forget: detect if vehicle has active NO_INDEFINIDO contract
		try {
			const contracts = await powerfin.getCreditContracts(token());
			for (const c of contracts) {
				if (c.contract_type !== 'NO_INDEFINIDO' && c.contract_type !== 'INDEFINIDO') continue;
			if (!c.is_active) continue;
				const hasVehicle = c.vehicles?.some((v: any) =>
					v.plate?.toUpperCase() === licensePlate.toUpperCase() && v.is_active
				);
				if (!hasVehicle) continue;

				// Store as pending — customer must accept before using credit
				pendingCredit = true;
				publicContractId = c.contract_id;
				publicContractCode = c.contract_code;
				publicContractType = c.contract_type;
				// Build product → available map
				const avail: Record<string, number> = {};
				const prodMap: Record<string, number> = {};
				const names: Record<string, string> = {};
				if (c.products) {
					for (const p of c.products) {
						prodMap[p.product_code] = Number(p.amount) || 0;
						names[p.product_code] = p.product_name || p.product_code;
					}
				}
				const available = Math.max(0, Number(c.available) || 0);
				const totalAllocated = Object.values(prodMap).reduce((s, v) => s + v, 0);
				for (const [code, allocated] of Object.entries(prodMap)) {
					avail[code] = totalAllocated > 0
						? Math.max(0, (available / totalAllocated) * allocated)
						: available;
				}
				publicContractAvailable = avail;
				publicContractNames = names;
				return;  // Found match, stop
			}
		} catch { /* non-blocking — if credit check fails, treat as normal sale */ }
	}

	async function handlePredefinedClick() {
		loading = true; error = '';
		try {
			const vehicle = await powerfin.getNextPredefinedVehicle(token());
			plate = vehicle.plate;
		} catch (e: any) {
			error = e?.message === 'Error al obtener vehículo interno'
				? 'No hay vehículos internos disponibles'
				: 'Error al obtener vehículo interno';
		} finally {
			loading = false;
		}
	}

	function handleBillingConfirm() {
		// Prefer billing_person (persistent) over owner, unless billingCustomer is set (manual override)
		const owner = billingCustomer ?? (vehicleResult?.billing_person ?? confirmedOwner ?? vehicleResult?.owner);

		// The invoice cannot be issued without a valid identification. Do not let
		// the dispatcher continue: the only way forward is re-asking the customer.
		if (needsIdentification(owner)) {
			startCaptureId();
			return;
		}

		if (owner) confirmedOwner = owner;

		// Save as preferential billing person if checkbox is checked
		if (saveBillingPreferential && billingPersonId && vehicleResult?.vehicle_id) {
			powerfin.setVehicleBillingPerson(token(), vehicleResult.vehicle_id, billingPersonId)
				.catch(() => {});  // fire-and-forget, non-blocking
		}

		step = 'product';  // confirm customer, now select product
	}

	// ── Re-capture the identification of an already-registered customer ──
	function startCaptureId() {
		const owner = billingCustomer ?? (vehicleResult?.billing_person ?? confirmedOwner ?? vehicleResult?.owner);
		captureTarget = {
			person_id: owner?.person_id ?? billingPersonId ?? null,
			name: owner?.name ?? ''
		};
		captureIdType = toIdType(owner?.id_type);
		captureIdNumber = '';
		captureError = '';
		step = 'captureId';
	}

	function cancelCaptureId() {
		captureError = '';
		step = 'billing';
	}

	async function submitCaptureId() {
		if (!captureIdValid) { captureError = captureIdError ?? 'Identificación inválida'; return; }
		if (!captureTarget?.person_id) {
			captureError = 'No se pudo identificar al cliente. Use "Cambiar" para buscarlo de nuevo.';
			return;
		}

		captureSaving = true; captureError = '';
		try {
			const saved = await powerfin.recaptureIdentification(
				token(), captureTarget.person_id, captureIdType, normalizeIdNumber(captureIdNumber)
			);
			// Reflect the new number locally so billing/price list continue normally
			if (confirmedOwner && confirmedOwner.person_id === captureTarget.person_id) {
				confirmedOwner.id_type = saved.id_type;
				confirmedOwner.id_number = saved.id_number;
				confirmedOwner.customer_id = saved.id_number;
			}
			if (vehicleResult?.owner?.person_id === captureTarget.person_id) {
				vehicleResult.owner.id_type = saved.id_type;
				vehicleResult.owner.id_number = saved.id_number;
				vehicleResult.owner.customer_id = saved.id_number;
			}
			if (vehicleResult?.billing_person?.person_id === captureTarget.person_id) {
				vehicleResult.billing_person.id_type = saved.id_type;
				vehicleResult.billing_person.id_number = saved.id_number;
				vehicleResult.billing_person.customer_id = saved.id_number;
			}
			if (billingCustomer?.person_id === captureTarget.person_id) {
				billingCustomer.id_type = saved.id_type;
				billingCustomer.id_number = saved.id_number;
				billingCustomer.customer_id = saved.id_number;
			}
			step = 'billing';
		} catch (err: any) {
			captureError = err?.message || 'No se pudo guardar la identificación';
		} finally { captureSaving = false; }
	}
	function handleBillingChange() { step = 'idLookup'; idLookupError = ''; idNumber = ''; idLookupFrom = 'billing'; saveBillingPreferential = false; }

	async function handleIncompleteSubmit(formData: CustomerFormData) {
		loading = true; error = '';
		try {
			const owner = vehicleResult?.owner;
			const personId = owner?.person_id ?? null;
			const hadId = !!owner?.id_number;
			if (personId) {
				// Update the SAME person (identification + contact fields). Using
				// POST /customers here would create a duplicate whenever the recorded
				// identification was NULL.
				await powerfin.updatePerson(token(), personId, {
					name: formData.name || undefined,
					email: formData.email || undefined,
					phone: formData.phone || undefined,
					address: formData.address || undefined,
					...(hadId ? {} : { id_type: formData.id_type, id_number: formData.id_number })
				});
			} else {
				await powerfin.registerCustomer(token(), formData);
			}
			if (vehicleResult) {
				vehicleResult.incomplete_fields = [];
				if (vehicleResult.owner) {
					vehicleResult.owner.email = formData.email;
					vehicleResult.owner.phone = formData.phone || vehicleResult.owner.phone;
					vehicleResult.owner.address = formData.address || vehicleResult.owner.address;
					vehicleResult.owner.id_type = formData.id_type;
					vehicleResult.owner.id_number = formData.id_number;
					vehicleResult.owner.customer_id = formData.id_number;
					confirmedOwner = vehicleResult.owner;
				}
			}
			step = 'billing';
		} catch (e: any) {
			error = e?.message || 'Error al actualizar datos';
		}
		finally { loading = false; }
	}
	function handleIncompleteCancel() { step = 'plate'; vehicleResult = null; billingCustomer = null; plate = ''; }

	async function handleIdLookup() {
		if (!idValid) { idLookupError = idError ?? 'Identificación inválida'; return; }
		loading = true; idLookupError = ''; idLookupWarning = ''; regWarning = '';
		try {
			const normalized = normalizeIdNumber(idNumber);
			const result = await powerfin.lookupPerson(token(), idType, normalized);
			if (result.found && result.data) {
				billingPersonId = result.data.person_id ?? null;
				billingCustomer = {
					person_id: result.data.person_id,
					customer_id: result.data.id_number,
					id_type: result.data.id_type,
					id_number: result.data.id_number,
					name: result.data.name,
					email: result.data.email,
					phone: result.data.phone,
					price_list: result.data.price_list,
					price_list_name: result.data.price_list_name,
					credit_active: false,
					credit_balance: 0,
					plates: result.data.plates
				};
				step = 'billing';
			} else {
				regIdNumber = normalized;
				regName = '';
				regEmail = '';
				regPhone = '';
				regAddress = '';
				regWarning = result.warning ?? '';
				step = 'registration';
			}
		} catch (err: any) {
			idLookupError = err?.message || 'Error al buscar';
		} finally { loading = false; }
	}

	async function handleNameSearch() {
		const q = nameSearchQuery.trim();
		if (q.length < 2) { idLookupError = 'Ingrese al menos 2 caracteres'; return; }
		loading = true; idLookupError = ''; nameSearchResults = [];
		try {
			nameSearchResults = await powerfin.searchCustomers(token(), q);
			if (nameSearchResults.length === 0) idLookupError = 'No se encontraron resultados';
		} catch { idLookupError = 'Error al buscar'; }
		finally { loading = false; }
	}

	function selectNameResult(customer: Customer) {
		billingPersonId = customer.person_id ?? null;
		billingCustomer = { ...customer };
		step = 'billing';
	}
	function handleIdLookupBack() {
		if (idLookupFrom === 'billing') {
			step = 'billing';
		} else {
			step = 'plate'; vehicleResult = null; plate = '';
		}
		billingCustomer = null; billingPersonId = null; saveBillingPreferential = false;
	}

	async function handleRegistrationSubmit(formData: CustomerFormData) {
		loading = true; error = '';
		try {
			await powerfin.registerCustomer(token(), formData);
			plate = formData.plate;
			vehicleResult = { vehicle_id: 0, plate: formData.plate, vehicle_found: true, incomplete_fields: [], owner: { person_id: null, customer_id: formData.id_number, id_type: formData.id_type, id_number: formData.id_number, name: formData.name, address: formData.address || null, email: formData.email, phone: formData.phone || null }, billing_person: null, price_list: 'STANDARD', price_list_name: 'Precio Normal' };
			billingCustomer = { person_id: null, customer_id: formData.id_number, id_type: formData.id_type, id_number: formData.id_number, name: formData.name, address: formData.address || null, email: formData.email, phone: formData.phone || null, price_list: 'STANDARD', price_list_name: 'Precio Normal', credit_active: false, credit_balance: 0, plates: [formData.plate] };
			confirmedOwner = vehicleResult.owner; step = 'billing';
		} catch { error = 'Error al registrar'; }
		finally { loading = false; }
	}
	function handleRegistrationCancel() { regName = ''; regEmail = ''; regPhone = ''; regAddress = ''; step = 'idLookup'; }

	function handleProductBack() { step = 'billing'; }
	function handleBillingBack() { step = 'plate'; }

	function acceptCredit() {
		isPublicSector = true;
		pendingCredit = false;
	}

	function rejectCredit() {
		isPublicSector = false;
		pendingCredit = false;
		publicContractId = 0;
		publicContractCode = '';
		publicContractType = '';
		publicContractAvailable = {};
		publicContractNames = {};
	}

	function handlePresetTypeBack() { step = 'product'; }
	function handlePresetValueBack() { step = 'presetType'; }

	function startEditCustomer() {
		const p = billingCustomer ?? vehicleResult?.billing_person ?? vehicleResult?.owner;
		if (!p) return;
		editName = p.name;
		editEmail = p.email ?? '';
		editPhone = p.phone ?? '';
		editAddress = (p as any).address ?? '';
		editingCustomer = true;
	}

	async function saveEditCustomer() {
		const personId = billingPersonId ?? vehicleResult?.billing_person?.person_id ?? vehicleResult?.owner?.person_id;
		if (!personId) return;
		try {
			await powerfin.updatePerson(token(), personId, {
				name: editName || undefined,
				email: editEmail || undefined,
				phone: editPhone || undefined,
				address: editAddress || undefined
			});
			// Refresh displayed data
			if (billingCustomer) {
				billingCustomer.name = editName;
				billingCustomer.email = editEmail || null;
				billingCustomer.phone = editPhone || null;
			}
			if (vehicleResult?.owner && personId === vehicleResult.owner.person_id) {
				vehicleResult.owner.name = editName;
				vehicleResult.owner.email = editEmail || null;
				vehicleResult.owner.phone = editPhone || null;
			}
			if (vehicleResult?.billing_person && personId === vehicleResult.billing_person.person_id) {
				vehicleResult.billing_person.name = editName;
				vehicleResult.billing_person.email = editEmail || null;
				vehicleResult.billing_person.phone = editPhone || null;
			}
			editingCustomer = false;
		} catch { /* silently fail, non-critical */ }
	}

	function selectPresetType(type: PresetType) { presetType = type; presetValue = ''; step = 'presetValue'; }

	async function handleAuthorize() {
		const val = parseFloat(presetValue);
		if (presetType !== 'FULL' && (!val || val <= 0)) { error = presetType === 'MONEY' ? 'Ingrese un monto válido' : 'Ingrese galones válidos'; return; }

		// Credit dispatch without a configured credit method: fail loudly here,
		// not with a FK error at collect time.
		if (isPublicSector && publicCreditMethodId === 0) {
			error = `No hay forma de pago configurada para contratos ${creditPanelLabel(publicContractType)}. Avisar al administrador.`;
			return;
		}

		// Credit limit validation (both INDEFINIDO and NO_INDEFINIDO)
		if (isPublicSector && presetType === 'MONEY' && creditLimitForProduct > 0 && val > creditLimitForProduct) {
			error = `Cupo insuficiente. Disponible: $${creditLimitForProduct.toFixed(2)}, Solicitado: $${val.toFixed(2)}`;
			return;
		}

		loading = true; error = ''; step = 'authorizing';
		let orderId: string | null = null;  // tracked for rollback on partial failure
		try {
			const owner = billingCustomer ?? confirmedOwner ?? vehicleResult?.billing_person ?? vehicleResult?.owner;
			const hose = selectedHose!;
			const pl = vehicleResult?.price_list ?? billingCustomer?.price_list ?? 'STANDARD';
			const customerName = owner?.name || (plate ? 'Cliente ' + plate : 'Sin nombre');
			const orderResult = await powerfin.createDispatch(token(), { dispenser_id: dispenserId, hose_id: hose.hose_id, side, preset_type: presetType === 'FULL' ? 'VOLUME' : presetType, preset_value: presetType === 'FULL' ? 'FULL' : String(presetValue), unit_price: unitPrice, payment_method_id: isPublicSector ? publicCreditMethodId : 1, customer_id: owner?.customer_id, person_id: owner?.person_id ?? null, plate, ...(isPublicSector ? { dispatch_type_code: 'CREDIT', credit_contract_id: publicContractId } : {}) });
			orderId = orderResult.order_id;
			await bridge.authorizeDispatch({ order_id: orderId, dispenser_id: hose.fusion_pump_id, hose_id: hose.fusion_hose_id, side, preset_type: presetType === 'FULL' ? 'VOLUME' : presetType, preset_value: presetType === 'FULL' ? 'FULL' : String(presetValue), payment_method_id: 1, customer_id: owner?.customer_id, plate, unit_price: unitPrice, price_list: pl });
			const authorizedByUserId = $currentUser?.user_id;
			const authorizedBy = $currentUser?.name ?? '';
			pendingOrders.addOrder({
				orderId, dispenserId, fusionPumpId: hose.fusion_pump_id, fusionHoseId: hose.fusion_hose_id, hoseId: hose.hose_id, side,
				customerId: owner?.customer_id, customerName, plate,
				presetType: presetType === 'FULL' ? 'VOLUME' : presetType,
				presetAmount: presetType === 'MONEY' ? val : presetType === 'FULL' ? 0 : (val * unitPrice),
				finalAmount: 0, finalVolume: '0.00', unitPrice, priceList: pl,
				status: 'FUELLING', createdAt: new Date().toISOString(),
				authorizedBy, authorizedByUserId,
				...(isPublicSector ? { isPublicSector: true, publicContractId, publicContractType, publicCreditMethodId } : {})
			});
			step = 'done';
			// Auto-redirect to dashboard after 1.5s so user sees live state transitions
			autoReturnTimer = setTimeout(() => {
				dispatch('done');
			}, 1500);
		} catch (err: any) {
			// Rollback: if dispatch was created but preset failed, cancel the dispatch
			if (orderId) {
				try { await powerfin.cancelDispatch(token(), orderId); } catch { /* reconciliation will clean up */ }
			}
			// 409 Conflict: another dispatcher already authorized this hose
			if (err?.status === 409) {
				error = err.message || 'Este dispensador ya tiene un despacho en curso. Regrese al inicio para ver el estado actual.';
			} else {
				error = err?.message || 'Error al autorizar';
			}
			step = 'presetValue';
		}
		finally { loading = false; }
	}

	async function handleCollect() {
		// Credit dispatches resolve their method from the contract; cash/card
		// sales use the button the cashier picked.
		const methodId = isPublicSector ? publicCreditMethodId : paymentMethodId;
		if (isPublicSector && methodId === 0) {
			error = `No hay forma de pago configurada para contratos ${creditPanelLabel(publicContractType)}. Avisar al administrador.`;
			return;
		}
		if (!canConfirmPayment) { error = 'Seleccione una forma de pago'; return; }
		if (!collectOrder) { error = 'Orden no encontrada — regrese al inicio'; return; }
		collecting = true;
		error = '';
		try {
			const shiftId = $shift?.shift_id ?? 0;
			const received = methodId === 1 ? (parseFloat(receivedAmount) || 0) : 0;
			const realChange = Math.max(0, received - finalAmount);
			const collectResult = await powerfin.collectDispatch(token(), collectOrder.orderId, { collected_by_shift_id: shiftId, payment_method_id: methodId, collected_amount: finalAmount, change_amount: realChange, reference_code: referenceCode || undefined });
		// Store receipt data from backend (DB-persisted, same as reprint)
		receiptData = (collectResult as any)?.receipt_data ?? null;
			confirmed = true;
			collecting = false;
			// Note: do NOT removeOrder here — it would nullify collectOrder reactively
			// and destroy the collect UI before the user sees the print/confirmation.
			// The order is removed in handleNewSale() when the user clicks "Nueva Venta".
			if (printPolicy === 'ALWAYS') await doPrint();

			// ── Wayne payment handshake (clear display) ──
			// Fire-and-forget after print. If FusionBridge is down, the display
			// stays stuck (same as before this fix). The sale is already collected.
			if (collectOrder.fusionSaleId) {
				const saleId: string = collectOrder.fusionSaleId;
				const methodLabel = String(methodId);  // use ID, not name — names can change
				const lid = collectOrder.orderId;
				bridge.paymentLock(saleId, lid)
					.then(() => bridge.paymentClear(saleId, methodLabel, lid))
					.then(() => bridge.paymentUnlock(saleId, lid))
					.catch(() => {});  // silent — not blocking
			}
		} catch (err: any) { error = err?.message || 'Error al registrar cobro'; confirmed = false; collecting = false; }
	}

	async function doPrint() {
		printing = true;
		printError = false;
		try {
			// Use receipt_data from backend (DB-persisted, same as reprint) if available
			if (receiptData) {
				await bridge.printReceipt({
					type: 'FUEL_RECEIPT',
					printerIp: receiptData.printerIp || '',
					printerPort: receiptData.printerPort || 9100,
					dispenserId: receiptData.dispenserId || dispenserId,
					fuelData: {
						...receiptData.fuelData,
						date: new Date().toLocaleDateString('es-EC'),
						time: new Date().toLocaleTimeString('es-EC'),
					},
				});
			} else {
				// Fallback: build from wizard state (legacy, no DB data available yet)
				const printerIp = dispenserConfig?.printer_ip || '';
				const printerPort = dispenserConfig?.printer_port || 9100;
				const loc = $config?.location;
				const gradeUnit = $config?.grades?.find(g => g.grade_id === selectedHose?.grade_id)?.unit || 'GALONES';
				const owner = billingCustomer ?? confirmedOwner ?? vehicleResult?.billing_person ?? vehicleResult?.owner;
				const hoseId = collectOrder?.hoseId ?? selectedHose?.hose_id ?? 0;
				const gradeName = selectedHose?.grade_name || 'SUPER';
				await bridge.printReceipt({
					type: 'FUEL_RECEIPT', printerIp, printerPort, dispenserId,
					fuelData: {
						dispenserId, hoseId, orderId: collectOrder?.orderId ?? '',
						volume: finalVolume, amount: finalAmount.toFixed(2),
						unitPrice: Number(collectOrder?.unitPrice ?? selectedHose?.unit_price ?? 0).toFixed(7),
						paymentMethod: selectedPaymentMethod?.name || '',
						unit: gradeUnit === 'GALONES' ? 'GAL' : 'L',
						priceWithoutSubsidy: Number(selectedHose?.base_price ?? 0).toFixed(4),
						subsidyPerUnit: Number(selectedHose?.subsidy_per_unit ?? 0).toFixed(4),
						subsidyAmount: '',
						invoiceId: '',
						invoiceAuth: '',
						subtotal: finalAmount > 0 ? (finalAmount / 1.15).toFixed(2) : '0.00',
						taxLabel: 'IVA 15%',
						taxAmount: finalAmount > 0 ? (finalAmount - finalAmount / 1.15).toFixed(2) : '0.00',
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
						customerName: owner?.name ?? '',
						customerId: owner?.id_number ?? '',
						customerAddress: (owner as any)?.address ?? '',
						customerPhone: owner?.phone ?? '',
						customerEmail: owner?.email ?? '',
						plate: collectOrder?.plate ?? vehicleResult?.plate ?? '',
						date: new Date().toLocaleDateString('es-EC'),
						time: new Date().toLocaleTimeString('es-EC'),
						shiftId: String($shift?.shift_id ?? ''),
						cashierName: $shift?.user_name ?? '',
					}
				});
			}
			hasPrinted = true;
		// Auto-redirect to dashboard after 2.5s
		printSent = true;
		setTimeout(() => { if (printSent) handleNewSale(); }, 2500);
		} catch {
			printError = true;
		}
		finally { printing = false; }
	}

	function handleNewSale() { if (collectOrder) pendingOrders.removeOrder(collectOrder.orderId); receiptData = null; printSent = false; dispatch('done'); }
	function handleBackToDashboard() {
		if (confirmed && collectOrder) pendingOrders.removeOrder(collectOrder.orderId);
		dispatch('done');
	}

	/** Start a new sale keeping the current plate and vehicle data. */
	function handleNewSaleSamePlate() {
		if (autoReturnTimer) clearTimeout(autoReturnTimer);
		// Clear sale-specific state, keep plate + vehicle data
		selectedHose = null;
		billingCustomer = null;
		billingPersonId = null;
		saveBillingPreferential = false;
		confirmedOwner = vehicleResult?.owner ?? null;
		presetType = 'MONEY';
		presetValue = '';
		unitPrice = 3.103;
		error = '';
		step = 'billing';
	}

	// ── Change billing (collect mode) ──────────────────────
	function startChangeBilling() {
		changeBillingIdNumber = '';
		changeBillingError = '';
		changeBillingCanRegister = false;
		step = 'changeBilling';
	}

	async function handleChangeBillingSearch() {
		if (!changeBillingValid) { changeBillingError = validateIdentification(changeBillingIdType, changeBillingIdNumber) ?? 'Identificación inválida'; return; }
		changeBillingLoading = true;
		changeBillingError = '';
		changeBillingCanRegister = false;
		try {
			const result = await powerfin.lookupPerson(token(), changeBillingIdType, changeBillingIdNumber);
			if (result.found && result.data) {
				await applyBillingChange(result.data.id_number, result.data.name, result.data.person_id ?? null);
			} else {
				// Not found locally. For CED/RUC the registry was already asked, so the
				// customer truly does not exist; for PAS/EXT there is no registry at all
				// (external_lookup_skipped). In both cases the dispatcher can register
				// them right here instead of hitting a dead end.
				changeBillingError = result.warning ?? 'Cliente no encontrado';
				changeBillingCanRegister = true;
			}
		} catch (err: any) {
			changeBillingError = err?.message || 'Error al buscar';
		} finally {
			changeBillingLoading = false;
		}
	}

	// Inline registration for the "cambiar facturación" step (collect mode):
	// used when the customer is not in the local DB yet.
	async function handleChangeBillingRegister(formData: CustomerFormData) {
		changeBillingLoading = true;
		changeBillingError = '';
		try {
			await powerfin.registerCustomer(token(), formData);
			await applyBillingChange(formData.id_number, formData.name, null);
			changeBillingCanRegister = false;
		} catch (err: any) {
			changeBillingError = err?.message || 'No se pudo registrar el cliente';
		} finally {
			changeBillingLoading = false;
		}
	}

	async function applyBillingChange(customerId: string | null | undefined, customerName: string, personId: number | null = null) {
		if (!collectOrder) return;
		try {
			await powerfin.updateDispatchBilling(token(), collectOrder.orderId, {
				customer_id: customerId,
				person_id: personId,
				customer_name: customerName
			});
		} catch {
			// PowerFin update failed — still update local state
		}
		pendingOrders.updateOrderBilling(collectOrder.orderId, customerName, collectOrder.plate, customerId);
		step = 'summary';
	}

	function cancelChangeBilling() {
		step = 'summary';
	}

	function setQuickAmount(val: number) { presetValue = String(val); }
	const moneyQuick = [5, 10, 20, 50, 100];
	const gallonQuick = [1, 2, 5, 10, 20];

	$: estimatedLiters = presetType === 'MONEY' && parseFloat(presetValue) > 0 ? (parseFloat(presetValue) / unitPrice).toFixed(2) : '';
	$: estimatedTotal = presetType === 'VOLUME' && parseFloat(presetValue) > 0 ? (parseFloat(presetValue) * unitPrice).toFixed(2) : '';

	onMount(async () => {
		if (!token()) return;
		predefinedLoading = true;
		try {
			const vehicles = await powerfin.getPredefinedVehicles(token());
			predefinedAvailable = vehicles.length > 0;
		} catch {
			// Silently ignore — predefined vehicles are optional
		} finally {
			predefinedLoading = false;
		}
	});
</script>

<div class="flex flex-col min-h-full">
	<div class="px-4 py-3 bg-white border-b border-gray-200 flex items-center gap-3">
		<button class="touch-btn text-gray-400 p-1" on:click={handleBackToDashboard}>←</button>
		<div>
			<div class="text-sm font-semibold text-gray-800">{mode === 'collect' ? 'Cobrar Venta' : 'Nueva Venta'}</div>
			<div class="text-xs text-gray-500">Surtidor {dispenserId} · Lado {side}</div>
		</div>
	</div>

	<main class="flex-1 px-4 py-4 overflow-y-auto">
		{#if !$shift}
			<div class="card p-6 text-center mt-8">
				<div class="text-3xl mb-3">🔒</div>
				<h2 class="text-lg font-bold text-gray-800 mb-2">Turno no aperturado</h2>
				<p class="text-sm text-gray-500">Debe abrir su turno para realizar ventas o cobros.</p>
			</div>
		{:else}
		{#if mode === 'sale'}
			<div class="flex items-center gap-1 mb-4 text-xs text-gray-400">
				<span class={step === 'plate' || step === 'idLookup' || step === 'registration' ? 'text-primary font-medium' : ''}>Placa</span><span>→</span>
				<span class={step === 'billing' || step === 'incomplete' || step === 'captureId' ? 'text-primary font-medium' : ''}>Cliente</span><span>→</span>
				<span class={step === 'product' ? 'text-primary font-medium' : ''}>Producto</span><span>→</span>
				<span class={step === 'presetType' || step === 'presetValue' ? 'text-primary font-medium' : ''}>Monto</span><span>→</span>
				<span class={step === 'authorizing' || step === 'done' ? 'text-primary font-medium' : ''}>Autorizar</span>
			</div>

			{#if step === 'plate'}
				<div class="card p-4 mb-4">
					<h3 class="text-sm font-semibold text-gray-700 mb-3">Placa del vehículo</h3>
					<div class="flex gap-2 mb-3">
						<input type="text" bind:value={plate} placeholder="ABC1234"
							class="flex-1 min-w-0 rounded-xl border border-gray-200 px-3 py-3 text-base uppercase focus:border-primary focus:outline-none"
							on:keydown={(e) => e.key === 'Enter' && handlePlateSearch()} />
						<button class="touch-btn bg-primary text-white rounded-xl px-6 py-3 font-semibold disabled:opacity-50"
							on:click={handlePlateSearch} disabled={plate.length < 3 || loading}>
							{loading ? '...' : 'Buscar'}
						</button>
					</div>

					{#if predefinedAvailable}
						<div class="pt-3 border-t border-dashed border-amber-200">
							<button
								type="button"
								class="touch-btn w-full rounded-xl border-2 border-dashed border-amber-400 bg-amber-50
									px-4 py-3 text-sm font-semibold text-amber-700
									hover:bg-amber-100 hover:border-amber-500
									active:bg-amber-200 transition-colors
									disabled:opacity-50 disabled:cursor-not-allowed"
								on:click={handlePredefinedClick}
								disabled={loading}
							>
								🧉 Pedir Vehículo Interno
							</button>
							<p class="text-xs text-gray-400 text-center mt-1">
								Para ventas por envase o sin placa
							</p>
						</div>
					{:else if predefinedLoading}
						<div class="mt-3 flex justify-center">
							<div class="w-4 h-4 border-2 border-gray-300 border-t-transparent rounded-full animate-spin"></div>
						</div>
					{/if}
				</div>
			{/if}

			{#if step === 'product'}
				<div class="card p-4 mb-4">
					<h3 class="text-sm font-semibold text-gray-700 mb-3">Seleccione el combustible:</h3>
					<div class="grid gap-2">
						{#each sideHoses as hose (hose.hose_id)}
							{@const theme = gradeTheme(hose.grade_id, hose.grade_name)}
							<button class="touch-btn w-full p-4 rounded-xl border-2 {theme.card} text-left transition-colors"
								on:click={() => selectHose(hose)}>
								<div class="flex items-center gap-2 font-semibold {theme.title}">
									<span class="inline-block w-2.5 h-2.5 rounded-full {theme.dot}" aria-hidden="true"></span>
									Pistola {hose.hose_id} · ⛽ {hose.grade_name}
								</div>
								<div class="text-xs {theme.sub}">${Number(hose.unit_price ?? 0).toFixed(3)}/{unitAbbr}</div>
							</button>
						{/each}
					</div>
					<button class="touch-btn w-full mt-3 bg-gray-100 text-gray-500 rounded-xl py-2 text-sm" on:click={handleProductBack}>← Volver</button>
				</div>
			{/if}

			{#if step === 'billing' && (vehicleResult || billingCustomer)}
				{@const effectiveOwner = billingCustomer ?? vehicleResult?.billing_person ?? vehicleResult?.owner}
				{@const isPreferential = !!vehicleResult?.billing_person && !billingCustomer}
				{#if editingCustomer}
				<div class="card p-4 mb-4">
					<h3 class="text-sm font-semibold text-gray-700 mb-3">✏️ Editar datos del cliente</h3>
					<input type="text" bind:value={editName} placeholder="Nombre"
						class="w-full rounded-xl border border-gray-200 px-4 py-2 mb-2 text-sm focus:border-primary focus:outline-none" />
					<input type="email" bind:value={editEmail} placeholder="Correo electrónico"
						class="w-full rounded-xl border border-gray-200 px-4 py-2 mb-2 text-sm focus:border-primary focus:outline-none" />
					<input type="tel" bind:value={editPhone} placeholder="Teléfono"
						class="w-full rounded-xl border border-gray-200 px-4 py-2 mb-2 text-sm focus:border-primary focus:outline-none" />
					<input type="text" bind:value={editAddress} placeholder="Dirección"
						class="w-full rounded-xl border border-gray-200 px-4 py-2 mb-3 text-sm focus:border-primary focus:outline-none" />
					<div class="grid grid-cols-2 gap-2">
						<button class="touch-btn bg-gray-100 text-gray-700 rounded-xl py-2 text-sm" on:click={() => editingCustomer = false}>Cancelar</button>
						<button class="touch-btn bg-primary text-white rounded-xl py-2 text-sm font-semibold" on:click={saveEditCustomer}>Guardar</button>
					</div>
				</div>
				{:else}
				<div class="card p-4 mb-4">
					<h3 class="text-sm font-semibold text-gray-700 mb-3">¿Facturar a este cliente?</h3>
					<div class="bg-green-50 rounded-xl p-4 mb-3">
						{#if isPreferential}
							<div class="text-xs text-amber-600 font-semibold mb-1">⭐ Facturación preferencial</div>
							<div class="text-xs text-gray-400 mb-2">Titular: {vehicleResult?.owner?.name}</div>
						{/if}
						<div class="font-semibold text-gray-800">{effectiveOwner?.name}</div>
						<div class="text-sm text-gray-500">{effectiveOwner?.id_type}: {effectiveOwner?.id_number}</div>
						{#if effectiveOwner?.email}
							<div class="text-sm text-gray-500">✉️ {effectiveOwner?.email}</div>
						{/if}
						{#if effectiveOwner?.phone}
							<div class="text-sm text-gray-500">📞 {effectiveOwner?.phone}</div>
						{/if}
						<div class="text-sm text-purple-600 font-medium mt-1">Lista: {vehicleResult?.price_list_name ?? billingCustomer?.price_list_name ?? 'STANDARD'}</div>
						{#if billingNeedsIdentification}
						<div class="bg-red-50 border border-red-300 rounded-xl p-3 mt-3">
							<div class="text-red-700 font-semibold text-sm mb-1">⛔ Falta la identificación del cliente</div>
							<div class="text-xs text-red-600 mb-2">
								Sin una cédula/RUC válido no se puede emitir la factura. Pídala al cliente e ingrésela aquí.
							</div>
							<button class="touch-btn w-full bg-red-600 text-white rounded-xl py-2.5 text-sm font-semibold" on:click={startCaptureId}>
								🪪 Ingresar identificación
							</button>
						</div>
						{:else}
						<button class="touch-btn mt-2 w-full bg-gray-100 text-gray-500 rounded-xl py-1.5 text-xs" on:click={startEditCustomer}>✏️ Editar datos</button>
						{/if}
					</div>

					<!-- Credit Contract Prompt -->
					{#if pendingCredit}
					<div class="bg-amber-50 border border-amber-200 rounded-xl p-3 mb-3">
						<div class="flex items-center gap-2 text-amber-700 font-semibold text-sm mb-2">
							Contrato Disponible: {publicContractCode}
						</div>
						<div class="text-xs text-amber-600 mb-2">
							Cupo:
							{#each Object.entries(publicContractAvailable) as [code, amt]}
								<span class="ml-2">{publicContractNames[code] || code}: ${amt.toFixed(2)}</span>
							{/each}
						</div>
						<div class="text-xs text-amber-700 mb-3">Usar credito del contrato?</div>
						<div class="grid grid-cols-2 gap-2">
							<button class="touch-btn bg-primary text-white rounded-xl py-2.5 text-sm font-semibold" on:click={acceptCredit}>Si, usar credito</button>
							<button class="touch-btn bg-gray-200 text-gray-700 rounded-xl py-2.5 text-sm font-medium" on:click={rejectCredit}>No, venta normal</button>
						</div>
					</div>
					{/if}
					{#if isPublicSector && !pendingCredit}
					<div class="bg-green-50 border border-green-200 rounded-xl p-3 mb-3">
						<div class="flex items-center gap-2 text-green-700 font-semibold text-sm">
							Credito activo: {publicContractCode}
						</div>
						<div class="text-xs text-green-600 mt-1">
							{#each Object.entries(publicContractAvailable) as [code, amt]}
								<span class="ml-2">{publicContractNames[code] || code}: ${amt.toFixed(2)}</span>
							{/each}
						</div>
					</div>
					{/if}

					{#if billingCustomer && billingPersonId && vehicleResult?.vehicle_id}
						<label class="flex items-center gap-2 mb-3 p-2 bg-amber-50 rounded-xl cursor-pointer">
							<input type="checkbox" bind:checked={saveBillingPreferential} class="w-4 h-4 text-primary rounded" />
							<span class="text-xs text-amber-700">Guardar como facturación preferencial para este vehículo</span>
						</label>
					{/if}
					<div class="grid grid-cols-2 gap-2">
						<button class="touch-btn bg-gray-100 text-gray-500 rounded-xl py-3 font-medium" on:click={handleBillingBack}>← Volver</button>
						<button class="touch-btn bg-primary text-white rounded-xl py-3 font-semibold disabled:opacity-50" on:click={handleBillingConfirm} disabled={billingNeedsIdentification}>✓ Correcto</button>
					</div>
					<div class="mt-2">
						<button class="touch-btn w-full bg-gray-100 text-gray-700 rounded-xl py-3 font-medium" on:click={handleBillingChange}>Cambiar</button>
					</div>
				</div>
			{/if}
			{/if}

			{#if step === 'incomplete'}
				<div class="card p-4 mb-4">
					<h3 class="text-sm font-semibold text-gray-700 mb-3">⚠️ Datos faltantes</h3>
					<p class="text-sm text-gray-500 mb-3">Completa los datos del cliente. Falta: {vehicleResult?.incomplete_fields?.join(', ') || 'datos'}</p>
					{#if vehicleResult?.owner}
						<div class="bg-gray-50 rounded-xl p-3 mb-3">
							<div class="text-sm text-gray-700 font-medium">{vehicleResult.owner.name}</div>
							{#if vehicleResult.owner.id_number}
								<div class="text-xs text-gray-500 mt-1">{vehicleResult.owner.id_type}: {vehicleResult.owner.id_number}</div>
							{:else}
								<div class="text-xs text-red-600 mt-1 mb-2">Sin identificación registrada: ingrésela para poder facturar.</div>
								<IdTypeTabs idType={incompleteIdType} on:select={(e) => { incompleteIdType = e.detail; incompleteIdNumber = ''; error = ''; }} />
								<input type="text" inputmode={idNumberInputMode(incompleteIdType)} bind:value={incompleteIdNumber} maxlength={idNumberMaxLength(incompleteIdType)}
									placeholder={idNumberPlaceholder(incompleteIdType)}
									class="w-full rounded-xl border border-gray-200 px-4 py-3 text-sm focus:border-primary focus:outline-none {incompleteIdError ? 'border-red-300' : ''}" />
								{#if incompleteIdError}<div class="text-red-500 text-xs mt-1">{incompleteIdError}</div>{/if}
							{/if}
						</div>
					{/if}
					{#if error}
						<div class="bg-red-50 text-red-600 text-sm text-center rounded-xl py-2 mb-3">{error}</div>
					{/if}
					{#if vehicleResult?.incomplete_fields?.includes('email')}
						<input type="email" bind:value={incompleteEmail} placeholder="Correo electrónico"
							class="w-full rounded-xl border border-gray-200 px-4 py-3 mb-2 focus:border-primary focus:outline-none" />
					{/if}
					{#if vehicleResult?.incomplete_fields?.includes('phone')}
						<input type="tel" bind:value={incompletePhone} placeholder="Teléfono"
							class="w-full rounded-xl border border-gray-200 px-4 py-3 mb-2 focus:border-primary focus:outline-none" />
					{/if}
					{#if vehicleResult?.incomplete_fields?.includes('address')}
						<input type="text" bind:value={incompleteAddress} placeholder="Dirección"
							class="w-full rounded-xl border border-gray-200 px-4 py-3 mb-3 focus:border-primary focus:outline-none" />
					{/if}
					<div class="grid grid-cols-2 gap-2">
						<button class="touch-btn bg-primary text-white rounded-xl py-3 font-semibold disabled:opacity-50"
							on:click={submitIncomplete}
							disabled={loading}>{loading ? 'Guardando...' : 'Continuar'}</button>
						<button class="touch-btn bg-gray-100 text-gray-700 rounded-xl py-3 font-medium" on:click={handleIncompleteCancel}>Cancelar</button>
					</div>
				</div>
			{/if}

			{#if step === 'captureId'}
				<div class="card p-4 mb-4">
					<h3 class="text-sm font-semibold text-gray-700 mb-1">🪪 Ingresar identificación</h3>
					<p class="text-xs text-gray-400 mb-3">
						Pida al cliente{captureTarget?.name ? ' ' + captureTarget.name : ''} la cédula o el RUC y escríbala aquí. El número se valida antes de guardarlo.
					</p>

					<IdTypeTabs idType={captureIdType} on:select={(e) => { captureIdType = e.detail; captureIdNumber = ''; captureError = ''; }} />

					<input type="text" inputmode={idNumberInputMode(captureIdType)} bind:value={captureIdNumber} maxlength={idNumberMaxLength(captureIdType)}
						placeholder={idNumberPlaceholder(captureIdType)}
						class="w-full rounded-xl border border-gray-200 px-4 py-3 mb-3 focus:border-primary focus:outline-none"
						on:keydown={(e) => e.key === 'Enter' && submitCaptureId()} />

					{#if captureIdError}<div class="text-red-500 text-xs text-center mb-3">{captureIdError}</div>{/if}
					{#if captureError}<div class="text-red-500 text-xs text-center mb-3">{captureError}</div>{/if}

					<div class="grid grid-cols-2 gap-2">
						<button class="touch-btn bg-gray-100 text-gray-700 rounded-xl py-3 font-medium" on:click={cancelCaptureId}>Cancelar</button>
						<button class="touch-btn bg-primary text-white rounded-xl py-3 font-semibold disabled:opacity-50" on:click={submitCaptureId} disabled={captureSaving || !captureIdValid}>
							{captureSaving ? 'Guardando...' : 'Guardar'}
						</button>
					</div>
				</div>
			{/if}

			{#if step === 'idLookup'}
				<div class="card p-4 mb-4">
					<h3 class="text-sm font-semibold text-gray-700 mb-1">{!vehicleResult?.vehicle_found ? '❌ Vehículo no encontrado' : 'Datos de facturación diferentes'}</h3>
					<p class="text-xs text-gray-400 mb-3">{!vehicleResult?.vehicle_found ? 'Busque al cliente por identificación o nombre' : 'Ingrese la identificación para la factura'}</p>
					{#if plate}
						<div class="bg-gray-50 rounded-xl p-3 mb-3 text-center"><span class="text-xs text-gray-500">Placa: </span><span class="font-mono font-bold text-gray-700">{plate}</span></div>
					{/if}

					<!-- Search mode tabs -->
					<div class="flex gap-2 mb-3">
						<button class="flex-1 py-2 rounded-lg text-sm font-medium {idLookupMode === 'id' ? 'bg-primary text-white' : 'bg-gray-100 text-gray-600'}" on:click={() => { idLookupMode = 'id'; idLookupError = ''; }}>Por Cédula/RUC</button>
						<button class="flex-1 py-2 rounded-lg text-sm font-medium {idLookupMode === 'name' ? 'bg-primary text-white' : 'bg-gray-100 text-gray-600'}" on:click={() => { idLookupMode = 'name'; idLookupError = ''; nameSearchQuery = ''; nameSearchResults = []; }}>Por Nombre</button>
					</div>

					{#if idLookupMode === 'id'}
						<!-- Document type tabs -->
						<IdTypeTabs idType={idType} on:select={(e) => { idType = e.detail; idNumber = ''; idLookupError = ''; idLookupWarning = ''; }} />
						<input type="text" inputmode={idNumberInputMode(idType)} bind:value={idNumber} maxlength={idNumberMaxLength(idType)}
							placeholder={idNumberPlaceholder(idType)}
							class="w-full rounded-xl border border-gray-200 px-4 py-3 focus:border-primary focus:outline-none {idError ? 'border-red-300' : ''}"
							on:keydown={(e) => e.key === 'Enter' && handleIdLookup()} />
						{#if idError}
							<div class="text-red-500 text-xs mt-2 mb-3">{idError}</div>
						{/if}
					{:else}
						<!-- Name search mode (local DB only) -->
						<div class="flex gap-2 mb-3">
							<input type="text" bind:value={nameSearchQuery} placeholder="Buscar por nombre..."
								class="flex-1 rounded-xl border border-gray-200 px-4 py-3 focus:border-primary focus:outline-none text-sm"
								on:keydown={(e) => e.key === 'Enter' && handleNameSearch()} />
							<button class="touch-btn bg-primary text-white rounded-xl px-4 py-3 font-semibold disabled:opacity-50" on:click={handleNameSearch} disabled={loading || nameSearchQuery.trim().length < 2}>
								{loading ? '...' : '🔍'}
							</button>
						</div>
						{#if nameSearchResults.length > 0}
							<div class="space-y-2 max-h-48 overflow-y-auto mb-3">
								{#each nameSearchResults as c}
									<button class="touch-btn w-full p-3 rounded-xl border border-gray-200 hover:border-primary text-left" on:click={() => selectNameResult(c)}>
										<div class="text-sm font-semibold text-gray-800">{c.name}</div>
										<div class="text-xs text-gray-500">{c.id_type}: {c.id_number}{#if c.plates.length > 0} · {c.plates[0]}{/if}</div>
									</button>
								{/each}
							</div>
						{/if}
					{/if}

					{#if idLookupWarning}<div class="text-amber-600 text-xs text-center mb-3">⚠ {idLookupWarning}</div>{/if}
					{#if idLookupError}<div class="text-red-500 text-xs text-center mb-3">{idLookupError}</div>{/if}

					<div class="grid grid-cols-2 gap-2">
						<button class="touch-btn bg-gray-100 text-gray-700 rounded-xl py-3 font-medium" on:click={handleIdLookupBack}>Volver</button>
						{#if idLookupMode === 'id'}
						<button class="touch-btn bg-primary text-white rounded-xl py-3 font-semibold disabled:opacity-50" on:click={handleIdLookup} disabled={loading || !idValid}>{loading ? 'Buscando...' : 'Buscar'}</button>
						{/if}
					</div>
				</div>
			{/if}

			{#if step === 'registration'}
				<div class="card p-4 mb-4">
					<h3 class="text-sm font-semibold text-gray-700 mb-3">Registrar nuevo cliente</h3>
					<IdTypeTabs idType={idType} on:select={(e) => { idType = e.detail; regIdNumber = ''; }} />
					{#if plate}<div class="bg-gray-50 rounded-xl p-3 mb-3 text-center"><span class="text-xs text-gray-500">Placa: </span><span class="font-mono font-bold text-gray-700">{plate}</span></div>{/if}
					{#if regWarning}
						<div class="bg-amber-50 border border-amber-300 rounded-xl p-3 mb-3 text-xs text-amber-700">
							⚠ {regWarning}
						</div>
					{/if}
					<input type="text" inputmode={idNumberInputMode(idType)} bind:value={regIdNumber} maxlength={idNumberMaxLength(idType)} placeholder={idNumberPlaceholder(idType)}
						class="w-full rounded-xl border border-gray-200 px-4 py-3 mb-2 focus:border-primary focus:outline-none text-sm {regIdError ? 'border-red-300' : ''}" />
					{#if regIdError}<div class="text-red-500 text-xs mb-2">{regIdError}</div>{/if}
					<input type="text" bind:value={regName} placeholder="Nombre completo *" required class="w-full rounded-xl border border-gray-200 px-4 py-3 mb-2 focus:border-primary focus:outline-none text-sm" />
					<input type="email" bind:value={regEmail} placeholder="Correo electrónico *" required class="w-full rounded-xl border border-gray-200 px-4 py-3 mb-2 focus:border-primary focus:outline-none text-sm" />
					<input type="tel" bind:value={regPhone} placeholder="Teléfono" class="w-full rounded-xl border border-gray-200 px-4 py-3 mb-2 focus:border-primary focus:outline-none text-sm" />
					<input type="text" bind:value={regAddress} placeholder="Dirección" class="w-full rounded-xl border border-gray-200 px-4 py-3 mb-3 focus:border-primary focus:outline-none text-sm" />
					<div class="grid grid-cols-2 gap-2">
						<button class="touch-btn bg-gray-100 text-gray-700 rounded-xl py-3 font-medium" on:click={handleRegistrationCancel}>Cancelar</button>
						<button class="touch-btn bg-primary text-white rounded-xl py-3 font-semibold disabled:opacity-50"
							on:click={submitRegistration}
							disabled={loading || !regValid}>{loading ? 'Registrando...' : 'Continuar'}</button>
					</div>
				</div>
			{/if}

			{#if step === 'presetType'}
				<div class="card p-4 mb-4">
					<h3 class="text-sm font-semibold text-gray-700 mb-3">¿Cómo desea despachar?</h3>
					<div class="grid gap-2">
						<button class="touch-btn w-full p-4 rounded-xl border-2 border-gray-200 hover:border-primary text-left" on:click={() => selectPresetType('MONEY')}>
							<div class="font-semibold text-gray-800">💵 Por Monto</div>
							<div class="text-xs text-gray-500">"Póngame $20 de {selectedHose?.grade_name}"</div>
						</button>
						<button class="touch-btn w-full p-4 rounded-xl border-2 border-gray-200 hover:border-primary text-left" on:click={() => selectPresetType('VOLUME')}>
							<div class="font-semibold text-gray-800">⛽ Por Galones</div>
							<div class="text-xs text-gray-500">"Póngame 5 galones de {selectedHose?.grade_name}"</div>
						</button>
						<button class="touch-btn w-full p-4 rounded-xl border-2 border-gray-200 hover:border-primary text-left" on:click={() => selectPresetType('FULL')}>
							<div class="font-semibold text-gray-800">🛢️ Llenar Tanque</div>
							<div class="text-xs text-gray-500">Sin límite, hasta que se llene</div>
						</button>
					</div>
					<button class="touch-btn w-full mt-2 bg-gray-100 text-gray-500 rounded-xl py-2 text-sm" on:click={handlePresetTypeBack}>← Volver</button>
				</div>
			{/if}

			{#if step === 'presetValue'}
				<div class="card p-4 mb-4">
					{#if isPublicSector && creditLimitForProduct > 0 && presetType === 'MONEY'}
					<div class="bg-blue-50 border border-blue-200 rounded-xl p-3 mb-3">
						<div class="text-sm text-blue-700">Cupo disponible: <span class="font-bold">${creditLimitForProduct.toFixed(2)}</span></div>
					</div>
					{/if}
					{#if presetType === 'MONEY'}
						<h3 class="text-sm font-semibold text-gray-700 mb-3">Monto a despachar</h3>
						<input type="number" bind:value={presetValue} placeholder="0.00" step="0.01" min="1"
							class="w-full rounded-xl border border-gray-200 px-4 py-3 text-2xl text-center font-bold focus:border-primary focus:outline-none mb-3" />
						<div class="flex flex-wrap gap-2 mb-3">
							{#each moneyQuick as btn}
								<button class="touch-btn px-4 py-2 rounded-lg bg-gray-100 text-gray-700 text-sm font-medium hover:bg-gray-200" on:click={() => setQuickAmount(btn)}>${btn}</button>
							{/each}
						</div>
					{:else if presetType === 'VOLUME'}
						<h3 class="text-sm font-semibold text-gray-700 mb-3">Galones a despachar</h3>
						<input type="number" bind:value={presetValue} placeholder="0.00" step="0.01" min="0.1"
							class="w-full rounded-xl border border-gray-200 px-4 py-3 text-2xl text-center font-bold focus:border-primary focus:outline-none mb-3" />
						<div class="flex flex-wrap gap-2 mb-3">
							{#each gallonQuick as btn}
								<button class="touch-btn px-4 py-2 rounded-lg bg-gray-100 text-gray-700 text-sm font-medium hover:bg-gray-200" on:click={() => setQuickAmount(btn)}>{btn} gal</button>
							{/each}
						</div>
					{:else}
						<h3 class="text-sm font-semibold text-gray-700 mb-3">Llenar tanque</h3>
						<p class="text-sm text-gray-500 mb-3">El despacho continuará hasta que el tanque esté lleno.</p>
					{/if}

					{#if error}<div class="bg-red-50 text-red-600 text-sm text-center rounded-lg py-2 mb-3">{error}</div>{/if}

					<div class="grid grid-cols-2 gap-2">
						<button class="touch-btn bg-gray-100 text-gray-500 rounded-xl py-3 font-medium" on:click={handlePresetValueBack}>← Volver</button>
						<button class="touch-btn bg-green-500 hover:bg-green-600 text-white rounded-xl py-3 text-lg font-bold disabled:opacity-50"
							on:click={handleAuthorize}
							disabled={loading || (presetType !== 'FULL' && (!presetValue || parseFloat(presetValue) <= 0))}>
							{loading ? 'Autorizando...' : 'Autorizar'}
						</button>
					</div>
				</div>
			{/if}

			{#if step === 'authorizing'}
				<div class="text-center py-10">
					<div class="w-10 h-10 border-4 border-primary border-t-transparent rounded-full animate-spin mx-auto mb-4"></div>
					<p class="text-gray-500">Autorizando despacho...</p>
				</div>
			{/if}

			{#if step === 'done'}
				<div class="text-center py-8">
					<div class="w-16 h-16 rounded-full bg-green-100 flex items-center justify-center mx-auto mb-4"><span class="text-3xl">✅</span></div>
					<h3 class="text-lg font-semibold text-gray-800 mb-1">Despacho Autorizado</h3>
					<p class="text-sm text-gray-500 mb-4">El cliente puede cargar combustible.</p>
					<button class="touch-btn w-full bg-gray-100 text-gray-700 rounded-xl py-4 font-medium" on:click={handleBackToDashboard}>Volver al Inicio</button>
				</div>
			{/if}
		{/if}

		<!-- COLLECT MODE -->
		{#if mode === 'collect' && collectOrder}
			{#if step === 'summary'}
				<div class="text-center mb-6">
					<div class="w-16 h-16 rounded-full bg-green-100 flex items-center justify-center mx-auto mb-3"><span class="text-3xl">✅</span></div>
					<h3 class="text-lg font-semibold text-gray-800">Despacho Completado</h3>
					<p class="text-sm text-gray-500">#{collectOrder.orderId}</p>
				</div>
				<div class="card p-4 mb-4">
					<div class="space-y-2">
						<div class="flex justify-between text-sm"><span class="text-gray-500">Volumen</span><span class="font-medium">{finalVolume} {unitAbbr}</span></div>
						<div class="flex justify-between text-sm"><span class="text-gray-500">Precio</span><span class="font-medium">${Number(collectOrder.unitPrice ?? 0).toFixed(3)}/{unitAbbr}</span></div>
						{#if collectOrder.customerName}<div class="flex justify-between text-sm"><span class="text-gray-500">Cliente</span><span class="font-medium">{collectOrder.customerName}</span></div>{/if}
						{#if collectOrder.plate}<div class="flex justify-between text-sm"><span class="text-gray-500">Placa</span><span class="font-medium font-mono">{collectOrder.plate}</span></div>{/if}
						<hr class="border-gray-100" />
						<div class="flex justify-between text-lg font-bold"><span>TOTAL</span><span class="text-primary">${finalAmount.toFixed(2)}</span></div>
					</div>
				</div>
				<button class="touch-btn w-full bg-primary text-white rounded-xl py-4 text-lg font-semibold" on:click={() => step = 'payment'}>Cobrar Venta</button>
				<button class="touch-btn w-full mt-2 py-2 text-sm text-gray-400 hover:text-gray-600" on:click={startChangeBilling}>
					Cambiar facturación →
				</button>
			{/if}

			{#if step === 'changeBilling'}
				<div class="card p-4 mb-4">
					<h3 class="text-sm font-semibold text-gray-700 mb-1">Cambiar facturación</h3>
					<p class="text-xs text-gray-400 mb-3">La placa <span class="font-mono font-semibold">{collectOrder.plate || 'sin placa'}</span> no cambia. Busque a quién facturar por cédula, RUC, pasaporte o documento del exterior.</p>
					<IdTypeTabs idType={changeBillingIdType} on:select={(e) => { changeBillingIdType = e.detail; changeBillingIdNumber = ''; changeBillingError = ''; }} />
					<div class="flex gap-2 mb-3">
						<input type="text" inputmode={idNumberInputMode(changeBillingIdType)} bind:value={changeBillingIdNumber} maxlength={idNumberMaxLength(changeBillingIdType)}
							placeholder={idNumberPlaceholder(changeBillingIdType)}
							class="flex-1 rounded-xl border border-gray-200 px-4 py-3 focus:border-primary focus:outline-none"
							on:keydown={(e) => e.key === 'Enter' && handleChangeBillingSearch()} />
						<button class="touch-btn bg-primary text-white rounded-xl px-6 py-3 font-semibold disabled:opacity-50"
							on:click={handleChangeBillingSearch} disabled={!changeBillingValid || changeBillingLoading}>
							{changeBillingLoading ? '...' : 'Buscar'}
						</button>
					</div>
					{#if changeBillingError}
						<div class="bg-red-50 text-red-600 text-sm text-center rounded-lg py-2 mb-3">{changeBillingError}</div>
					{/if}
					{#if changeBillingCanRegister}
						<CustomerForm
							mode="registration"
							plate={collectOrder.plate || ''}
							initialIdType={changeBillingIdType}
							initialIdNumber={changeBillingIdNumber}
							onSubmit={handleChangeBillingRegister}
							onCancel={() => { changeBillingCanRegister = false; changeBillingError = ''; }}
							loading={changeBillingLoading}
						/>
					{/if}
					<div class="mt-3">
						<button class="touch-btn w-full bg-gray-100 text-gray-700 rounded-xl py-3 font-medium" on:click={cancelChangeBilling}>
							Cancelar
						</button>
					</div>
				</div>
			{/if}

			{#if step === 'payment' && !confirmed}
				{#if isPublicSector}
				<!-- Public Sector Credit: no cash, just confirm -->
				<div class="card p-4 mb-4">
					<h3 class="text-sm font-semibold text-gray-700 mb-3">
						{publicContractType === 'NO_INDEFINIDO' ? '🏛️ Despacho Sector Público' : '🤝 Despacho a Crédito Directo'}
					</h3>
					<div class="bg-amber-50 rounded-xl p-4 mb-3">
						<div class="text-sm text-amber-700">Contrato: {publicContractCode}</div>
						<div class="text-xs text-amber-600 mt-1">No se cobra en efectivo. Se descuenta del cupo.</div>
						{#if creditMethodMissing}
							<div class="text-xs text-red-600 mt-2 font-semibold">
								No hay forma de pago configurada para contratos {creditPanelLabel(publicContractType)}. Avisar al administrador.
							</div>
						{/if}
					</div>
					<div class="bg-gray-50 rounded-xl p-3 mb-3">
						<div class="flex justify-between text-sm"><span class="text-gray-500">Total</span><span class="font-bold">${finalAmount.toFixed(2)}</span></div>
						<div class="flex justify-between text-sm mt-1"><span class="text-gray-500">Volumen</span><span>{finalVolume} {unitAbbr}</span></div>
					</div>
					<button class="touch-btn w-full bg-primary text-white rounded-xl py-4 font-bold text-lg" on:click={handleCollect} disabled={collecting || confirmed || creditMethodMissing}>
						{collecting ? '⏳ Procesando...' : '✅ Confirmar despacho a crédito'}
					</button>
				</div>
				{:else}
				{@const received = parseFloat(receivedAmount) || 0}
				{@const realChange = Math.max(0, received - finalAmount)}
				<div class="card p-4 mb-4">
					<h3 class="text-sm font-semibold text-gray-700 mb-3">Forma de pago</h3>
					<div class="grid grid-cols-2 gap-2 mb-3">
						{#each counterPaymentMethods as method}
							<button class="touch-btn py-3 rounded-xl border-2 text-sm font-medium transition-colors {paymentMethodId === method.payment_method_id ? 'border-primary bg-primary/5 text-primary' : 'border-gray-200 text-gray-600 hover:border-gray-300'}"
								on:click={() => { paymentMethodId = method.payment_method_id; referenceCode = ''; }}>{method.name}</button>
						{/each}
					</div>
					{#if needsReference}
						<input type="text" bind:value={referenceCode} maxlength="100" placeholder="Cuenta + Nro. de cheque / voucher" class="w-full rounded-xl border border-gray-200 px-4 py-3 text-sm mb-3 focus:border-primary focus:outline-none" />
						<div class="text-xs text-gray-400 mb-3 -mt-2">{referenceCode.length}/100</div>
					{/if}
					<div class="bg-gray-50 rounded-xl p-3 mb-3">
						<div class="flex justify-between text-sm mb-2"><span class="text-gray-500">Total a cobrar</span><span class="font-bold">${finalAmount.toFixed(2)}</span></div>
						{#if paymentMethodId === 1}
							<div class="flex items-center gap-2">
								<span class="text-sm text-gray-500">Recibido</span>
								<span class="text-lg">$</span>
								<input type="number" bind:value={receivedAmount} placeholder="0.00" step="0.01" min="0"
									class="flex-1 rounded-lg border border-gray-200 px-3 py-2 text-right font-bold focus:border-primary focus:outline-none" />
							</div>
							{#if realChange > 0}
								<div class="flex justify-between text-sm mt-2 pt-2 border-t border-gray-200"><span class="text-green-600">Vuelto</span><span class="font-bold text-green-600">${realChange.toFixed(2)}</span></div>
							{/if}
						{/if}
					</div>
					{#if error}<div class="bg-red-50 text-red-600 text-sm text-center rounded-lg py-2 mb-3">{error}</div>{/if}
					<button class="touch-btn w-full bg-green-500 hover:bg-green-600 text-white rounded-xl py-4 text-lg font-bold disabled:opacity-50"
						on:click={() => confirmingPayment = true} disabled={!canConfirmPayment || loading || collecting}>Confirmar — Cobrar ${finalAmount.toFixed(2)}</button>
				</div>
			{/if}
			{/if}

			{#if confirmingPayment}
				<div class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" on:click={() => confirmingPayment = false}>
					<div class="bg-white rounded-2xl p-6 m-4 max-w-sm w-full shadow-xl" on:click|stopPropagation>
						<h3 class="text-lg font-semibold text-gray-800 mb-2">¿Confirmar cobro?</h3>
						<div class="text-sm text-gray-500 mb-4">
							<div class="flex justify-between"><span>Total</span><span class="font-bold">${finalAmount.toFixed(2)}</span></div>
							<div class="flex justify-between"><span>Método</span><span>{selectedPaymentMethod?.name}</span></div>
							{#if paymentMethodId === 1 && parseFloat(receivedAmount) > 0}
								<div class="flex justify-between"><span>Recibido</span><span>${parseFloat(receivedAmount).toFixed(2)}</span></div>
								{#if Math.max(0, parseFloat(receivedAmount) - finalAmount) > 0}
									<div class="flex justify-between text-green-600"><span>Vuelto</span><span class="font-bold">${Math.max(0, parseFloat(receivedAmount) - finalAmount).toFixed(2)}</span></div>
								{/if}
							{/if}
						</div>
						<div class="grid grid-cols-2 gap-2">
							<button class="touch-btn bg-gray-100 text-gray-700 rounded-xl py-3 font-medium" on:click={() => confirmingPayment = false} disabled={collecting}>Cancelar</button>
							<button class="touch-btn bg-green-500 text-white rounded-xl py-3 font-semibold disabled:opacity-50"
								on:click={() => { confirmingPayment = false; handleCollect(); }} disabled={collecting}>{collecting ? '⏳ Procesando...' : 'Sí, Cobrar'}</button>
						</div>
					</div>
				</div>
			{/if}

			{#if confirmed}
				<div class="card p-4 mb-4 bg-green-50 border-green-200">
					<div class="text-center text-green-700 font-semibold mb-1">✅ Cobrado</div>
					<div class="text-center text-green-600">{selectedPaymentMethod?.name} · ${finalAmount.toFixed(2)}</div>
					{#if referenceCode}<div class="text-xs text-green-500 text-center mt-1">Transacción: {referenceCode}</div>{/if}
				</div>

				{#if printPolicy === 'ASK' && !printing && !hasPrinted}
					<div class="card p-4 mb-4 text-center">
						<p class="text-gray-700 mb-3">¿El cliente desea ticket?</p>
						{#if printError}
							<div class="bg-red-50 text-red-600 text-sm rounded-lg py-2 mb-3">⚠️ Impresora no disponible</div>
						{/if}
						<div class="grid grid-cols-2 gap-2">
							<button class="touch-btn bg-blue-600 text-white rounded-xl py-3 font-semibold" on:click={doPrint}>🖨 SÍ</button>
							<button class="touch-btn bg-gray-200 text-gray-700 rounded-xl py-3 font-medium" on:click={handleNewSale}>✗ NO</button>
						</div>
					</div>
				{:else if printing}
					<div class="text-center text-sm text-blue-600 py-4">🖨 Imprimiendo ticket...</div>
				{:else}
					{#if hasPrinted}
						<div class="card p-4 mb-4 bg-green-50 border-green-200 text-center">
							{#if printSent}
								<p class="text-green-700 font-semibold mb-1">✅ Impresión enviada</p>
								<p class="text-green-500 text-xs">Regresando al dashboard...</p>
							{/if}
							<div class="grid grid-cols-2 gap-2 mt-2">
								<button class="touch-btn bg-blue-600 text-white rounded-xl py-3 font-semibold" on:click={doPrint}>🖨 Reimprimir</button>
								<button class="touch-btn bg-gray-200 text-gray-700 rounded-xl py-3 font-medium" on:click={handleNewSale}>Nueva Venta</button>
							</div>
						</div>
					{:else if printError}
						<div class="card p-4 mb-4 text-center">
							<div class="bg-red-50 text-red-600 text-sm rounded-lg py-2 mb-3">⚠️ Impresora no disponible</div>
							<div class="grid grid-cols-2 gap-2">
								<button class="touch-btn bg-blue-600 text-white rounded-xl py-3 font-semibold" on:click={doPrint}>🖨 Reintentar</button>
								<button class="touch-btn bg-gray-200 text-gray-700 rounded-xl py-3 font-medium" on:click={handleNewSale}>Continuar sin ticket</button>
							</div>
						</div>
					{:else}
						<button class="touch-btn w-full bg-primary text-white rounded-xl py-4 text-lg font-semibold" on:click={handleNewSale}>Nueva Venta</button>
					{/if}
				{/if}
			{/if}
		{/if}
		{/if}
	</main>
</div>
