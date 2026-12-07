<template>
	<AppLayout
		title="Settings"
		subtitle="Changes show straight away. Save to apply them for everyone; leave without saving to undo."
	>
		<template #actions>
			<button
				v-if="changed"
				type="button"
				class="h-9 rounded-md border border-gray-300 bg-white px-4 text-sm font-semibold hover:bg-gray-50"
				@click="undo"
			>
				Undo changes
			</button>
			<button
				type="button"
				class="h-9 rounded-md bg-brand-700 px-5 text-sm font-semibold text-white hover:bg-brand-800 disabled:opacity-60"
				:disabled="!canSave || saving || !changed"
				@click="save"
			>
				{{ saving ? "Saving…" : "Save" }}
			</button>
		</template>

		<p v-if="!canSave" class="rounded-lg bg-amber-50 px-4 py-3 text-sm text-amber-900">
			Only a System Manager can change these settings.
		</p>
		<p
			v-if="message"
			class="rounded-lg px-4 py-3 text-sm"
			:class="error ? 'bg-red-50 text-red-800' : 'bg-green-50 text-green-800'"
		>
			{{ message }}
		</p>

    <div role="tablist" aria-label="Settings" class="mb-5 flex gap-1 border-b border-gray-200">
      <button
        v-for="t in TABS"
        :key="t.id"
        type="button"
        role="tab"
        :aria-selected="tab === t.id"
        class="-mb-px flex h-11 items-center gap-2 border-b-[3px] px-4 font-medium"
        :class="tab === t.id ? 'border-brand-700 font-semibold text-brand-800' : 'border-transparent text-gray-600 hover:text-gray-900'"
        @click="tab = t.id"
      >
        <LucideIcon :name="t.icon" class="h-4 w-4" />{{ t.label }}
      </button>
    </div>

    <div v-if="tab === 'workflow'" class="max-w-xl">
      <section class="flex flex-col gap-4 rounded-xl border border-gray-200 bg-white px-5 py-4">
        <div>
          <h2 class="text-base font-bold">Admission Status Permissions</h2>
          <p class="mt-1 text-sm text-gray-600">Which roles can change a Patient Visit's Admission Status (Admitted ↔ Discharged). System Manager can always do this; pick any other roles that should be able to as well.</p>
        </div>
        <p v-if="workflowLoading" class="text-sm text-gray-500">Loading…</p>
        <div v-else class="divide-y divide-gray-100 rounded-md border border-gray-200">
          <label v-for="r in allRoles" :key="r" class="flex items-center gap-2.5 px-3 py-2 hover:bg-gray-50">
            <input
              type="checkbox"
              :checked="workflowDraft.admission_status_roles.includes(r)"
              :disabled="!canSave"
              class="h-4 w-4 rounded border-gray-300 text-brand-700 focus:ring-brand-600"
              @change="toggleWorkflowRole(r, $event.target.checked)"
            />
            <span class="text-sm">{{ r }}</span>
          </label>
          <p v-if="!allRoles.length" class="px-3 py-2 text-xs text-gray-500">No roles found.</p>
        </div>
      </section>
    </div>

    <div v-else-if="tab === 'appearance'" class="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
      <section class="flex min-w-0 flex-col gap-5 rounded-xl border border-gray-200 bg-white px-5 py-4">
        <FormSection title="Logo & name" icon="image">
          <div class="flex flex-col gap-1">
            <span class="ctl-label">Logo</span>
            <div class="flex items-center gap-3">
              <span class="flex h-14 w-14 shrink-0 items-center justify-center rounded-lg border border-dashed border-gray-300 bg-gray-50 p-1">
                <img :src="draft.logo || defaultLogo" alt="" class="h-full w-full object-contain" />
              </span>
              <div class="flex flex-col gap-1.5">
                <label class="flex h-8 cursor-pointer items-center gap-1.5 rounded-md bg-gray-100 px-3 text-sm font-medium hover:bg-gray-200" :class="!canSave && 'pointer-events-none opacity-60'">
                  <LucideIcon name="upload" class="h-4 w-4" />{{ uploading ? 'Uploading…' : 'Upload logo' }}
                  <input type="file" accept="image/*" class="sr-only" :disabled="!canSave || uploading" @change="upload($event.target.files[0])" />
                </label>
                <button v-if="draft.logo" type="button" class="text-left text-xs text-gray-600 hover:underline" :disabled="!canSave" @click="draft.logo = ''">Use default logo</button>
              </div>
            </div>
          </div>
          <TextField id="app_name" v-model="draft.app_name" label="App name" :readonly="!canSave" placeholder="LCH HMIS" />
          <TextField id="hospital_name" v-model="draft.hospital_name" label="Hospital name" :readonly="!canSave" placeholder="Shown under the app name" />
        </FormSection>

				<!-- One step per colour: pick it (its standard shade), or type any code (user, 2026-10-27: no shade row). -->
				<FormSection
					v-for="k in KINDS"
					:key="k.key"
					:title="k.title"
					:icon="k.icon"
					:cols="1"
				>
					<div class="flex flex-col gap-1.5">
						<span class="ctl-label">Colour</span>
						<div class="flex flex-wrap items-center gap-2.5">
							<button
								v-for="f in k.families"
								:key="f.name"
								type="button"
								:title="f.name"
								:aria-label="f.name"
								:aria-pressed="family[k.key] === f.name"
								:disabled="!canSave"
								class="h-9 w-9 rounded-full"
								:style="swatchStyle(f.hex, family[k.key] === f.name)"
								@click="pickFamily(k, f)"
							/>
							<label
								class="ml-1 flex h-9 items-center gap-2 rounded-md bg-gray-100 px-2.5"
								:title="'Any other colour'"
							>
								<input
									type="color"
									:value="draft[k.field]"
									:disabled="!canSave"
									class="h-6 w-7 cursor-pointer border-0 bg-transparent p-0"
									:aria-label="`Pick any ${k.word}`"
									@input="pickCustom(k, $event.target.value)"
								/>
								<input
									:value="draft[k.field]"
									:readonly="!canSave"
									maxlength="7"
									class="w-20 bg-transparent font-mono text-sm uppercase focus:outline-none"
									:aria-label="`${k.word} code`"
									@change="pickCustom(k, $event.target.value)"
								/>
							</label>
						</div>
					</div>
				</FormSection>

				<div>
					<button
						type="button"
						class="text-sm font-medium text-brand-700 hover:underline disabled:opacity-60"
						:disabled="!canSave"
						@click="restoreDefault"
					>
						Back to the standard look
					</button>
				</div>
			</section>

      <!-- A small sample of each themed part, next to the real app around it. -->
      <aside class="flex min-w-0 flex-col gap-3 self-start rounded-xl border border-gray-200 bg-white px-5 py-4">
        <span class="text-xs font-semibold uppercase tracking-wide text-gray-500">Preview</span>
        <SectionTitle icon="users-round" title="Patient Registration">
          <span class="rounded-md bg-accent-500 px-2 py-0.5 text-xs font-bold text-white">OP</span>
        </SectionTitle>
        <FormSection title="Basic details" icon="user-round" :cols="2">
          <TextField id="pv_first" model-value="Lakshmi" label="First Name" reqd />
          <TextField id="pv_full" model-value="Lakshmi Ramesh" label="Full Name" readonly />
        </FormSection>
        <div class="flex items-center gap-2 pt-1">
          <span class="flex h-9 items-center rounded-md bg-brand-700 px-4 text-sm font-semibold text-white">Save registration</span>
          <span class="flex h-9 items-center rounded-md border border-gray-300 px-4 text-sm font-semibold">Cancel</span>
        </div>
      </aside>
    </div>

    <div v-else-if="tab === 'print'" class="flex flex-col gap-5">
      <!-- HUB -->
      <div v-if="printView === 'hub'" class="flex flex-col gap-5">
        <section class="flex flex-wrap items-center gap-4 rounded-xl border border-gray-200 bg-white px-5 py-4">
          <span class="flex h-12 w-12 shrink-0 items-center justify-center rounded-lg border border-dashed border-gray-300 bg-gray-50">
            <LucideIcon name="building-2" class="h-5 w-5 text-gray-400" />
          </span>
          <div class="min-w-0 flex-1">
            <h3 class="text-sm font-semibold">{{ printDraft.hospital_name || 'Hospital Identity' }}</h3>
            <p class="mt-0.5 text-xs text-gray-600">Name, address, phone, email and footer note shown on every printout's letterhead.</p>
          </div>
          <button type="button" class="h-9 shrink-0 rounded-md bg-gray-100 px-4 text-sm font-semibold hover:bg-gray-200" @click="printView = 'identity'">Edit Hospital Identity</button>
        </section>

        <div>
          <h2 class="mb-2 text-xs font-semibold uppercase tracking-wide text-gray-500">Pick a form to customize its print fields</h2>
          <div class="relative mb-3 max-w-sm">
            <LucideIcon name="search" class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" />
            <input
              v-model="fieldDoctypeSearch"
              type="text"
              placeholder="Search a form (only forms with a Print Format show up)"
              class="h-9 w-full rounded-md border border-gray-300 bg-white pl-9 pr-3 text-sm placeholder:text-gray-400"
              @focus="fieldSearchOpen = true"
              @blur="onFieldSearchBlur"
            />
            <div
              v-if="fieldSearchOpen"
              class="absolute left-0 right-0 top-full z-10 mt-1 max-h-72 overflow-y-auto rounded-md border border-gray-200 bg-white py-1 shadow-lg"
            >
              <button
                v-for="d in filteredFieldDoctypes"
                :key="d.doctype"
                type="button"
                class="flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-sm hover:bg-gray-50"
                @mousedown.prevent="selectFieldDoctypeFromSearch(d.doctype)"
              >
                <span class="min-w-0 flex-1">
                  <span class="block truncate font-medium">{{ d.doctype }}</span>
                  <span class="block text-xs text-gray-500">{{ d.field_count }} real fields</span>
                </span>
                <span class="shrink-0 inline-flex items-center gap-1 text-[10px] font-semibold" :class="d.wired ? 'text-green-700' : 'text-amber-700'">
                  <LucideIcon :name="d.wired ? 'check-circle-2' : 'circle-dashed'" class="h-3 w-3" />{{ d.wired ? 'Connected' : 'Not yet connected' }}
                </span>
              </button>
              <p v-if="!filteredFieldDoctypes.length" class="px-3 py-2 text-sm text-gray-500">No form matches "{{ fieldDoctypeSearch }}".</p>
            </div>
          </div>
          <div v-if="filteredFieldDoctypes.length" class="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <button
              v-for="d in filteredFieldDoctypes"
              :key="d.doctype"
              type="button"
              class="rounded-xl border border-gray-200 bg-white px-4 py-3 text-left hover:border-brand-400"
              @click="openFieldsFor(d.doctype)"
            >
              <div class="text-sm font-semibold">{{ d.doctype }}</div>
              <div class="mt-1 text-xs text-gray-600">{{ d.field_count }} real fields</div>
              <span class="mt-1.5 inline-flex items-center gap-1 text-[10px] font-semibold" :class="d.wired ? 'text-green-700' : 'text-amber-700'">
                <LucideIcon :name="d.wired ? 'check-circle-2' : 'circle-dashed'" class="h-3 w-3" />{{ d.wired ? 'Connected to printout' : 'Not yet connected' }}
              </span>
            </button>
          </div>
          <p v-else class="rounded-lg bg-gray-50 px-4 py-3 text-sm text-gray-500">No form matches "{{ fieldDoctypeSearch }}" among the forms that have a Print Format.</p>
        </div>
      </div>

      <!-- FIELD PICKER -->
      <div v-else-if="printView === 'fields'" class="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <section class="flex min-w-0 flex-col gap-4 rounded-xl border border-gray-200 bg-white px-5 py-4">
          <button type="button" class="flex w-fit items-center gap-1.5 text-xs font-medium text-gray-600 hover:text-gray-900" @click="printView = 'hub'">
            <LucideIcon name="arrow-left" class="h-3.5 w-3.5" />Back to Print Settings
          </button>
          <div>
            <h2 class="text-base font-bold">{{ selectedFieldDoctype }} · Print Fields</h2>
            <p v-if="!currentDoctypeWired" class="mt-2 rounded-md bg-amber-50 px-3 py-2 text-xs text-amber-900">This form's Print Format hasn't been connected to these settings yet - changes save, but won't show on the actual printout until it is.</p>
          </div>

          <FormSection v-if="selectedFieldDoctype === 'Billing'" title="Billing print" icon="receipt" :cols="1">
            <label class="flex items-start gap-2.5">
              <input v-model="printDraft.show_gst_breakup" type="checkbox" :true-value="1" :false-value="0" :disabled="!canSave" class="mt-0.5 h-4 w-4 rounded border-gray-300 text-brand-700 focus:ring-brand-600" />
              <span class="text-sm">
                <span class="font-medium">Show GST / CGST / SGST breakup on Billing Receipt</span>
                <span class="block text-xs text-gray-600">GST isn't a stored field - it's summed from each bill item's own GST amount. This only controls that summed total on the printout; per-line GST already shows regardless.</span>
              </span>
            </label>
          </FormSection>

          <p v-if="fieldsLoading" class="text-sm text-gray-500">Loading fields…</p>
          <template v-else>
            <div>
              <div class="mb-1.5 text-xs font-semibold uppercase tracking-wide text-gray-500">Required <span class="text-gray-400">({{ requiredFields.length }})</span></div>
              <div class="divide-y divide-gray-100 rounded-md border border-gray-200 bg-gray-50">
                <div v-for="f in requiredFields" :key="f.fieldname" class="flex items-center gap-2.5 px-3 py-2">
                  <input type="checkbox" checked disabled class="h-4 w-4 rounded border-gray-300 opacity-70" />
                  <span class="flex-1 text-sm text-gray-600">{{ f.label }}</span>
                  <span class="font-mono text-[10px] text-gray-400">{{ f.fieldtype }}</span>
                  <span class="rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-bold text-amber-700">Required</span>
                </div>
                <p v-if="!requiredFields.length" class="px-3 py-2 text-xs text-gray-500">No mandatory fields on this form.</p>
              </div>
            </div>

            <div>
              <div class="mb-1.5 text-xs font-semibold uppercase tracking-wide text-gray-500">Optional <span class="text-gray-400">({{ optionalFields.length }})</span></div>
              <div class="max-h-[420px] divide-y divide-gray-100 overflow-y-auto rounded-md border border-gray-200">
                <label v-for="f in optionalFields" :key="f.fieldname" class="flex items-center gap-2.5 px-3 py-2 hover:bg-gray-50">
                  <input
                    type="checkbox"
                    :checked="!isFieldHidden(selectedFieldDoctype, f.fieldname)"
                    :disabled="!canSave"
                    class="h-4 w-4 rounded border-gray-300 text-brand-700 focus:ring-brand-600"
                    @change="toggleField(selectedFieldDoctype, f.fieldname, $event.target.checked)"
                  />
                  <span class="flex-1 text-sm" :class="isFieldHidden(selectedFieldDoctype, f.fieldname) && 'text-gray-400 line-through'">{{ f.label }}</span>
                  <span class="font-mono text-[10px] text-gray-400">{{ f.fieldtype }}</span>
                </label>
                <p v-if="!optionalFields.length" class="px-3 py-2 text-xs text-gray-500">No optional fields on this form.</p>
              </div>
            </div>
          </template>
        </section>

        <aside class="flex min-w-0 flex-col gap-3 self-start rounded-xl border border-gray-200 bg-white px-5 py-4">
          <span class="text-xs font-semibold uppercase tracking-wide text-gray-500">Preview</span>
          <div class="rounded-lg border border-gray-200 bg-white p-4 text-[12px] text-gray-900" style="font-family: Arial, Helvetica, sans-serif">
            <div class="border-b-2 border-black pb-2 text-center">
              <div class="text-sm font-bold">{{ printDraft.hospital_name || 'HOSPITAL NAME' }}</div>
              <div class="text-[10px] italic text-gray-600">{{ printDraft.tagline }}</div>
              <div class="mt-0.5 text-[11px] font-bold">{{ printDraft.address }}</div>
            </div>
            <div class="mt-2.5 text-sm font-bold">{{ selectedFieldDoctype }}</div>

            <template v-if="isBillingPreview">
              <!-- Patient & Record Details -->
              <div class="mt-2.5 overflow-hidden rounded border border-gray-300">
                <div class="border-b border-black bg-gray-50 px-2.5 py-1.5 text-[11px] font-bold uppercase tracking-wide">Patient &amp; Record Details</div>
                <div class="grid grid-cols-2">
                  <div v-for="(f, i) in billingDetailFields" :key="f.fieldname" class="flex gap-1.5 px-2.5 py-1.5" :class="i > 1 && 'border-t border-gray-100'">
                    <dt class="min-w-[42%] font-semibold text-gray-600">{{ f.label }}</dt>
                    <dd class="min-w-0 truncate">{{ sampleFor(f.fieldtype) }}</dd>
                  </div>
                  <p v-if="!billingDetailFields.length" class="col-span-2 px-2.5 py-3 text-center text-gray-400">No fields selected to show.</p>
                </div>
              </div>

              <!-- Bill Items - real per-line GST already exists on Sales Bill Item, sample rows shown here -->
              <div class="mt-2.5 overflow-hidden rounded border border-gray-300">
                <div class="border-b border-black bg-gray-50 px-2.5 py-1.5 text-[11px] font-bold uppercase tracking-wide">Bill Items (Pharmacy + Service)</div>
                <table class="w-full text-[11px]">
                  <tr class="border-b border-gray-300 bg-gray-50 text-left">
                    <th class="px-2.5 py-1 font-semibold">Item</th>
                    <th class="px-2.5 py-1 text-right font-semibold">Qty</th>
                    <th class="px-2.5 py-1 text-right font-semibold">Rate</th>
                    <th class="px-2.5 py-1 text-right font-semibold">GST %</th>
                    <th class="px-2.5 py-1 text-right font-semibold">CGST</th>
                    <th class="px-2.5 py-1 text-right font-semibold">SGST</th>
                    <th class="px-2.5 py-1 text-right font-semibold">Net</th>
                  </tr>
                  <tr v-for="row in BILLING_SAMPLE_ROWS" :key="row.item" class="border-t border-gray-100">
                    <td class="px-2.5 py-1">{{ row.item }}</td>
                    <td class="px-2.5 py-1 text-right">{{ row.qty }}</td>
                    <td class="px-2.5 py-1 text-right">{{ row.rate }}</td>
                    <td class="px-2.5 py-1 text-right">{{ row.gst }}</td>
                    <td class="px-2.5 py-1 text-right">{{ row.cgst }}</td>
                    <td class="px-2.5 py-1 text-right">{{ row.sgst }}</td>
                    <td class="px-2.5 py-1 text-right">{{ row.net }}</td>
                  </tr>
                </table>
              </div>

              <!-- Bill Total - CGST/SGST/Total GST highlighted exactly like the prototype, gated by the Billing Print tab's own toggle -->
              <div class="mt-2.5 overflow-hidden rounded border border-gray-300">
                <div class="border-b border-black bg-gray-50 px-2.5 py-1.5 text-[11px] font-bold uppercase tracking-wide">Bill Total</div>
                <div class="divide-y divide-gray-100">
                  <div v-for="r in billingTotalRows" :key="r.key" class="flex justify-between px-2.5 py-1">
                    <span>{{ r.label }}</span><span>{{ r.value }}</span>
                  </div>
                  <template v-if="printDraft.show_gst_breakup">
                    <div class="flex justify-between bg-blue-50 px-2.5 py-1"><span>Taxable Amount</span><span>₹1,050.00</span></div>
                    <div class="flex justify-between bg-blue-50 px-2.5 py-1"><span>CGST <span class="text-[9px] font-bold text-blue-600">(new)</span></span><span>₹7.50</span></div>
                    <div class="flex justify-between bg-blue-50 px-2.5 py-1"><span>SGST <span class="text-[9px] font-bold text-blue-600">(new)</span></span><span>₹7.50</span></div>
                    <div class="flex justify-between bg-blue-50 px-2.5 py-1"><span>Total GST <span class="text-[9px] font-bold text-blue-600">(new)</span></span><span>₹15.00</span></div>
                  </template>
                  <div v-if="isShown('net_amount')" class="flex justify-between border-t border-black px-2.5 py-1 font-bold"><span>Net Amount</span><span>₹1,065.00</span></div>
                </div>
              </div>

              <!-- Payment -->
              <div v-if="billingPaymentRows.length" class="mt-2.5 overflow-hidden rounded border border-gray-300">
                <div class="border-b border-black bg-gray-50 px-2.5 py-1.5 text-[11px] font-bold uppercase tracking-wide">Payment</div>
                <div class="divide-y divide-gray-100">
                  <div v-for="r in billingPaymentRows" :key="r.key" class="flex justify-between px-2.5 py-1">
                    <span>{{ r.label }}</span><span>{{ r.value }}</span>
                  </div>
                </div>
              </div>
            </template>

            <template v-else-if="isPurchaseBillPreview">
              <!-- Purchase Bill Details - fixed 4-cell rows, same shape as the real
                   Print Format's own table: a hidden field leaves its cell blank
                   rather than reflowing the rest, so this matches exactly. -->
              <div class="mt-2.5 overflow-hidden rounded border border-gray-300">
                <div class="border-b border-black bg-gray-50 px-2.5 py-1.5 text-[11px] font-bold uppercase tracking-wide">Purchase Bill Details</div>
                <div class="grid grid-cols-4">
                  <div v-for="(cell, i) in purchaseBillGridCells" :key="i" class="min-w-0 px-2 py-1.5" :class="i > 3 && 'border-t border-gray-100'">
                    <template v-if="!cell.hidden">
                      <dt class="truncate text-[9px] font-bold uppercase tracking-wide text-gray-500">{{ cell.label }}</dt>
                      <dd class="truncate font-semibold">{{ cell.value }}</dd>
                    </template>
                  </div>
                </div>
              </div>

              <!-- Items -->
              <div class="mt-2.5 overflow-hidden rounded border border-gray-300">
                <div class="border-b border-black bg-gray-50 px-2.5 py-1.5 text-[11px] font-bold uppercase tracking-wide">Items</div>
                <table class="w-full text-[11px]">
                  <tr class="border-b border-gray-300 bg-gray-50 text-left">
                    <th class="px-2.5 py-1 font-semibold">Product</th>
                    <th class="px-2.5 py-1 font-semibold">Batch</th>
                    <th class="px-2.5 py-1 text-right font-semibold">Qty</th>
                    <th class="px-2.5 py-1 text-right font-semibold">Rate</th>
                    <th class="px-2.5 py-1 text-right font-semibold">Taxable</th>
                    <th class="px-2.5 py-1 text-right font-semibold">CGST</th>
                    <th class="px-2.5 py-1 text-right font-semibold">SGST</th>
                    <th class="px-2.5 py-1 text-right font-semibold">Total</th>
                  </tr>
                  <tr v-for="row in PURCHASE_BILL_SAMPLE_ROWS" :key="row.item" class="border-t border-gray-100">
                    <td class="px-2.5 py-1">{{ row.item }}</td>
                    <td class="px-2.5 py-1">{{ row.batch }}</td>
                    <td class="px-2.5 py-1 text-right">{{ row.qty }}</td>
                    <td class="px-2.5 py-1 text-right">{{ row.rate }}</td>
                    <td class="px-2.5 py-1 text-right">{{ row.taxable }}</td>
                    <td class="px-2.5 py-1 text-right">{{ row.cgst }}</td>
                    <td class="px-2.5 py-1 text-right">{{ row.sgst }}</td>
                    <td class="px-2.5 py-1 text-right">{{ row.total }}</td>
                  </tr>
                </table>
              </div>

              <!-- One plain totals list, right-aligned, rule only above the two
                   running totals - exactly like the real printout, not a grid of boxes. -->
              <div class="mt-2.5 ml-auto w-[70%]">
                <div
                  v-for="r in purchaseBillTotalRows"
                  :key="r.key"
                  class="flex justify-between px-0.5 py-1"
                  :class="[r.grand && 'border-t border-black font-bold', r.groupStart && 'mt-1.5']"
                >
                  <span>{{ r.label }}</span><span>{{ r.value }}</span>
                </div>
              </div>
            </template>

            <!-- Bordered section + header bar, same as every real Print Format's own .section/.section-head -->
            <div v-else class="mt-2.5 overflow-hidden rounded border border-gray-300">
              <div class="border-b border-black bg-gray-50 px-2.5 py-1.5 text-[11px] font-bold uppercase tracking-wide">{{ selectedFieldDoctype }} Details</div>
              <div class="grid grid-cols-2">
                <div v-for="(f, i) in shownPreviewFields" :key="f.fieldname" class="flex gap-1.5 px-2.5 py-1.5" :class="i > 1 && 'border-t border-gray-100'">
                  <dt class="min-w-[42%] font-semibold text-gray-600">{{ f.label }}</dt>
                  <dd class="min-w-0 truncate">{{ sampleFor(f.fieldtype) }}</dd>
                </div>
                <p v-if="!shownPreviewFields.length" class="col-span-2 px-2.5 py-3 text-center text-gray-400">No fields selected to show.</p>
              </div>
            </div>

            <!-- Signature footer, same real labels each doctype's own Print Format already uses -->
            <div class="mt-5 flex justify-between gap-8 border-t border-black pt-2.5">
              <div v-for="label in sigLabels" :key="label" class="flex-1 text-center text-[10.5px] text-gray-600">
                <div class="mb-1 h-6 border-t border-gray-400"></div>{{ label }}
              </div>
            </div>
          </div>
          <p class="text-xs text-gray-600">Fields shown here are exactly what's checked on the left - this is what the real print format's own details section and signature footer look like.</p>
        </aside>
      </div>

      <!-- HOSPITAL IDENTITY -->
      <div v-else class="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <section class="flex min-w-0 flex-col gap-5 rounded-xl border border-gray-200 bg-white px-5 py-4">
          <button type="button" class="flex w-fit items-center gap-1.5 text-xs font-medium text-gray-600 hover:text-gray-900" @click="printView = 'hub'">
            <LucideIcon name="arrow-left" class="h-3.5 w-3.5" />Back to Print Settings
          </button>
          <FormSection title="Hospital identity on printouts" icon="building-2">
            <div class="flex flex-col gap-1 span-row">
              <span class="ctl-label">Logo</span>
              <div class="flex items-center gap-3">
                <span class="flex h-14 w-14 shrink-0 items-center justify-center rounded-lg border border-dashed border-gray-300 bg-gray-50 p-1">
                  <img v-if="printDraft.logo" :src="printDraft.logo" alt="" class="h-full w-full object-contain" />
                  <LucideIcon v-else name="building-2" class="h-5 w-5 text-gray-300" />
                </span>
                <div class="flex flex-col gap-1.5">
                  <label class="flex h-8 cursor-pointer items-center gap-1.5 rounded-md bg-gray-100 px-3 text-sm font-medium hover:bg-gray-200" :class="!canSave && 'pointer-events-none opacity-60'">
                    <LucideIcon name="upload" class="h-4 w-4" />{{ logoUploading ? 'Uploading…' : 'Upload logo' }}
                    <input type="file" accept="image/*" class="sr-only" :disabled="!canSave || logoUploading" @change="uploadLogo($event.target.files[0])" />
                  </label>
                  <button v-if="printDraft.logo" type="button" class="text-left text-xs text-gray-600 hover:underline" :disabled="!canSave" @click="printDraft.logo = ''">Use default logo</button>
                </div>
              </div>
              <span class="text-xs text-gray-600">Shown next to the hospital name on every printout's letterhead. Every doctor/hospital using this app sets their own here.</span>
            </div>
            <TextField id="pf_hospital_name" v-model="printDraft.hospital_name" label="Hospital name" :readonly="!canSave" placeholder="LANDOUR COMMUNITY HOSPITAL" />
            <TextField id="pf_tagline" v-model="printDraft.tagline" label="Tagline" :readonly="!canSave" placeholder="(A unit of ...)" />
            <TextField id="pf_phone" v-model="printDraft.phone" label="Phone" :readonly="!canSave" />
            <TextField id="pf_email" v-model="printDraft.email" label="Email" :readonly="!canSave" />
            <TextField id="pf_address" v-model="printDraft.address" type="textarea" label="Address" :readonly="!canSave" class="span-row" />
            <TextField id="pf_footer" v-model="printDraft.footer_note" type="textarea" label="Footer note" :readonly="!canSave" placeholder="Shown at the bottom of every printout. Leave blank for none." class="span-row" />
          </FormSection>
        </section>

        <aside class="flex min-w-0 flex-col gap-3 self-start rounded-xl border border-gray-200 bg-white px-5 py-4">
          <span class="text-xs font-semibold uppercase tracking-wide text-gray-500">Preview</span>
          <div class="rounded-lg border border-gray-200 bg-gray-50 px-4 py-4 text-center">
            <img v-if="printDraft.logo" :src="printDraft.logo" alt="" class="mx-auto mb-2 h-10 object-contain" />
            <div class="text-sm font-bold">{{ printDraft.hospital_name || 'Hospital Name' }}</div>
            <div class="text-[11px] italic text-gray-600">{{ printDraft.tagline }}</div>
            <div class="mt-1 text-xs font-bold">{{ printDraft.address }}</div>
            <div class="text-[11px] font-bold text-gray-600">
              <template v-if="printDraft.phone">Ph: {{ printDraft.phone }}</template
              ><template v-if="printDraft.phone && printDraft.email">, </template
              ><template v-if="printDraft.email">E-mail: {{ printDraft.email }}</template>
            </div>
          </div>
          <p class="text-xs text-gray-600">This is what every existing Print Format's letterhead will show - saving here updates it everywhere, nothing else needs editing.</p>
          <p v-if="printDraft.footer_note" class="rounded-md bg-gray-50 px-3 py-2 text-center text-[11px] text-gray-600">{{ printDraft.footer_note }}</p>
        </aside>
      </div>
    </div>
  </AppLayout>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import AppLayout from '@/components/AppLayout.vue'
import SectionTitle from '@/components/SectionTitle.vue'
import FormSection from '@/components/FormSection.vue'
import TextField from '@/components/TextField.vue'
import LucideIcon from '@/components/LucideIcon.vue'
import { api, errorText } from '@/data/api'
import { hasRole } from '@/data/session'
import { DEFAULT_THEME, theme, applyTheme, saveTheme, relightened } from '@/data/theme'

// Colour families. Each hex is the family's standard shade - the brand
// anchor (700) for the main colour, the accent anchor (500) for the second.
// Picking a family then offers five shades of it, light to dark (user,
// 2026-10-24: "if they choose red - light, dark, more light - they can choose").
const BRAND_FAMILIES = [
	// The CHW app's colours, with their own hand-made shades in theme.js;
	// CHW green (its banner colour) is the default.
	{ name: "CHW green", hex: "#245535" },
	{ name: "CHW navy", hex: "#031530" },
	{ name: "Ocean blue", hex: "#0B5B8C" },
	{ name: "Blue", hex: "#1E4FA8" },
	{ name: "Indigo", hex: "#3B3F8F" },
	{ name: "Teal", hex: "#0F5F5A" },
	{ name: "Green", hex: "#1F6B3A" },
	{ name: "Red", hex: "#A3242B" },
	{ name: "Maroon", hex: "#7A1F2B" },
	{ name: "Purple", hex: "#5B2C83" },
	{ name: "Graphite", hex: "#2F3640" },
];
const ACCENT_FAMILIES = [
	{ name: "CHW navy", hex: "#2E4B85" },
	{ name: "CHW green", hex: "#367D4D" },
	{ name: "Orange", hex: "#EA6A12" },
	{ name: "Amber", hex: "#D99A06" },
	{ name: "Red", hex: "#DC3A32" },
	{ name: "Rose", hex: "#D9466F" },
	{ name: "Green", hex: "#2E9E55" },
	{ name: "Teal", hex: "#1A9A8F" },
	{ name: "Blue", hex: "#2F7FD6" },
];
// The five shades offered, each from the colour's own lightness: two lighter
// (+ % points), the colour itself, two darker (x factor). The main colour
// carries white text (top bar, buttons), so its lightest stays at or under
// 50% lightness to keep that text readable.
const KINDS = [
	{
		key: "brand",
		field: "brand_color",
		title: "Main colour — top bar, section headings, buttons",
		icon: "paint-bucket",
		word: "main colour",
		families: BRAND_FAMILIES,
		steps: [14, 7, 0, 0.82, 0.66],
		maxL: 50,
	},
	{
		key: "accent",
		field: "accent_color",
		title: "Second colour — tags and small highlights",
		icon: "sparkles",
		word: "second colour",
		families: ACCENT_FAMILIES,
		steps: [22, 11, 0, 0.86, 0.72],
		maxL: 82,
	},
];
const SHADE_LABELS = ["Light", "Medium", "Standard", "Dark", "Darker"];
const toHex = (rgb) =>
	`#${rgb.map((v) => v.toString(16).padStart(2, "0")).join("")}`.toUpperCase();

function shadeChoicesOf(kind, familyHex) {
	return kind.steps.map((change, i) => ({
		label: SHADE_LABELS[i],
		// Standard is the family colour exactly, so a saved default maps back to it.
		hex:
			change === 0
				? familyHex.toUpperCase()
				: toHex(relightened(familyHex, change, Math.max(kind.maxL, 0))),
	}));
}
function shadeChoices(kind) {
	const f = kind.families.find((x) => x.name === family[kind.key]);
	return f ? shadeChoicesOf(kind, f.hex) : [];
}
// The family a saved colour belongs to (one of its five shades), else none -
// a colour typed in or picked freely shows no family.
function familyOf(kind, hex) {
	return (
		kind.families.find((f) => shadeChoicesOf(kind, f.hex).some((s) => same(s.hex, hex)))
			?.name || ""
	);
}

const defaultLogo = `${import.meta.env.BASE_URL}logo-mark.png`;
const canSave = computed(() => hasRole("System Manager"));

const TABS = [
  { id: 'appearance', label: 'Appearance', icon: 'palette' },
  { id: 'print', label: 'Print Format', icon: 'printer' },
  { id: 'workflow', label: 'Permissions', icon: 'shield-check' },
]
const tab = ref('appearance')

// What is saved now, and what is being edited. The edit previews live on
// every screen; leaving without saving puts the saved look back.
const savedTheme = ref({ ...theme });
const draft = reactive({ ...theme });
const isHex = (v) => /^#[0-9a-fA-F]{6}$/.test(v || "");
const same = (a, b) => String(a).toUpperCase() === String(b).toUpperCase();

watch(
	draft,
	(d) => {
		if (isHex(d.brand_color) && isHex(d.accent_color)) applyTheme({ ...d });
	},
	{ deep: true }
);

// Print Format - what prints on the letterhead and the Billing Receipt's
// GST breakup. A real doctype (Hospital Print Settings), not a theme
// default, so it's its own draft/saved pair, loaded separately below.
const PRINT_KEYS = ['logo', 'hospital_name', 'tagline', 'address', 'phone', 'email', 'footer_note']
const DEFAULT_PRINT = { logo: '', hospital_name: '', tagline: '', address: '', phone: '', email: '', footer_note: '', show_gst_breakup: 1, hidden_print_fields: [] }
const savedPrint = ref({ ...DEFAULT_PRINT, hidden_print_fields: [] })
const printDraft = reactive({ ...DEFAULT_PRINT, hidden_print_fields: [] })

onMounted(async () => {
  try {
    const loaded = await api('metta.api.get_print_settings')
    savedPrint.value = { ...DEFAULT_PRINT, ...loaded }
    Object.assign(printDraft, savedPrint.value)
  } catch (err) {
    error.value = true
    message.value = errorText(err) || 'Could not load print settings.'
  }
  try {
    fieldDoctypeList.value = await api('metta.api.get_print_field_doctypes')
  } catch (err) {
    error.value = true
    message.value = errorText(err) || 'Could not load the field list.'
  }
  workflowLoading.value = true
  try {
    const loaded = await api('metta.api.get_workflow_settings')
    allRoles.value = loaded.all_roles || []
    savedWorkflow.admission_status_roles = [...(loaded.admission_status_roles || [])]
    workflowDraft.admission_status_roles = [...(loaded.admission_status_roles || [])]
  } catch (err) {
    error.value = true
    message.value = errorText(err) || 'Could not load permission settings.'
  } finally {
    workflowLoading.value = false
  }
})

// Permissions tab - which roles (besides System Manager, always allowed)
// may flip a Patient Visit's Admission Status. A real doctype (Hospital
// Workflow Settings), same pattern as Print Format's own draft/saved pair.
const workflowLoading = ref(false)
const allRoles = ref([])
const savedWorkflow = reactive({ admission_status_roles: [] })
const workflowDraft = reactive({ admission_status_roles: [] })
function toggleWorkflowRole(role, checked) {
  workflowDraft.admission_status_roles = checked
    ? [...workflowDraft.admission_status_roles, role]
    : workflowDraft.admission_status_roles.filter((r) => r !== role)
}
function sameRoleSets(a, b) {
  const sa = new Set(a || [])
  const sb = new Set(b || [])
  return sa.size === sb.size && [...sa].every((r) => sb.has(r))
}
const workflowChanged = computed(() => !sameRoleSets(workflowDraft.admission_status_roles, savedWorkflow.admission_status_roles))

// Print Format has its own 3 views, same shape as the prototype: a hub
// (identity summary + every doctype that has a real Print Format), a field
// picker per doctype, and the identity editor. All share the one printDraft.
const printView = ref('hub')
const fieldDoctypeList = ref([]) // [{doctype, field_count, wired}], real metadata from the server
const fieldDoctypeSearch = ref('')
const fieldSearchOpen = ref(false)
// Search only ever narrows this same real list - never opens up every
// doctype in the system, so a result always has an actual Print Format
// behind it (never a dead end that saves but does nothing).
const filteredFieldDoctypes = computed(() => {
  const q = fieldDoctypeSearch.value.trim().toLowerCase()
  if (!q) return fieldDoctypeList.value
  return fieldDoctypeList.value.filter((d) => d.doctype.toLowerCase().includes(q))
})
function onFieldSearchBlur() {
  // mousedown.prevent on the dropdown rows fires before this, so a click still registers
  fieldSearchOpen.value = false
}
function selectFieldDoctypeFromSearch(doctype) {
  fieldSearchOpen.value = false
  fieldDoctypeSearch.value = ''
  openFieldsFor(doctype)
}
const selectedFieldDoctype = ref('')
const availableFields = ref([]) // real field metadata for selectedFieldDoctype
const fieldsLoading = ref(false)

function openFieldsFor(doctype) {
  printView.value = 'fields'
  loadFieldsFor(doctype)
}

async function loadFieldsFor(doctype) {
  selectedFieldDoctype.value = doctype
  fieldsLoading.value = true
  try {
    availableFields.value = await api('metta.api.get_doctype_print_fields', { doctype })
  } catch (err) {
    error.value = true
    message.value = errorText(err) || 'Could not load fields.'
    availableFields.value = []
  } finally {
    fieldsLoading.value = false
  }
}

const currentDoctypeWired = computed(
  () => fieldDoctypeList.value.find((d) => d.doctype === selectedFieldDoctype.value)?.wired ?? false,
)
const requiredFields = computed(() => availableFields.value.filter((f) => f.reqd))
const optionalFields = computed(() => availableFields.value.filter((f) => !f.reqd))
// Exactly what the real print format's details section would show right
// now: every required field, plus whichever optional ones aren't hidden -
// in the doctype's own field order, not grouped by required/optional.
const shownPreviewFields = computed(() =>
  availableFields.value.filter((f) => f.reqd || !isFieldHidden(selectedFieldDoctype.value, f.fieldname)),
)
function isShown(fieldname) {
  return shownPreviewFields.value.some((f) => f.fieldname === fieldname)
}

// Billing's preview is richer than the generic field grid - real line-item
// GST already exists per row (Sales Bill Item), so the preview shows it the
// same way the real Billing Receipt format does: an item table and a Bill
// Total box, with the summed CGST/SGST/Total GST highlighted when the
// Billing Print tab's own GST toggle is on. Sample numbers match the
// Print Settings Hub prototype, for continuity with what's already been reviewed.
const isBillingPreview = computed(() => selectedFieldDoctype.value === 'Billing')
const BILLING_SAMPLE_ROWS = [
  { item: 'Paracetamol 500mg (x10)', qty: 10, rate: '4.50', gst: '12%', cgst: '2.70', sgst: '2.70', net: '50.40' },
  { item: 'Amoxicillin 250mg (x10)', qty: 10, rate: '8.00', gst: '12%', cgst: '4.80', sgst: '4.80', net: '89.60' },
  { item: 'Consultation - General Medicine', qty: 1, rate: '500.00', gst: '—', cgst: '0.00', sgst: '0.00', net: '500.00' },
]
const BILLING_CURRENCY_LABEL = {
  total_pharmacy_amount: 'Total Pharmacy Amount',
  total_service_amount: 'Total Service Amount',
  charity_amount: 'Charity Amount',
  net_amount: 'Net Amount',
  payable_amount: 'Payable Amount',
  advance_adjusted: 'Advance Adjusted',
  amount_collected: 'Amount Collected Now',
  amount_due: 'Amount Due',
}
const BILLING_CURRENCY_SAMPLE = {
  total_pharmacy_amount: '140.00',
  total_service_amount: '500.00',
  charity_amount: '0.00',
  net_amount: '1,065.00',
  payable_amount: '1,065.00',
  advance_adjusted: '3,150.00',
  amount_collected: '5,000.00',
  amount_due: '565.00',
}
const BILLING_TOTAL_FIELDS = ['total_pharmacy_amount', 'total_service_amount', 'charity_amount']
const BILLING_PAYMENT_FIELDS = ['payable_amount', 'advance_adjusted', 'amount_collected', 'amount_due']
const billingDetailFields = computed(() =>
  shownPreviewFields.value.filter(
    (f) => ![...BILLING_TOTAL_FIELDS, 'net_amount', ...BILLING_PAYMENT_FIELDS].includes(f.fieldname),
  ),
)
function billingRows(keys) {
  return keys.filter(isShown).map((k) => ({ key: k, label: BILLING_CURRENCY_LABEL[k], value: `₹${BILLING_CURRENCY_SAMPLE[k]}` }))
}
const billingTotalRows = computed(() => billingRows(BILLING_TOTAL_FIELDS))
const billingPaymentRows = computed(() => billingRows(BILLING_PAYMENT_FIELDS))

// Purchase Bill gets the same real-section treatment as Billing: a 4-column
// identity grid, an item table, and a single right-aligned totals list -
// matching the real Purchase Bill Print format's own layout exactly (fixed
// 4-cell rows, blank cell when a field's hidden, not reflowed; one totals
// list with a rule only above the two running totals).
const isPurchaseBillPreview = computed(() => selectedFieldDoctype.value === 'Purchase Bill')
const PURCHASE_BILL_GRID = [
  { label: 'Invoice No', value: '1' },
  { label: 'Invoice Date', value: '24-09-2026' },
  { label: 'Purchase No', value: 'PR-2026-00046', fieldname: 'purchase_receipt' },
  { label: 'Purchase Date', value: '24/09/2026' },
  { label: 'Supplier Name', value: 'Sharmia' },
  { label: 'Phone', value: '1234567898' },
  { label: 'GST Number', value: '12' },
  { label: 'Order Number', value: 'PO-2026-00044' },
  { label: 'Payment Mode', value: '—' },
  { label: 'Approved By', value: '—', fieldname: 'approved_by' },
  { label: 'Approved Date', value: '—', fieldname: 'approved_date_time' },
  { label: 'Status', value: 'Pending Approval', fieldname: 'status' },
]
const purchaseBillGridCells = computed(() =>
  PURCHASE_BILL_GRID.map((cell) => ({ ...cell, hidden: cell.fieldname ? !isShown(cell.fieldname) : false })),
)
const PURCHASE_BILL_SAMPLE_ROWS = [
  { item: 'Amoxicillin 250mg', batch: 'B-220', qty: 50, rate: '20.00', taxable: '1,000.00', cgst: '60.00', sgst: '60.00', total: '1,120.00' },
  { item: 'Paracetamol 500mg', batch: 'B-115', qty: 100, rate: '5.00', taxable: '500.00', cgst: '30.00', sgst: '30.00', total: '560.00' },
]
const PURCHASE_BILL_TOTAL_DEFS = [
  { key: 'subtotal', label: 'Subtotal (Taxable Amount)', value: '₹1,500.00' },
  { key: 'discount', label: 'Discount', value: '₹0.00' },
  { key: '_cgst', label: 'CGST Amount', value: '₹90.00', always: true },
  { key: '_sgst', label: 'SGST Amount', value: '₹90.00', always: true },
  { key: '_igst', label: 'IGST Amount', value: '₹0.00', always: true },
  { key: 'gst_amount', label: 'Total GST', value: '₹180.00' },
  { key: 'round_off', label: 'Round Off', value: '₹0.00' },
  { key: 'total_amount', label: 'Net Amount', value: '₹1,680.00', grand: true },
  { key: 'payment_terms_days', label: 'Payment Terms (Days)', value: '30', groupStart: true },
  { key: 'due_date', label: 'Due Date', value: '24-10-2026' },
  { key: '_payment_status', label: 'Payment Status', value: 'Unpaid', always: true },
  { key: 'amount_paid', label: 'Amount Paid', value: '₹0.00' },
  { key: 'balance_due', label: 'Balance Due', value: '₹1,680.00', grand: true },
]
const purchaseBillTotalRows = computed(() => PURCHASE_BILL_TOTAL_DEFS.filter((r) => r.always || isShown(r.key)))

// A placeholder per fieldtype for the live preview - there's no real record
// to show sample values from here, just what shape of value each field
// would hold, same spirit as the prototype's own SAMPLE map.
const FIELDTYPE_SAMPLE = {
  Date: '19-11-2026',
  Datetime: '19-11-2026 11:20 AM',
  Time: '11:20 AM',
  Int: '42',
  Float: '42.5',
  Currency: '₹0.00',
  Percent: '10%',
  Check: 'No',
  'Small Text': 'Sample note text',
  'Long Text': 'Sample note text',
  Link: 'Sample Reference',
  Select: 'Option',
}
function sampleFor(fieldtype) {
  return FIELDTYPE_SAMPLE[fieldtype] || 'Sample text'
}

// The exact signature-line labels each doctype's own real Print Format
// already uses (read straight from metta/fixtures/print_format.json), so
// the preview's footer matches the real printout, not a generic guess.
const SIGNATURE_LABELS = {
  Appointment: ['Patient / Attendant Signature', 'Front Desk Signature'],
  'Patient Registration': ['Patient / Attendant Signature', 'Front Desk Signature'],
  'Patient Visit': ['Patient / Attendant Signature', 'Front Desk Signature'],
  'Doctor Consultation': ["Doctor's Signature", 'Hospital Seal'],
  Billing: ['Patient / Attendant Signature', 'Billing Desk Signature'],
  'Discharge Bill': ['Patient / Attendant Signature', 'Billing Desk Signature'],
  'Discharge Summary': ['Doctor Signature', 'Nurse Signature'],
  'Nurse Interventions': ['Doctor Signature', 'Nurse Signature'],
  'Bed Transfer': ['Nurse Signature', 'Ward In-charge Signature'],
  'Patient Advance': ['Patient / Attendant Signature', 'Front Desk Signature'],
  'Diagnostic Test': ['Lab Technician', 'Pathologist'],
  'Purchase Order': ['Prepared By', 'Approved By'],
  'Purchase Bill': ['Entered By', 'Verified / Approved By'],
  'Purchase Receipt': ['Received By', 'Approved By'],
  'Purchase Return': ['Prepared By', 'Approved By'],
  'Quality Inspection': ['Store Keeper', 'Inspected By'],
  'Material Issue': ['Issued By', 'Received By (Department)'],
  'Stock Adjustment': ['Counted By', 'Approved By'],
  'Stock Reconciliation': ['Counted By', 'Approved By'],
  'Stock Transfer': ['Dispatched By', 'Received By'],
  'Sales Return': ['Patient / Attendant Signature', 'Front Desk Signature'],
  'Payment Entry': ['Prepared By', 'Approved By'],
}
const sigLabels = computed(() => SIGNATURE_LABELS[selectedFieldDoctype.value] || ['Signature', 'Signature'])

function isFieldHidden(doctype, fieldname) {
  return printDraft.hidden_print_fields.some((r) => r.for_doctype === doctype && r.fieldname === fieldname)
}
function toggleField(doctype, fieldname, show) {
  if (show) {
    printDraft.hidden_print_fields = printDraft.hidden_print_fields.filter(
      (r) => !(r.for_doctype === doctype && r.fieldname === fieldname),
    )
  } else {
    printDraft.hidden_print_fields = [...printDraft.hidden_print_fields, { for_doctype: doctype, fieldname }]
  }
}
function sameFieldSets(a, b) {
  const key = (r) => `${r.for_doctype}::${r.fieldname}`
  const sa = new Set((a || []).map(key))
  const sb = new Set((b || []).map(key))
  return sa.size === sb.size && [...sa].every((k) => sb.has(k))
}

const printChanged = computed(
  () =>
    [...PRINT_KEYS, 'show_gst_breakup'].some((k) => (printDraft[k] ?? '') !== (savedPrint.value[k] ?? '')) ||
    !sameFieldSets(printDraft.hidden_print_fields, savedPrint.value.hidden_print_fields),
)

const changed = computed(
  () => Object.keys(DEFAULT_THEME).some((k) => (draft[k] || '') !== (savedTheme.value[k] || '')) || printChanged.value || workflowChanged.value,
)

// Selected family per colour, found from the colour now in use.
const family = reactive({ brand: "", accent: "" });
function syncFamilies() {
	for (const k of KINDS) family[k.key] = familyOf(k, draft[k.field]);
}
syncFamilies();

function pickFamily(kind, f) {
	family[kind.key] = f.name;
	draft[kind.field] = shadeChoicesOf(kind, f.hex)[2].hex; // its Standard shade
}
function pickCustom(kind, value) {
	const v = String(value || "")
		.trim()
		.toUpperCase();
	if (!isHex(v)) return;
	draft[kind.field] = v;
	family[kind.key] = familyOf(kind, v);
}

function swatchStyle(hex, on) {
	return {
		background: hex,
		boxShadow: on ? `0 0 0 2px #fff, 0 0 0 4px ${hex}` : "none",
		cursor: canSave.value ? "pointer" : "default",
	};
}

function undo() {
  Object.assign(draft, savedTheme.value)
  syncFamilies()
  Object.assign(printDraft, savedPrint.value)
  workflowDraft.admission_status_roles = [...savedWorkflow.admission_status_roles]
}
function restoreDefault() {
	Object.assign(draft, DEFAULT_THEME);
	syncFamilies();
}

const saving = ref(false);
const message = ref("");
const error = ref(false);
async function save() {
  if (!isHex(draft.brand_color) || !isHex(draft.accent_color)) {
    error.value = true
    message.value = 'Colours must look like #0B5B8C.'
    return
  }
  saving.value = true
  message.value = ''
  try {
    savedTheme.value = await saveTheme({ ...draft })
    Object.assign(draft, { ...DEFAULT_THEME, ...Object.fromEntries(Object.entries(savedTheme.value).filter(([, v]) => v)) })
    savedTheme.value = { ...draft }

    if (printChanged.value) {
      const savedP = await api('metta.api.save_print_settings', { settings: { ...printDraft } })
      savedPrint.value = { ...DEFAULT_PRINT, ...savedP }
      Object.assign(printDraft, savedPrint.value)
    }

    if (workflowChanged.value) {
      const savedW = await api('metta.api.save_workflow_settings', { admission_status_roles: workflowDraft.admission_status_roles })
      savedWorkflow.admission_status_roles = [...(savedW.admission_status_roles || [])]
      workflowDraft.admission_status_roles = [...savedWorkflow.admission_status_roles]
    }

    error.value = false
    message.value = 'Saved. Everyone sees the new look the next time a page loads.'
  } catch (err) {
    error.value = true
    message.value = errorText(err) || 'Could not save.'
  } finally {
    saving.value = false
  }
}

// Frappe's own upload endpoint (public file, so the logo shows on the login page too).
const uploading = ref(false);
async function upload(file) {
	if (!file) return;
	uploading.value = true;
	message.value = "";
	try {
		const fd = new FormData();
		fd.append("file", file, file.name);
		fd.append("is_private", "0");
		const res = await fetch("/api/method/upload_file", {
			method: "POST",
			headers: window.csrf_token ? { "X-Frappe-CSRF-Token": window.csrf_token } : {},
			body: fd,
		});
		const data = await res.json();
		if (!res.ok) throw new Error(data?._server_messages || data?.exception || "Upload failed");
		draft.logo = data.message.file_url;
	} catch (err) {
		error.value = true;
		message.value = errorText(err) || "Upload failed.";
	} finally {
		uploading.value = false;
	}
}

// Same upload endpoint as the Appearance logo above - this one just writes
// into printDraft.logo (the letterhead logo) instead of draft.logo (the
// on-screen app logo). Every hospital using this app sets its own here.
const logoUploading = ref(false)
async function uploadLogo(file) {
  if (!file) return
  logoUploading.value = true
  message.value = ''
  try {
    const fd = new FormData()
    fd.append('file', file, file.name)
    fd.append('is_private', '0')
    const res = await fetch('/api/method/upload_file', {
      method: 'POST',
      headers: window.csrf_token ? { 'X-Frappe-CSRF-Token': window.csrf_token } : {},
      body: fd,
    })
    const data = await res.json()
    if (!res.ok) throw new Error(data?._server_messages || data?.exception || 'Upload failed')
    printDraft.logo = data.message.file_url
  } catch (err) {
    error.value = true
    message.value = errorText(err) || 'Upload failed.'
  } finally {
    logoUploading.value = false
  }
}

onBeforeUnmount(() => {
	if (changed.value) applyTheme(savedTheme.value);
});
</script>
