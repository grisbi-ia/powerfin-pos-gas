<script lang="ts">
	import { createEventDispatcher } from 'svelte';
	import { ID_TYPES, ID_TYPE_LABELS, type IdType } from '$lib/utils/id-validation';

	/**
	 * Shared row of identification tabs: Cédula · RUC · PAS · EXT.
	 *
	 * `EXT` (documento del exterior, SRI 08) is deliberately generic: one tab for
	 * every non-passport foreign document (DNI de Perú, CPF de Brasil, RUC
	 * extranjero…), so the row still fits on a small touch screen. Four buttons
	 * in one grid, short labels.
	 */
	export let idType: IdType;
	/** Disables every tab except the active one (e.g. while saving). */
	export let disabled = false;

	const dispatch = createEventDispatcher<{ select: IdType }>();

	function select(type: IdType) {
		if (disabled || type === idType) return;
		dispatch('select', type);
	}
</script>

<div class="grid grid-cols-4 gap-1.5 mb-3" role="group" aria-label="Tipo de identificación">
	{#each ID_TYPES as type}
		<button
			type="button"
			aria-pressed={idType === type}
			class="py-2 rounded-lg text-xs sm:text-sm font-medium transition-colors
				{idType === type ? 'bg-primary text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'}"
			on:click={() => select(type)}
			disabled={disabled}
		>
			{ID_TYPE_LABELS[type]}
		</button>
	{/each}
</div>
