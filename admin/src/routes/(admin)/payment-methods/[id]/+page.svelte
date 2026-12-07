<script lang="ts">
  import { goto } from '$app/navigation';
  import { page } from '$app/stores';
  import { ArrowLeft, Save } from 'lucide-svelte';
  import { api } from '$lib/api/api';
  import { toast } from '$lib/utils/toast';

  let pmId=$derived($page.params.id); let isNew=$derived(pmId==='new');
  let form=$state({code:'',name:'',sri_code:'20',requires_reference:false,is_active:true,is_counter_payment:true,credit_contract_type:''});
  let loading=$state(false); let error=$state('');

  // A method bound to a contract type is never a manual button (backend enforces
  // it too): picking a contract type unchecks "En caja".
  $effect(() => {
    if (form.credit_contract_type) form.is_counter_payment = false;
  });

  async function init(){if(!isNew){try{const r=await api.get<any>(`/payment-methods/${pmId}`);form={code:r.code,name:r.name,sri_code:r.sri_code,requires_reference:r.requires_reference,is_active:r.is_active,is_counter_payment:r.is_counter_payment ?? true,credit_contract_type:r.credit_contract_type ?? ''}}catch(e:any){error=e.message}}}
  $effect(() => { init(); });

  async function handleSubmit(e:Event){e.preventDefault();loading=true;error='';
    try{const body:any={name:form.name,sri_code:form.sri_code,requires_reference:form.requires_reference,is_active:form.is_active,is_counter_payment:form.credit_contract_type ? false : form.is_counter_payment,credit_contract_type:form.credit_contract_type || null};
      if(isNew){body.code=form.code;await api.post('/payment-methods',body);toast.success('Método creado')}
      else{await api.put(`/payment-methods/${pmId}`,body);toast.success('Método actualizado')}
      goto('/payment-methods')}catch(e:any){error=e.message;toast.error(e.message)}finally{loading=false}
  }
</script>
<div>
  <div class="flex items-center gap-4 mb-6"><button onclick={()=>goto('/payment-methods')} class="p-2 text-gray-500 hover:text-gray-700 hover:bg-gray-100 rounded-lg"><ArrowLeft class="w-5 h-5"/></button><h1 class="text-2xl font-bold text-gray-900">{isNew?'Nuevo Método':'Editar Método'}</h1></div>
  {#if error}<div class="bg-red-50 border border-red-200 rounded-lg p-4 text-red-700 mb-6">{error}</div>{/if}
  <div class="bg-white rounded-lg shadow-sm border border-gray-200 p-6 max-w-2xl">
    <form onsubmit={handleSubmit} class="space-y-4">
      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div class="space-y-1"><label class="block text-sm font-medium text-gray-700">Código <span class="text-red-500">*</span></label><input type="text" bind:value={form.code} required disabled={!isNew} class="block w-full px-3 py-2 text-sm border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 disabled:bg-gray-100"/></div>
        <div class="space-y-1"><label class="block text-sm font-medium text-gray-700">Nombre <span class="text-red-500">*</span></label><input type="text" bind:value={form.name} required class="block w-full px-3 py-2 text-sm border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500"/></div>
        <div class="space-y-1"><label class="block text-sm font-medium text-gray-700">Código SRI</label><input type="text" bind:value={form.sri_code} class="block w-full px-3 py-2 text-sm border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500"/></div>
        <div class="space-y-1 flex items-end pb-1"><label class="inline-flex items-center gap-2 cursor-pointer"><input type="checkbox" bind:checked={form.requires_reference} class="w-4 h-4 text-primary-500 border-gray-300 rounded"/><span class="text-sm text-gray-700">Requiere Referencia</span></label></div>
        <div class="space-y-1 flex items-end pb-1"><label class="inline-flex items-center gap-2 cursor-pointer"><input type="checkbox" bind:checked={form.is_active} class="w-4 h-4 text-primary-500 border-gray-300 rounded"/><span class="text-sm text-gray-700">Activo</span></label></div>
        <div class="space-y-1 flex items-end pb-1">
          <label class="inline-flex items-center gap-2 {form.credit_contract_type ? 'opacity-60 cursor-not-allowed' : 'cursor-pointer'}">
            <input type="checkbox" bind:checked={form.is_counter_payment} disabled={!!form.credit_contract_type} class="w-4 h-4 text-primary-500 border-gray-300 rounded"/>
            <span class="text-sm text-gray-700">Se puede elegir en caja</span>
          </label>
        </div>
        <div class="space-y-1 md:col-span-2">
          <label class="block text-sm font-medium text-gray-700">Solo para contratos de tipo</label>
          <select bind:value={form.credit_contract_type} class="block w-full px-3 py-2 text-sm border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500">
            <option value="">— Ninguno (método normal de caja) —</option>
            <option value="NO_INDEFINIDO">NO_INDEFINIDO — Sector público (SERCOP)</option>
            <option value="INDEFINIDO">INDEFINIDO — Crédito directo</option>
          </select>
          <p class="text-xs text-gray-500">Si eliges un tipo de contrato, el método deja de mostrarse en la pantalla de cobro: el POS lo resuelve solo cuando el vehículo tiene ese contrato.</p>
        </div>
      </div>
      <div class="flex justify-end gap-3 pt-4 border-t border-gray-200">
        <button type="button" onclick={()=>goto('/payment-methods')} class="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-lg hover:bg-gray-50">Cancelar</button>
        <button type="submit" disabled={loading} class="inline-flex items-center gap-2 px-4 py-2 bg-primary-500 text-white text-sm font-medium rounded-lg hover:bg-primary-600 disabled:opacity-50"><Save class="w-4 h-4"/>{loading?'Guardando...':'Guardar'}</button>
      </div>
    </form>
  </div>
</div>
