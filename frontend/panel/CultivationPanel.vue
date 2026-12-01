<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  DeleteOutlined,
  EyeOutlined,
  ImportOutlined,
  PlusOutlined,
  ReloadOutlined,
} from '@ant-design/icons-vue'
import { NoData } from '@auto-mas/ui'
import CopilotPanel from './CopilotPanel.vue'
import FieldInput from './FieldInput.vue'
import type { Editor, Option } from './bridge'
import {
  appendOperator,
  levelOptionsWithSaved,
  listGoals,
  mergeCultivateTargets,
  normalizeCultivateCatalog,
  parseCultivateTargets,
  removeGoal,
  removeOperator,
  serializeCultivateTargets,
  setMasteryLevel,
  upsertGoal,
  type CultivateGoalKind,
  type CultivateOperatorCatalogEntry,
  type CultivateTargetRow,
} from '../user/cultivateTargets'

type Material = { itemId: string; name: string; count: number; stage?: string }
type Preview = {
  stages: Material[]
  demands: Material[]
  unobtainable: Material[]
  totalExpectedSanity: number | null
  hasProgression: boolean
  hasInventory: boolean
}

const props = defineProps<{ editor: Editor }>()
const { config, target, disabled, t, request, update, commit, report } = props.editor
const task = computed(() => config.value.Task ?? {})
const rows = computed(() => parseCultivateTargets(String(task.value.CultivateTargets ?? '')))
const binding = computed(() =>
  task.value.CultivateSklandAccount && task.value.CultivateSklandUid
    ? `${task.value.CultivateSklandAccount}|${task.value.CultivateSklandUid}`
    : ''
)
const catalog = ref<CultivateOperatorCatalogEntry[]>([])
const catalogById = computed(
  () => new Map(catalog.value.map(operator => [operator.value, operator]))
)
const roles = ref<Option[]>([])
const selected = ref<string>()
const clipboard = ref('')
const skipped = ref<{ index: number; name: string; error: string }[]>([])
const preview = ref<Preview>()
const busy = ref(false)
const isLocked = computed(() => disabled.value || busy.value)
const ids = { scriptId: target.value.scriptId!, userId: target.value.userId! }
const cultivationFlags = [
  'CultivateAutoRaise',
  'CultivateSkipDuringActivity',
  'CultivateSkipDuringResourceCollection',
  'CultivateMonthlyCard',
]
const quotaFields = ['CultivateMedicineNumb', 'CultivateStoneNumb']

const candidates = computed(() => {
  const saved = new Set(rows.value.map(row => row.operatorId))
  return catalog.value
    .filter(({ value }) => !saved.has(value))
    .map(({ value, label }) => ({ value, label }))
})

const previewSections = computed(() =>
  preview.value
    ? [
        { key: 'stages', items: preview.value.stages },
        { key: 'demands', items: preview.value.demands },
        { key: 'unobtainable', items: preview.value.unobtainable },
      ]
    : []
)

const previewColumns = computed(() => [
  { title: t('item'), dataIndex: 'name', key: 'name' },
  { title: t('targetCount'), dataIndex: 'count', key: 'count', width: 100 },
  { title: t('Stage'), dataIndex: 'stage', key: 'stage', width: 140 },
])

async function run(operation: () => Promise<void>) {
  busy.value = true
  try {
    await operation()
  } catch (cause) {
    report(cause)
  } finally {
    busy.value = false
  }
}

async function loadCatalog() {
  const response = await request<{ data: Parameters<typeof normalizeCultivateCatalog>[0] }>(
    'POST',
    '/maa/cultivate/operators',
    { script: { scriptId: ids.scriptId }, userId: ids.userId }
  )
  const byId = new Map(catalog.value.map(operator => [operator.value, operator]))
  for (const item of normalizeCultivateCatalog(response.data)) byId.set(item.value, item)
  catalog.value = [...byId.values()]
}

onMounted(() => {
  void run(loadCatalog)
})

function saveRows(next: CultivateTargetRow[]) {
  preview.value = undefined
  void update('Task', { CultivateTargets: serializeCultivateTargets(next) })
}

function loadRoles() {
  void run(async () => {
    roles.value = (await request<{ data: Option[] }>('POST', '/maa/cultivate/skland/bindings')).data
  })
}

function bind(value: string) {
  void run(async () => {
    const [account, uid = ''] = value.split('|')
    if (await commit('Task', { CultivateSklandAccount: account, CultivateSklandUid: uid })) {
      preview.value = undefined
      catalog.value = []
      await loadCatalog()
    }
  })
}

function addOperator() {
  if (!selected.value) return
  const operator = catalogById.value.get(selected.value)
  if (!operator) return
  saveRows(appendOperator(rows.value, operator.value, [], operator.maxElite))
  selected.value = undefined
}

function filterOperator(input: string, option?: { value?: string; label?: string }) {
  const query = input.trim().toLowerCase()
  return (
    String(option?.label ?? '')
      .toLowerCase()
      .includes(query) ||
    String(option?.value ?? '')
      .toLowerCase()
      .includes(query)
  )
}

function goals(row: CultivateTargetRow) {
  const operator = catalogById.value.get(row.operatorId)
  const tiers = (kind: CultivateGoalKind, label: string, max: number, targetId = '') => {
    const saved = listGoals(row.rawGoals, kind).find(goal => goal.targetId === targetId)
    return {
      kind,
      label,
      targetId,
      value: String(saved?.toLevel ?? ''),
      options: [
        { value: '', label: t('noGoal') },
        ...levelOptionsWithSaved(max, saved?.toLevel ?? 0).map(level => ({
          value: String(level),
          label: String(level),
        })),
      ],
    }
  }
  const special = (
    kind: 'mastery' | 'module',
    choices: CultivateOperatorCatalogEntry['skills']
  ) => {
    const saved = listGoals(row.rawGoals, kind).filter(
      goal => !choices.some(choice => choice.value === goal.targetId)
    )
    return [
      ...choices.map(item => tiers(kind, item.label, item.maxLevel, item.value)),
      ...saved.map(item => tiers(kind, item.targetId, 0, item.targetId)),
    ]
  }
  return [
    tiers('elite', t('elite'), operator?.maxElite ?? 0),
    tiers('skill', t('skill'), operator?.maxSkillLevel ?? 0),
    ...special('mastery', operator?.skills ?? []),
    ...special('module', operator?.modules ?? []),
  ].filter(goal => goal.options.length > 1)
}

function changeGoal(
  row: CultivateTargetRow,
  kind: CultivateGoalKind,
  targetId: string,
  value: string
) {
  const level = value ? Number(value) : null
  const rawGoals =
    kind === 'mastery'
      ? setMasteryLevel(row.rawGoals, targetId, level)
      : level === null
        ? removeGoal(row.rawGoals, kind, targetId)
        : upsertGoal(row.rawGoals, { kind, targetId, toLevel: level })
  saveRows(
    rows.value.map(item => (item.operatorId === row.operatorId ? { ...item, rawGoals } : item))
  )
}

function importTargets() {
  void run(async () => {
    const result = await request<{
      targets: string
      error?: string
      skipped: typeof skipped.value
      data: Parameters<typeof normalizeCultivateCatalog>[0]
    }>('POST', '/maa/cultivate/import', { scriptId: ids.scriptId, content: clipboard.value })
    skipped.value = result.skipped
    if (result.error) throw new Error(t(`import-${result.error}`))
    const incoming = normalizeCultivateCatalog(result.data)
    const byId = new Map(catalog.value.map(operator => [operator.value, operator]))
    for (const operator of incoming) byId.set(operator.value, operator)
    catalog.value = [...byId.values()]
    mergeTargets(parseCultivateTargets(result.targets))
    clipboard.value = ''
  })
}

function mergeTargets(incoming: CultivateTargetRow[]) {
  const merged = mergeCultivateTargets(rows.value, incoming)
  if (merged.result.operatorIds.length) saveRows(merged.rows)
}

function refreshCatalog() {
  void run(async () => {
    await request('POST', '/maa/cultivate/refresh', { scriptId: ids.scriptId })
    catalog.value = []
    await loadCatalog()
  })
}

function loadPreview() {
  void run(async () => {
    preview.value = await request<Preview>('POST', '/maa/cultivate/preview', {
      ...ids,
      targets: task.value.CultivateTargets,
    })
  })
}
</script>

<template>
  <div class="maa-stack">
    <a-row :gutter="[16, 12]">
      <a-col v-for="field in cultivationFlags" :key="field" :xs="24" :sm="12">
        <FieldInput
          :label="t(field)"
          :value="Boolean(task[field])"
          :readonly="isLocked"
          @change="update('Task', { [field]: $event })"
        />
      </a-col>
      <a-col v-for="field in quotaFields" :key="field" :xs="24" :sm="12">
        <FieldInput
          :label="t(field)"
          :value="task[field] ?? null"
          :min="0"
          :max="9999"
          :readonly="isLocked"
          nullable
          @change="update('Task', { [field]: $event })"
        />
      </a-col>
    </a-row>
    <p class="maa-hint">{{ t('quotaHint') }}</p>

    <a-row :gutter="[16, 12]" align="middle">
      <a-col :xs="24" :md="6">
        <a-button size="large" block :disabled="isLocked" :loading="busy" @click="loadRoles">
          <template #icon><ReloadOutlined /></template>
          {{ t('loadRoles') }}
        </a-button>
      </a-col>
      <a-col v-if="roles.length || binding" :xs="24" :md="10">
        <FieldInput
          :label="t('binding')"
          :value="binding"
          :options="[{ value: '', label: t('unbind') }, ...roles]"
          :readonly="isLocked"
          @change="bind(String($event))"
        />
      </a-col>
      <a-col :xs="24" :md="8">
        <FieldInput
          :label="t('CultivateAllOwned')"
          :value="Boolean(task.CultivateAllOwned)"
          :readonly="isLocked || (!binding && !task.CultivateAllOwned)"
          @change="commit('Task', { CultivateAllOwned: $event })"
        />
      </a-col>
    </a-row>
    <a-alert v-if="!binding" type="info" show-icon :message="t('bindingHint')" />

    <a-row :gutter="[12, 12]" align="middle">
      <a-col :xs="24" :md="14">
        <a-select
          v-model:value="selected"
          size="large"
          style="width: 100%"
          show-search
          allow-clear
          :filter-option="filterOperator"
          :placeholder="t('operatorSearch')"
          :options="candidates"
          :disabled="isLocked"
        />
      </a-col>
      <a-col :xs="12" :md="5">
        <a-button
          type="primary"
          size="large"
          block
          :disabled="isLocked || !selected"
          @click="addOperator"
        >
          <template #icon><PlusOutlined /></template>
          {{ t('add') }}
        </a-button>
      </a-col>
      <a-col :xs="12" :md="5">
        <a-button
          size="large"
          block
          :disabled="isLocked"
          :loading="busy"
          @click="refreshCatalog"
        >
          <template #icon><ReloadOutlined /></template>
          {{ t('refreshCatalog') }}
        </a-button>
      </a-col>
    </a-row>

    <NoData v-if="!rows.length" :description="t('emptyGoals')" />
    <a-collapse v-else class="maa-collapse">
      <a-collapse-panel
        v-for="row in rows"
        :key="row.operatorId"
        :header="catalogById.get(row.operatorId)?.label ?? row.operatorId"
      >
        <template #extra>
          <a-button
            type="text"
            danger
            size="small"
            :disabled="isLocked"
            @click.stop="saveRows(removeOperator(rows, row.operatorId))"
          >
            <template #icon><DeleteOutlined /></template>
            {{ t('remove') }}
          </a-button>
        </template>
        <a-row :gutter="[16, 0]">
          <a-col
            v-for="goal in goals(row)"
            :key="`${goal.kind}:${goal.targetId}`"
            :xs="24"
            :sm="12"
            :lg="8"
          >
            <FieldInput
              :label="goal.label"
              :value="goal.value"
              :options="goal.options"
              :readonly="isLocked || (!binding && goal.kind !== 'elite')"
              @change="changeGoal(row, goal.kind, goal.targetId, String($event))"
            />
          </a-col>
        </a-row>
      </a-collapse-panel>
    </a-collapse>

    <a-collapse class="maa-collapse">
      <a-collapse-panel key="import" :header="t('importTargets')">
        <div class="maa-stack">
          <a-form-item :label="t('pasteTargets')">
            <a-textarea v-model:value="clipboard" :rows="4" :disabled="isLocked" />
          </a-form-item>
          <div>
            <a-button
              type="primary"
              :disabled="isLocked || !clipboard.trim()"
              :loading="busy"
              @click="importTargets"
            >
              <template #icon><ImportOutlined /></template>
              {{ t('import') }}
            </a-button>
          </div>
          <a-alert v-if="skipped.length" type="warning" show-icon>
            <template #message>
              <div v-for="item in skipped" :key="item.index">
                {{ item.index }}. {{ item.name }} {{ t(`import-${item.error}`) }}
              </div>
            </template>
          </a-alert>
        </div>
      </a-collapse-panel>
    </a-collapse>

    <CopilotPanel :editor="editor" :binding="binding" @merge="mergeTargets" />

    <div class="maa-stack">
      <a-space wrap>
        <a-button
          :disabled="isLocked || !rows.length"
          :loading="busy"
          @click="loadPreview"
        >
          <template #icon><EyeOutlined /></template>
          {{ t('preview') }}
        </a-button>
        <a-tag v-if="preview && preview.totalExpectedSanity !== null" color="processing">
          {{ t('sanity') }} {{ Math.ceil(preview.totalExpectedSanity) }}
        </a-tag>
      </a-space>

      <template v-if="preview">
        <a-alert
          v-if="!preview.hasInventory || !preview.hasProgression"
          type="info"
          show-icon
          :message="t('previewEstimate')"
        />
        <a-collapse class="maa-collapse">
          <a-collapse-panel
            v-for="section in previewSections"
            :key="section.key"
            :header="`${t(section.key)} (${section.items.length})`"
          >
            <a-table
              size="small"
              :data-source="section.items"
              :columns="previewColumns"
              row-key="itemId"
              :pagination="false"
            />
          </a-collapse-panel>
        </a-collapse>
      </template>
    </div>
  </div>
</template>
