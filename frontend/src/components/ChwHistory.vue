<template>
  <section v-if="chw.linked" class="flex flex-col gap-4">
    <div class="flex flex-wrap items-center gap-3 rounded-xl border border-orange-200 bg-orange-50 px-4 py-3">
      <div class="flex h-9 w-9 flex-none items-center justify-center rounded-full bg-orange-100 text-orange-700">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none"><path d="M13 2 4 14h6l-1 8 9-12h-6l1-8Z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" /></svg>
      </div>
      <div class="flex min-w-0 flex-1 flex-col gap-0.5">
        <span class="text-xs font-bold uppercase tracking-wide text-orange-800">CHW-linked patient</span>
        <span class="text-sm text-orange-900">
          Matched via phone number to <b class="font-mono font-semibold">{{ chw.family_member }}</b>
          <span v-if="chw.village"> · {{ chw.village }}</span>
          <span v-if="chw.health_worker"> · {{ chw.health_worker }}</span>
        </span>
      </div>
    </div>

    <div class="flex w-max gap-1 rounded-lg border border-gray-200 bg-gray-50 p-1">
      <button type="button" class="rounded-md px-3.5 py-1.5 text-xs font-semibold transition-colors" :class="tab === 'programme' ? 'bg-white text-gray-900 shadow-sm' : 'text-gray-600 hover:text-gray-900'" @click="tab = 'programme'; openProgramme = null">By Programme</button>
      <button type="button" class="rounded-md px-3.5 py-1.5 text-xs font-semibold transition-colors" :class="tab === 'timeline' ? 'bg-white text-gray-900 shadow-sm' : 'text-gray-600 hover:text-gray-900'" @click="tab = 'timeline'">Combined Timeline</button>
    </div>

    <template v-if="tab === 'programme'">
      <p v-if="!chw.programmes.length" class="text-sm text-gray-500">Linked to a Community Health Worker family record, but no programme visits recorded yet.</p>

      <div v-else-if="!activeProgramme" class="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
        <button
          v-for="p in chw.programmes"
          :key="p.key"
          type="button"
          class="group flex items-center justify-between gap-3 rounded-xl border p-4 text-left shadow-sm transition hover:-translate-y-0.5 hover:shadow-md"
          :class="programmeBg(p.key)"
          @click="openProgramme = p.key"
        >
          <div class="flex min-w-0 flex-col gap-1">
            <span class="text-lg font-bold text-gray-900">{{ p.label }}</span>
            <span class="text-xs text-gray-500">{{ p.doctype }}</span>
            <span class="mt-1 inline-flex items-center gap-1 text-xs font-bold group-hover:underline" :class="programmeText(p.key)">
              View all records
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none"><path d="M9 6l6 6-6 6" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" /></svg>
            </span>
          </div>
          <div class="flex flex-none flex-col items-center gap-0.5 self-stretch justify-center border-l border-black/10 pl-4 leading-none">
            <span class="text-[28px] font-bold" :class="programmeText(p.key)">{{ p.records.length }}</span>
            <span class="text-[10px] font-bold uppercase tracking-wide text-gray-500">records</span>
          </div>
        </button>
      </div>

      <div v-else class="flex flex-col gap-3">
        <button type="button" class="flex w-max items-center gap-1.5 text-xs font-semibold text-gray-600 hover:text-gray-900">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" @click="openProgramme = null"><path d="m15 6-6 6 6 6" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" /></svg>
          <span @click="openProgramme = null">Back to programmes</span>
        </button>
        <div class="flex items-center gap-2">
          <span class="h-2.5 w-2.5 flex-none rounded-full" :style="{ background: programmeColor(activeProgramme.key) }" />
          <h3 class="text-sm font-bold text-gray-900">{{ activeProgramme.label }}</h3>
          <span class="font-mono text-xs text-gray-400">{{ activeProgramme.records.length }} records</span>
        </div>
        <RecordRows :records="activeProgramme.records" :list-id="activeProgramme.key" />
      </div>
    </template>

    <RecordRows v-else :records="combined" list-id="timeline" with-source />
  </section>
</template>

<script setup>
import { computed, h, ref } from 'vue'

const props = defineProps({
  chw: { type: Object, required: true },
  hospitalEvents: { type: Array, default: () => [] },
})

const PROGRAMME_COLORS = { preconception: '#9333ea', anc: '#c2650a', postpartum: '#0f766e' }
function programmeColor(key) {
  return PROGRAMME_COLORS[key] || '#6b7280'
}
const PROGRAMME_BG = {
  preconception: 'border-violet-200 bg-violet-50 hover:border-violet-300',
  anc: 'border-orange-200 bg-orange-50 hover:border-orange-300',
  postpartum: 'border-teal-200 bg-teal-50 hover:border-teal-300',
}
function programmeBg(key) {
  return PROGRAMME_BG[key] || 'border-gray-200 bg-gray-50 hover:border-gray-300'
}
const PROGRAMME_TEXT = { preconception: 'text-violet-700', anc: 'text-orange-700', postpartum: 'text-teal-700' }
function programmeText(key) {
  return PROGRAMME_TEXT[key] || 'text-brand-700'
}

const tab = ref('programme')
const openProgramme = ref(null)
const activeProgramme = computed(() => (props.chw.programmes || []).find((p) => p.key === openProgramme.value) || null)

const combined = computed(() => {
  const chwRecs = (props.chw.programmes || []).flatMap((p) => p.records.map((r) => ({ ...r, _src: 'chw' })))
  const hospRecs = (props.hospitalEvents || []).map((r) => ({ ...r, _src: 'hosp' }))
  return [...chwRecs, ...hospRecs].sort((a, b) => String(a.date || '').localeCompare(String(b.date || '')))
})

function tagStyle(tag) {
  if (tag === 'Registration') return 'bg-gray-100 text-gray-600'
  if (tag === 'Delivery') return 'bg-violet-50 text-violet-700'
  return 'bg-teal-50 text-teal-700'
}

// Expandable record row, shared by the by-programme detail view and the
// combined timeline - a small render-function component so this file stays
// single-file instead of splitting into a second .vue just for one list.
const RecordRows = {
  props: { records: { type: Array, required: true }, listId: { type: String, required: true }, withSource: { type: Boolean, default: false } },
  setup(rowProps) {
    const open = ref(new Set())
    function toggle(i) {
      const key = `${rowProps.listId}:${i}`
      const next = new Set(open.value)
      next.has(key) ? next.delete(key) : next.add(key)
      open.value = next
    }
    return () =>
      h(
        'div',
        { class: 'flex flex-col gap-2' },
        !rowProps.records.length
          ? [h('p', { class: 'rounded-xl border border-dashed border-gray-200 bg-gray-50 px-4 py-6 text-center text-sm text-gray-500' }, 'No records yet.')]
          : rowProps.records.map((r, i) => {
              const isOpen = open.value.has(`${rowProps.listId}:${i}`)
              const sourceTag = rowProps.withSource ? (r._src === 'hosp' ? 'Hospital' : 'CHW') : null
              return h(
                'div',
                {
                  key: i,
                  class: `overflow-hidden rounded-xl border bg-white shadow-sm transition-shadow ${r.flag ? 'border-red-200' : 'border-gray-200'} ${isOpen ? 'shadow-md' : ''}`,
                },
                [
                  h(
                    'button',
                    { type: 'button', class: 'flex w-full flex-wrap items-center gap-2.5 px-4 py-3 text-left hover:bg-gray-50', onClick: () => toggle(i) },
                    [
                      h('span', { class: 'w-[94px] flex-none font-mono text-xs text-gray-500' }, r.date || '—'),
                      sourceTag &&
                        h(
                          'span',
                          { class: `flex-none rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide ${r._src === 'hosp' ? 'bg-brand-50 text-brand-800' : 'bg-orange-50 text-orange-800'}` },
                          sourceTag,
                        ),
                      h('span', { class: `flex-none rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide ${tagStyle(r.tag)}` }, r.tag),
                      h('span', { class: 'min-w-[160px] flex-1 text-sm font-semibold text-gray-900' }, r.title),
                      r.flag && h('span', { class: 'flex flex-none items-center gap-1 rounded-full bg-red-50 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-red-700' }, '⚠ Flagged'),
                      h(
                        'svg',
                        { class: `flex-none text-gray-400 transition-transform ${isOpen ? 'rotate-90' : ''}`, width: '16', height: '16', viewBox: '0 0 24 24', fill: 'none' },
                        [h('path', { d: 'm9 6 6 6-6 6', stroke: 'currentColor', 'stroke-width': '2', 'stroke-linecap': 'round', 'stroke-linejoin': 'round' })],
                      ),
                    ],
                  ),
                  isOpen &&
                    h('div', { class: 'border-t border-gray-100 bg-gray-50/60 px-4 py-3.5 text-sm' }, [
                      h(
                        'dl',
                        { class: 'grid grid-cols-2 gap-x-4 gap-y-2.5 sm:grid-cols-3' },
                        (r.kv || []).map(([k, v], j) =>
                          h('div', { key: j, class: 'min-w-0' }, [
                            h('dt', { class: 'text-[10px] font-semibold uppercase tracking-wide text-gray-500' }, k),
                            h('dd', { class: 'mt-0.5 truncate text-sm font-semibold text-gray-900' }, String(v ?? '—')),
                          ]),
                        ),
                      ),
                      ...(r.notes || []).map(([k, v], j) => h('p', { key: 'n' + j, class: 'mt-2.5 text-sm text-gray-700' }, [h('b', { class: 'font-semibold text-gray-600' }, `${k}: `), v])),
                    ]),
                ],
              )
            }),
      )
  },
}
</script>
