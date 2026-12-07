<template>
	<AppLayout title="Patient" :subtitle="uhin" :back-to="{ name: 'PatientList' }">
		<p v-if="loadError" class="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800">
			{{ loadError }}
		</p>

    <template v-if="patient">
      <section aria-label="Patient" class="flex flex-wrap items-center gap-5 rounded-xl border border-gray-200 bg-white p-5">
        <div class="flex h-14 w-14 flex-none items-center justify-center rounded-full bg-brand-50 text-xl font-bold text-brand-800">{{ initial }}</div>
        <div class="flex min-w-0 flex-[1_1_380px] flex-col gap-2">
          <div class="flex flex-wrap items-baseline gap-2.5">
            <h1 class="text-[22px] font-semibold">{{ patient.patient_name }}</h1>
            <span class="text-gray-700">{{ [patient.age != null && patient.age !== '' ? `${patient.age} yrs` : '', patient.sex, patient.marital_status].filter(Boolean).join(' · ') }}</span>
          </div>
          <div class="flex flex-wrap gap-x-5 gap-y-1 text-sm text-gray-700">
            <span><span class="text-gray-600">UHIN</span> <b class="font-mono font-medium">{{ patient.name }}</b></span>
            <span v-if="patient.phone"><span class="text-gray-600">Phone</span> {{ patient.phone }}</span>
            <span v-if="patient.blood_group"><span class="text-gray-600">Blood group</span> {{ patient.blood_group }}</span>
            <span><span class="text-gray-600">Category</span> {{ patient.billing_category || '—' }}</span>
          </div>
        </div>
        <button type="button" class="flex h-11 items-center rounded-lg border border-gray-300 bg-white px-5 font-semibold hover:bg-gray-50" :disabled="exporting" @click="exportOverview">{{ exporting ? 'Preparing…' : 'Export' }}</button>
        <template v-if="hasRole('Front Desk')">
          <router-link :to="{ name: 'WardPatientEdit', params: { uhin: patient.name } }" class="flex h-11 items-center rounded-lg border border-gray-300 bg-white px-5 font-semibold hover:bg-gray-50">Edit</router-link>
          <router-link :to="{ name: 'NewVisit', params: { uhin: patient.name } }" class="flex h-11 items-center rounded-lg bg-brand-700 px-5 font-semibold text-white hover:bg-brand-800">New OP visit</router-link>
        </template>
      </section>
      <p v-if="exportError" class="text-sm text-red-700">{{ exportError }}</p>

      <ChwHistory :chw="chw" :hospital-events="hospitalEventsForChw" />

      <!-- Everything about this patient, on one page - no tabs. -->
      <section class="flex flex-col gap-4">
        <p v-if="overviewLoading" class="text-sm text-gray-500">Loading…</p>

        <div class="grid grid-cols-1 gap-4 xl:grid-cols-2">
          <div class="rounded-xl border border-gray-200 bg-white">
            <div class="border-b border-brand-100 bg-brand-50 px-4 py-2.5 text-xs font-bold uppercase tracking-wide text-brand-800">Patient Profile</div>
            <dl class="grid grid-cols-2 gap-x-4 gap-y-3 p-4 text-sm">
              <div><dt class="text-xs uppercase tracking-wide text-gray-500">Date of Birth</dt><dd class="font-medium">{{ patient.dob || '—' }}</dd></div>
              <div><dt class="text-xs uppercase tracking-wide text-gray-500">Email</dt><dd class="font-medium">{{ patient.email || '—' }}</dd></div>
              <div class="col-span-2"><dt class="text-xs uppercase tracking-wide text-gray-500">Address</dt><dd class="font-medium">{{ [patient.address, patient.district, patient.state, patient.pin_code].filter(Boolean).join(', ') || '—' }}</dd></div>
              <div><dt class="text-xs uppercase tracking-wide text-gray-500">Registered On</dt><dd class="font-medium">{{ registeredOn }}</dd></div>
            </dl>
          </div>

          <div class="rounded-xl border border-gray-200 bg-white">
            <div class="flex items-center justify-between gap-2 border-b border-orange-100 bg-orange-50 px-4 py-2.5 text-xs font-bold uppercase tracking-wide text-orange-800">
              <span>Latest Vitals</span>
              <span v-if="overview.latest_vitals" class="font-mono text-[11px] normal-case text-orange-700/70">{{ overview.latest_vitals.date || '' }}</span>
            </div>
            <div v-if="overview.latest_vitals" class="grid grid-cols-3 gap-2 p-4">
              <div class="rounded-lg border border-gray-200 px-2.5 py-2">
                <div class="text-[10px] uppercase tracking-wide text-gray-500">BP</div>
                <div class="text-base font-bold">{{ overview.latest_vitals.blood_pressure_mmhg || '—' }}<span class="text-[10px] font-medium text-gray-500"> mmHg</span></div>
              </div>
              <div class="rounded-lg border border-gray-200 px-2.5 py-2">
                <div class="text-[10px] uppercase tracking-wide text-gray-500">Pulse</div>
                <div class="text-base font-bold">{{ overview.latest_vitals.pulse || '—' }}<span class="text-[10px] font-medium text-gray-500"> bpm</span></div>
              </div>
              <div class="rounded-lg border border-gray-200 px-2.5 py-2">
                <div class="text-[10px] uppercase tracking-wide text-gray-500">SpO₂</div>
                <div class="text-base font-bold">{{ overview.latest_vitals.saturation || '—' }}<span class="text-[10px] font-medium text-gray-500"> %</span></div>
              </div>
              <div class="rounded-lg border border-gray-200 px-2.5 py-2">
                <div class="text-[10px] uppercase tracking-wide text-gray-500">Temp</div>
                <div class="text-base font-bold">{{ overview.latest_vitals.temperature || '—' }}<span class="text-[10px] font-medium text-gray-500"> °F</span></div>
              </div>
              <div class="rounded-lg border border-gray-200 px-2.5 py-2">
                <div class="text-[10px] uppercase tracking-wide text-gray-500">Weight</div>
                <div class="text-base font-bold">{{ overview.latest_vitals.weight || '—' }}<span class="text-[10px] font-medium text-gray-500"> kg</span></div>
              </div>
              <div class="rounded-lg border border-gray-200 px-2.5 py-2">
                <div class="text-[10px] uppercase tracking-wide text-gray-500">BMI</div>
                <div class="text-base font-bold">{{ overview.latest_vitals.bmi || '—' }}<span class="text-[10px] font-medium text-gray-500"> {{ overview.latest_vitals.bmi_category }}</span></div>
              </div>
            </div>
            <p v-else class="p-4 text-sm text-gray-500">No vitals recorded yet.</p>
          </div>
        </div>

        <div class="rounded-xl border border-gray-200 bg-white">
          <div class="border-b border-brand-100 bg-brand-50 px-4 py-2.5 text-xs font-bold uppercase tracking-wide text-brand-800">Medical History</div>
          <dl v-if="overview.latest_history" class="grid grid-cols-1 gap-x-6 divide-y divide-gray-100 p-4 sm:grid-cols-2 sm:divide-y-0">
            <div class="flex gap-3 py-1.5 text-sm"><dt class="w-28 flex-none text-gray-500">Allergies</dt><dd class="min-w-0 font-medium">{{ overview.latest_history.allergies || '—' }}</dd></div>
            <div class="flex gap-3 py-1.5 text-sm"><dt class="w-28 flex-none text-gray-500">Medication</dt><dd class="min-w-0 font-medium">{{ overview.latest_history.medication || '—' }}</dd></div>
            <div class="flex gap-3 py-1.5 text-sm"><dt class="w-28 flex-none text-gray-500">Medical</dt><dd class="min-w-0 font-medium">{{ overview.latest_history.medical_history || '—' }}</dd></div>
            <div class="flex gap-3 py-1.5 text-sm"><dt class="w-28 flex-none text-gray-500">Surgical</dt><dd class="min-w-0 font-medium">{{ overview.latest_history.surgical_history || '—' }}</dd></div>
          </dl>
          <p v-else class="p-4 text-sm text-gray-500">No history recorded yet.</p>
        </div>

        <!-- Visits - every visit, with date and time -->
        <div class="rounded-xl border border-gray-200 bg-white">
          <div class="flex items-center justify-between gap-2 border-b border-orange-100 bg-orange-50 px-4 py-2.5 text-xs font-bold uppercase tracking-wide text-orange-800">
            <span>Visits</span><span class="font-mono normal-case text-orange-700/70">{{ visits.length }}</span>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full min-w-[720px] border-collapse text-sm">
              <thead>
                <tr class="text-left text-xs uppercase tracking-wide">
                  <th class="px-4 py-2 font-bold">Visit</th><th class="px-3 py-2 font-bold">Type</th><th class="px-3 py-2 font-bold">Date &amp; Time</th><th class="px-3 py-2 font-bold">Department · Doctor</th><th class="px-3 py-2 font-bold">Diagnosis</th><th class="px-4 py-2 text-right font-bold">Net Amount</th>
                </tr>
              </thead>
              <tbody>
                <tr v-if="!visits.length"><td colspan="6" class="px-4 py-6 text-center text-gray-500">No visits yet.</td></tr>
                <tr v-for="v in visits" :key="v.name" class="border-t border-gray-100 hover:bg-gray-50">
                  <td class="px-4 py-2 font-mono text-xs"><router-link :to="{ name: 'VisitView', params: { name: v.name } }" class="text-brand-700 hover:underline">{{ v.name }}</router-link></td>
                  <td class="px-3 py-2">{{ v.registration_category }}<span v-if="v.registration_category === 'IP'" class="text-gray-600"> · {{ v.admission_status }}</span></td>
                  <td class="px-3 py-2">{{ [v.date, v.time].filter(Boolean).join(' ') || '—' }}</td>
                  <td class="px-3 py-2">{{ [v.department_name, v.doctor_name].filter(Boolean).join(' · ') || '—' }}</td>
                  <td class="px-3 py-2">{{ diagnosisByVisit[v.name] || '—' }}</td>
                  <td class="px-4 py-2 text-right">{{ money(v.net_amount) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- Clinical History - every consultation, in full -->
        <div class="rounded-xl border border-gray-200 bg-white">
          <div class="flex items-center justify-between gap-2 border-b border-brand-100 bg-brand-50 px-4 py-2.5 text-xs font-bold uppercase tracking-wide text-brand-800">
            <span>Clinical History</span><span class="font-mono normal-case text-brand-700/70">{{ overview.consultations.length }}</span>
          </div>
          <p v-if="!overview.consultations.length" class="p-4 text-sm text-gray-500">No consultations yet.</p>
          <div v-else class="divide-y divide-gray-100">
            <div v-for="c in overview.consultations" :key="c.name" class="p-4">
              <div class="mb-2 flex flex-wrap items-center justify-between gap-2 text-sm font-semibold text-gray-700">
                <span>{{ c.consultation_datetime || '—' }} · {{ c.doctor || '—' }}</span>
                <router-link :to="{ name: 'ConsultationForm', params: { name: c.name } }" class="font-mono text-xs font-bold text-brand-700 hover:underline">{{ c.name }}</router-link>
              </div>
              <dl class="divide-y divide-gray-100">
                <div class="flex gap-3 py-1.5 text-sm"><dt class="w-28 flex-none text-gray-500">Diagnosis</dt><dd class="min-w-0 font-medium">{{ c.diagnosis || '—' }}</dd></div>
                <div class="flex gap-3 py-1.5 text-sm"><dt class="w-28 flex-none text-gray-500">Clinical Notes</dt><dd class="min-w-0 font-medium">{{ c.clinical_notes || '—' }}</dd></div>
                <div v-if="c.follow_up_date" class="flex gap-3 py-1.5 text-sm"><dt class="w-28 flex-none text-gray-500">Follow-up</dt><dd class="min-w-0 font-medium">{{ c.follow_up_date }}</dd></div>
              </dl>
            </div>
          </div>
        </div>

        <!-- Medications - every prescribed item, across every consultation -->
        <div class="rounded-xl border border-gray-200 bg-white">
          <div class="flex items-center justify-between gap-2 border-b border-orange-100 bg-orange-50 px-4 py-2.5 text-xs font-bold uppercase tracking-wide text-orange-800">
            <span>Medications</span><span class="font-mono normal-case text-orange-700/70">{{ flattenedMeds.length }}</span>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full min-w-[640px] border-collapse text-sm">
              <thead>
                <tr class="text-left text-xs uppercase tracking-wide">
                  <th class="px-4 py-2 font-bold">Date &amp; Time</th><th class="px-3 py-2 font-bold">Medicine</th><th class="px-3 py-2 font-bold">Dosage &amp; Duration</th><th class="px-3 py-2 font-bold">Prescribed By</th><th class="px-4 py-2 font-bold">Consultation</th>
                </tr>
              </thead>
              <tbody>
                <tr v-if="!flattenedMeds.length"><td colspan="5" class="px-4 py-6 text-center text-gray-500">No prescriptions yet.</td></tr>
                <tr v-for="(m, i) in flattenedMeds" :key="i" class="border-t border-gray-100 hover:bg-gray-50">
                  <td class="px-4 py-2">{{ m.date || '—' }}</td>
                  <td class="px-3 py-2">{{ m.item_name }}</td>
                  <td class="px-3 py-2">{{ m.dosage }}<span v-if="m.duration"> · {{ m.duration }} days</span></td>
                  <td class="px-3 py-2">{{ m.doctor || '—' }}</td>
                  <td class="px-4 py-2 font-mono text-xs"><router-link :to="{ name: 'ConsultationForm', params: { name: m.consultation } }" class="text-brand-700 hover:underline">{{ m.consultation }}</router-link></td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- Lab Reports - every test, across every visit -->
        <div class="rounded-xl border border-gray-200 bg-white">
          <div class="flex items-center justify-between gap-2 border-b border-brand-100 bg-brand-50 px-4 py-2.5 text-xs font-bold uppercase tracking-wide text-brand-800">
            <span>Lab Reports</span><span class="font-mono normal-case text-brand-700/70">{{ overview.lab_tests.length }}</span>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full min-w-[720px] border-collapse text-sm">
              <thead>
                <tr class="text-left text-xs uppercase tracking-wide">
                  <th class="px-4 py-2 font-bold">Test</th><th class="px-3 py-2 text-right font-bold">Result</th><th class="px-3 py-2 font-bold">Normal Range</th><th class="px-3 py-2 font-bold">Ordered On</th><th class="px-3 py-2 font-bold">Reported On</th><th class="px-4 py-2 font-bold">Status</th>
                </tr>
              </thead>
              <tbody>
                <tr v-if="!overview.lab_tests.length"><td colspan="6" class="px-4 py-6 text-center text-gray-500">No lab tests yet.</td></tr>
                <tr v-for="l in overview.lab_tests" :key="l.name" class="border-t border-gray-100 hover:bg-gray-50">
                  <td class="px-4 py-2 font-mono text-xs"><router-link :to="{ name: 'DocForm', params: { doctype: 'Diagnostic Test', name: l.name } }" class="text-brand-700 hover:underline">{{ l.item_name || l.name }}</router-link></td>
                  <td class="px-3 py-2 text-right">{{ l.result || '—' }}</td>
                  <td class="px-3 py-2">{{ l.normal_range || '—' }}</td>
                  <td class="px-3 py-2">{{ l.ordered_on || '—' }}</td>
                  <td class="px-3 py-2">{{ l.reported_on || '—' }}</td>
                  <td class="px-4 py-2">{{ l.status }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- Billing - every bill, across every visit -->
        <div class="rounded-xl border border-gray-200 bg-white">
          <div class="flex items-center justify-between gap-2 border-b border-orange-100 bg-orange-50 px-4 py-2.5 text-xs font-bold uppercase tracking-wide text-orange-800">
            <span>Billing</span><span class="font-mono normal-case text-orange-700/70">{{ overview.billing.length }}</span>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full min-w-[640px] border-collapse text-sm">
              <thead>
                <tr class="text-left text-xs uppercase tracking-wide">
                  <th class="px-4 py-2 font-bold">Bill</th><th class="px-3 py-2 font-bold">Visit</th><th class="px-3 py-2 font-bold">Date &amp; Time</th><th class="px-3 py-2 text-right font-bold">Net Amount</th><th class="px-3 py-2 text-right font-bold">Collected</th><th class="px-4 py-2 text-right font-bold">Due</th>
                </tr>
              </thead>
              <tbody>
                <tr v-if="!overview.billing.length"><td colspan="6" class="px-4 py-6 text-center text-gray-500">No bills yet.</td></tr>
                <tr v-for="b in overview.billing" :key="b.name" class="border-t border-gray-100 hover:bg-gray-50">
                  <td class="px-4 py-2 font-mono text-xs"><router-link :to="{ name: 'DocForm', params: { doctype: 'Billing', name: b.name } }" class="text-brand-700 hover:underline">{{ b.name }}</router-link></td>
                  <td class="px-3 py-2 font-mono text-xs"><router-link :to="{ name: 'VisitView', params: { name: b.patient } }" class="text-brand-700 hover:underline">{{ b.patient }}</router-link></td>
                  <td class="px-3 py-2">{{ b.sale_datetime || '—' }}</td>
                  <td class="px-3 py-2 text-right">{{ money(b.net_amount) }}</td>
                  <td class="px-3 py-2 text-right">{{ money(b.amount_collected) }}</td>
                  <td class="px-4 py-2 text-right">{{ money(b.amount_due) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <div class="flex flex-wrap gap-x-7 gap-y-1.5 rounded-lg bg-brand-50 px-4 py-2.5 text-sm font-medium text-brand-800">
          <span>Last Visit: <b>{{ visits[0]?.date || '—' }}</b></span>
          <span>Total Visits: <b>{{ visits.length }}</b></span>
          <span>Patient Since: <b>{{ registeredOn }}</b></span>
        </div>
      </section>
    </template>
  </AppLayout>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { call } from 'frappe-ui'
import AppLayout from '@/components/AppLayout.vue'
import ChwHistory from '@/components/ChwHistory.vue'
import { api, errorText } from '@/data/api'
import { hasRole } from '@/data/session'

const props = defineProps({ uhin: { type: String, required: true } });

const patient = ref(null)
const visits = ref([])
const loadError = ref('')

const EMPTY_OVERVIEW = { latest_vitals: null, latest_history: null, consultations: [], lab_tests: [], billing: [] }
const overview = ref({ ...EMPTY_OVERVIEW })
const overviewLoading = ref(true)

const chw = ref({ linked: false })

// Hospital side of the Combined Timeline tab on ChwHistory - built from
// consultations already fetched for the Overview, not a separate call.
const hospitalEventsForChw = computed(() =>
  overview.value.consultations.map((c) => ({
    date: (c.consultation_datetime || '').slice(0, 10),
    tag: 'OP visit',
    title: c.diagnosis ? `Doctor Consultation — ${c.diagnosis}` : 'Doctor Consultation',
    kv: [['Record', c.name], ['Doctor', c.doctor || '—'], ['Diagnosis', c.diagnosis || '—']],
    notes: c.clinical_notes ? [['Clinical notes', c.clinical_notes]] : [],
  })),
)

const initial = computed(() => (patient.value?.patient_name || '?').trim().charAt(0).toUpperCase())
const registeredOn = computed(() => (patient.value?.creation || '').slice(0, 10) || '—')

// Each visit's own diagnosis, from that visit's Doctor Consultation.
const diagnosisByVisit = computed(() => {
  const out = {}
  for (const c of overview.value.consultations) {
    if (c.diagnosis && !out[c.patient_consultation]) out[c.patient_consultation] = c.diagnosis
  }
  return out
})

// One row per prescribed medicine, across every consultation.
const flattenedMeds = computed(() =>
  overview.value.consultations.flatMap((c) =>
    (c.prescribed_items || []).map((item) => ({
      ...item,
      consultation: c.name,
      doctor: c.doctor,
      date: c.consultation_datetime,
    })),
  ),
)

function money(v) {
  return `₹${Number(v || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

const exporting = ref(false)
const exportError = ref('')

function esc(v) {
  return String(v ?? '—').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c])
}
function row(cols) {
  return `<tr>${cols.map((c) => `<td>${esc(c)}</td>`).join('')}</tr>`
}
function table(headers, rows, emptyText) {
  if (!rows.length) return `<p class="muted">${emptyText}</p>`
  return `<table><thead><tr>${headers.map((h) => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.join('')}</tbody></table>`
}

// Builds a print-ready document from exactly what's already on screen - no
// extra server round-trip, so the export can never drift from the view.
function exportOverview() {
  exporting.value = true
  exportError.value = ''
  try {
    const p = patient.value
    const v = overview.value.latest_vitals
    const h = overview.value.latest_history
    const sections = []

    sections.push(`<h2>Patient Profile</h2><dl>
      <dt>UHIN</dt><dd>${esc(p.name)}</dd>
      <dt>Name</dt><dd>${esc(p.patient_name)}</dd>
      <dt>Age / Gender</dt><dd>${esc([p.age != null && p.age !== '' ? `${p.age} yrs` : '', p.sex].filter(Boolean).join(' · '))}</dd>
      <dt>Date of Birth</dt><dd>${esc(p.dob)}</dd>
      <dt>Phone</dt><dd>${esc(p.phone)}</dd>
      <dt>Blood Group</dt><dd>${esc(p.blood_group)}</dd>
      <dt>Address</dt><dd>${esc([p.address, p.district, p.state, p.pin_code].filter(Boolean).join(', '))}</dd>
      <dt>Category</dt><dd>${esc(p.billing_category)}</dd>
      <dt>Registered On</dt><dd>${esc(registeredOn.value)}</dd>
    </dl>`)

    sections.push(`<h2>Latest Vitals</h2>${v ? `<dl>
      <dt>Date</dt><dd>${esc(v.date)}</dd>
      <dt>BP</dt><dd>${esc(v.blood_pressure_mmhg)} mmHg</dd>
      <dt>Pulse</dt><dd>${esc(v.pulse)} bpm</dd>
      <dt>SpO₂</dt><dd>${esc(v.saturation)} %</dd>
      <dt>Temp</dt><dd>${esc(v.temperature)} °F</dd>
      <dt>Weight</dt><dd>${esc(v.weight)} kg</dd>
      <dt>BMI</dt><dd>${esc(v.bmi)} ${esc(v.bmi_category)}</dd>
    </dl>` : '<p class="muted">No vitals recorded yet.</p>'}`)

    sections.push(`<h2>Medical History</h2>${h ? `<dl>
      <dt>Allergies</dt><dd>${esc(h.allergies)}</dd>
      <dt>Medication</dt><dd>${esc(h.medication)}</dd>
      <dt>Medical</dt><dd>${esc(h.medical_history)}</dd>
      <dt>Surgical</dt><dd>${esc(h.surgical_history)}</dd>
    </dl>` : '<p class="muted">No history recorded yet.</p>'}`)

    sections.push(`<h2>Visits</h2>${table(
      ['Visit', 'Type', 'Date & Time', 'Department · Doctor', 'Diagnosis', 'Net Amount'],
      visits.value.map((r) => row([
        r.name,
        r.registration_category === 'IP' ? `${r.registration_category} · ${r.admission_status}` : r.registration_category,
        [r.date, r.time].filter(Boolean).join(' '),
        [r.department_name, r.doctor_name].filter(Boolean).join(' · '),
        diagnosisByVisit.value[r.name],
        money(r.net_amount),
      ])),
      'No visits yet.',
    )}`)

    sections.push(`<h2>Clinical History</h2>${overview.value.consultations.length ? overview.value.consultations.map((c) => `
      <div class="consult">
        <p class="consult-head"><b>${esc(c.consultation_datetime)} · ${esc(c.doctor)}</b> <span class="muted">${esc(c.name)}</span></p>
        <dl>
          <dt>Diagnosis</dt><dd>${esc(c.diagnosis)}</dd>
          <dt>Clinical Notes</dt><dd>${esc(c.clinical_notes)}</dd>
          ${c.follow_up_date ? `<dt>Follow-up</dt><dd>${esc(c.follow_up_date)}</dd>` : ''}
        </dl>
      </div>`).join('') : '<p class="muted">No consultations yet.</p>'}`)

    sections.push(`<h2>Medications</h2>${table(
      ['Date & Time', 'Medicine', 'Dosage & Duration', 'Prescribed By', 'Consultation'],
      flattenedMeds.value.map((m) => row([
        m.date,
        m.item_name,
        [m.dosage, m.duration ? `${m.duration} days` : ''].filter(Boolean).join(' · '),
        m.doctor,
        m.consultation,
      ])),
      'No prescriptions yet.',
    )}`)

    sections.push(`<h2>Lab Reports</h2>${table(
      ['Test', 'Result', 'Normal Range', 'Ordered On', 'Reported On', 'Status'],
      overview.value.lab_tests.map((l) => row([l.item_name || l.name, l.result, l.normal_range, l.ordered_on, l.reported_on, l.status])),
      'No lab tests yet.',
    )}`)

    sections.push(`<h2>Billing</h2>${table(
      ['Bill', 'Visit', 'Date & Time', 'Net Amount', 'Collected', 'Due'],
      overview.value.billing.map((b) => row([b.name, b.patient, b.sale_datetime, money(b.net_amount), money(b.amount_collected), money(b.amount_due)])),
      'No bills yet.',
    )}`)

    const html = `<!doctype html><html><head><meta charset="utf-8"><title>${esc(p.patient_name)} - ${esc(p.name)}</title>
    <style>
      body { font-family: Arial, Helvetica, sans-serif; color: #1a1a1a; margin: 24px; }
      h1 { font-size: 20px; margin: 0 0 2px; }
      .meta { color: #555; font-size: 12px; margin-bottom: 20px; }
      h2 { font-size: 13px; text-transform: uppercase; letter-spacing: .03em; background: #f3f4f6; padding: 6px 10px; margin: 18px 0 8px; border-left: 4px solid #1d6f5c; }
      dl { display: grid; grid-template-columns: 180px 1fr; gap: 4px 10px; margin: 0 0 10px; font-size: 12.5px; }
      dt { color: #666; }
      dd { margin: 0; font-weight: 600; }
      table { width: 100%; border-collapse: collapse; font-size: 11.5px; margin-bottom: 10px; }
      th, td { border: 1px solid #ccc; padding: 4px 7px; text-align: left; }
      th { background: #f3f4f6; }
      .muted { color: #888; font-size: 12.5px; }
      .consult { border: 1px solid #ddd; border-radius: 6px; padding: 8px 10px; margin-bottom: 8px; }
      .consult-head { margin: 0 0 6px; }
      @media print { h2 { -webkit-print-color-adjust: exact; print-color-adjust: exact; } }
    </style>
    </head><body>
      <h1>${esc(p.patient_name)}</h1>
      <div class="meta">UHIN ${esc(p.name)} · Exported ${esc(new Date().toLocaleString('en-IN'))}</div>
      ${sections.join('')}
    </body></html>`

    const w = window.open('', '_blank')
    if (!w) throw new Error('Pop-up blocked - allow pop-ups for this site to export.')
    w.document.open()
    w.document.write(html)
    w.document.close()
    w.focus()
    w.print()
  } catch (err) {
    exportError.value = errorText(err) || String(err.message || err)
  } finally {
    exporting.value = false
  }
}

onMounted(async () => {
  try {
    patient.value = await call('frappe.client.get', { doctype: 'Patient Registration', name: props.uhin })
  } catch (err) {
    loadError.value = errorText(err) || `Patient ${props.uhin} could not be opened.`
    return
  }
  try {
    visits.value = await call('frappe.client.get_list', {
      doctype: 'Patient Visit',
      filters: { uhin_id: props.uhin },
      fields: ['name', 'registration_category', 'admission_status', 'date', 'time', 'department_name', 'doctor_name', 'net_amount'],
      order_by: 'creation desc',
      limit_page_length: 0,
    })
  } catch {
    visits.value = []
  }
  try {
    overview.value = await api('metta.api.get_patient_overview', { uhin: props.uhin })
  } catch {
    overview.value = { ...EMPTY_OVERVIEW }
  } finally {
    overviewLoading.value = false
  }
  try {
    chw.value = await api('metta.api.get_chw_programme_history', { uhin: props.uhin })
  } catch {
    chw.value = { linked: false }
  }
})
</script>
