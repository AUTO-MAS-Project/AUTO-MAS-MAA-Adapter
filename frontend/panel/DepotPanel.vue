<script setup lang="ts">
import { computed, onMounted, onScopeDispose, ref, watch } from 'vue'
import {
  ArrowDownOutlined,
  ArrowUpOutlined,
  DeleteOutlined,
  ImportOutlined,
  PlusOutlined,
  ReloadOutlined,
} from '@ant-design/icons-vue'
import { NoData } from '@auto-mas/ui'
import FieldInput from './FieldInput.vue'
import type { Editor, Option } from './bridge'
import { DEPOT_MAINTAIN_PRESETS, type DepotMaintainPresetKey } from '../user/depotMaintainPresets'
import {
  eventDepotItemId,
  eventDepotPlanIdentity,
  getEventDepotPresets,
  getEventDepotStages,
  getEventOrundumStages,
  type EventDepotMaintainPlan,
} from '../user/eventDepotMaintainPresets'
import {
  useDepotMaintainPlanEditor,
  type DepotMaintainPlanRow,
} from '../user/useDepotMaintainPlanEditor'

type Activity = { Value: string; Drop: string; DropName: string; Display: string }
type Overview = { Activity: Activity[]; ActivityTemplate: ('material' | 'orundum')[] }

const props = defineProps<{ editor: Editor; server: string; eventMode?: boolean }>()
const { config, target, disabled, t, request, update, report } = props.editor
const task = computed(() => config.value.Task ?? {})
const field = props.eventMode ? 'EventDepotMaintainPlans' : 'DepotMaintainPlans'
const quotas = props.eventMode
  ? ['EventDepotMaintainMedicineNumb', 'EventDepotMaintainStoneNumb']
  : ['DepotMaintainMedicineNumb', 'DepotMaintainStoneNumb']
const script = { scriptId: target.value.scriptId! }
const userId = target.value.userId!
const materials = ref<Option[]>([])
const inventory = ref<Record<string, string>>({})
const recognizedAt = ref('')
const stageOptions = ref<Record<string, Option[]>>({})
const activity = ref<Overview>()
const loading = ref(false)
const preset = ref<DepotMaintainPresetKey>('all')
const isLocked = computed(() => disabled.value || loading.value)

let candidateBatch: Promise<void> | undefined
const pending = new Set<string>()
async function loadCandidates(itemId: string) {
  if (stageOptions.value[itemId]) return
  pending.add(itemId)
  candidateBatch ??= Promise.resolve().then(async () => {
    const itemIds = [...pending]
    pending.clear()
    candidateBatch = undefined
    try {
      const result = await request<{ data: Record<string, Option[]> }>(
        'POST',
        '/maa/depot/stage/candidates/batch',
        { script, itemIds }
      )
      for (const id of itemIds) stageOptions.value[id] = result.data[id] ?? []
    } catch (error) {
      report(error)
    }
  })
  await candidateBatch
}

const depot = useDepotMaintainPlanEditor({
  getSavedPlans: () => String(task.value[field] ?? ''),
  savePlans: value => {
    void update('Task', { [field]: value })
  },
  loadStageCandidates: loadCandidates,
  getBestStage: itemId => stageOptions.value[itemId]?.[0]?.value,
  isLoading: () => loading.value,
  eventMode: props.eventMode,
})
const { plans } = depot
onScopeDispose(depot.dispose)

const presetOptions = computed(() => [
  { value: 'all', label: t('preset-all') },
  ...DEPOT_MAINTAIN_PRESETS.map(choice => ({
    value: choice.key,
    label: t(`preset-${choice.key}`),
  })),
])

const allPlan = computed(() => plans.value.find(plan => plan.StageType === 'all'))
const activityRows = computed(() => {
  const info = activity.value
  const stages = info?.Activity ?? []
  const sections = [
    ['material', getEventDepotStages(stages)],
    ['orundum', getEventOrundumStages(stages)],
  ] as const
  return sections.flatMap(([type, list]) => {
    const saved = plans.value.filter(
      plan => plan.StageType === type || (type === 'material' && !plan.StageType)
    )
    const count = Math.max(
      list.length,
      info?.ActivityTemplate.filter(kind => kind === type).length ?? 0,
      ...saved.map(plan => plan.StageIndex ?? 0)
    )
    return Array.from({ length: count }, (_, index) => {
      const StageIndex = index + 1
      const StageType = type
      const override = saved.find(plan => plan.StageIndex === StageIndex)
      const fallback =
        type === 'orundum'
          ? (allPlan.value?.OrundumDropCount ?? 9999)
          : (allPlan.value?.DropCount ?? 999)
      const DropCount =
        type === 'orundum'
          ? (override?.OrundumDropCount ?? override?.DropCount ?? fallback)
          : (override?.DropCount ?? fallback)
      const rowKey = eventDepotPlanIdentity({ StageType, StageIndex, DropCount })
      return { rowKey, StageType, StageIndex, DropCount, Skip: override?.Skip, stage: list[index] }
    })
  })
})

const eventColumns = computed(() => [
  { title: t('Stage'), key: 'stage' },
  { title: t('enabled'), key: 'enabled', width: 90 },
  { title: t('inventory'), key: 'inventory', width: 100 },
  { title: t('targetCount'), key: 'targetCount', width: 140 },
])

const depotColumns = computed(() => [
  { title: t('item'), key: 'item', width: 180 },
  { title: t('Stage'), key: 'stage', width: 160 },
  { title: t('inventory'), key: 'inventory', width: 90 },
  { title: t('targetCount'), key: 'targetCount', width: 130 },
  { title: t('actions'), key: 'actions', width: 150 },
])

function updateEvent(
  row: EventDepotMaintainPlan,
  targetField: 'DropCount' | 'Skip',
  value: number | boolean
) {
  const { StageType, StageIndex, DropCount } = row
  const plan = depot.ensureEventPlan({ StageType, StageIndex, DropCount })
  if (targetField === 'Skip') {
    if (value) plan.Skip = true
    else delete plan.Skip
  } else if (StageType === 'orundum') {
    plan.OrundumDropCount = Number(value)
  } else {
    plan.DropCount = Number(value)
  }
  depot.savePlans()
}

function updateDefault(targetField: 'DropCount' | 'OrundumDropCount', value: number) {
  const plan = depot.ensureEventPlan(getEventDepotPresets()[0])
  plan[targetField] = value
  depot.savePlans()
}

function updateDepotCount(value: string | number | null, plan: DepotMaintainPlanRow) {
  const num = Number(value)
  if (!Number.isFinite(num) || num < 0) return
  plan.DropCount = num
  depot.savePlans()
}

function filterAutocomplete(input: string, option?: { value?: string; label?: string }) {
  const query = input.trim().toLowerCase()
  if (!query) return true
  return (
    String(option?.value ?? '')
      .toLowerCase()
      .includes(query) ||
    String(option?.label ?? '')
      .toLowerCase()
      .includes(query)
  )
}

async function run(operation: () => Promise<unknown>) {
  loading.value = true
  try {
    await operation()
  } catch (error) {
    report(error)
  } finally {
    loading.value = false
  }
}

async function load(refresh = false) {
  await Promise.all([
    request<{ data: Option[] }>('POST', '/maa/depot/items', script).then(result => {
      materials.value = result.data
    }),
    request<{ data: Option[]; recognizedAt: string | null }>('POST', '/maa/depot/inventory', {
      script,
      userId,
    }).then(result => {
      inventory.value = Object.fromEntries(result.data.map(({ value, label }) => [value, label]))
      recognizedAt.value = result.recognizedAt ?? ''
    }),
    props.eventMode
      ? request<{ data: Record<string, Overview> }>(
          'POST',
          `/stages/overview?refresh=${refresh}`
        ).then(result => {
          activity.value = result.data[props.server]
        })
      : Promise.resolve(),
  ])
}

onMounted(() => {
  void run(load)
})
watch(
  () => props.server,
  () => {
    if (props.eventMode) void run(load)
  }
)
</script>

<template>
  <div class="maa-stack">
    <a-row :gutter="[16, 0]">
      <a-col v-for="quota in quotas" :key="quota" :xs="24" :sm="12">
        <FieldInput
          :label="t(quota)"
          :value="task[quota] ?? null"
          :min="0"
          :max="9999"
          :readonly="isLocked"
          nullable
          @change="update('Task', { [quota]: $event })"
        />
      </a-col>
    </a-row>
    <p class="maa-hint">{{ t('quotaHint') }}</p>

    <a-space wrap>
      <a-button :disabled="isLocked" :loading="loading" @click="run(() => load(true))">
        <template #icon><ReloadOutlined /></template>
        {{ t('refresh') }}
      </a-button>
      <a-tag v-if="recognizedAt" color="default">{{ t('inventory') }} · {{ recognizedAt }}</a-tag>
    </a-space>

    <template v-if="eventMode">
      <a-row :gutter="[16, 0]">
        <a-col :xs="24" :sm="12">
          <FieldInput
            :label="t('eventDefault')"
            :value="allPlan?.DropCount ?? 999"
            :min="0"
            :readonly="isLocked"
            @change="updateDefault('DropCount', Number($event))"
          />
        </a-col>
        <a-col :xs="24" :sm="12">
          <FieldInput
            :label="t('orundumDefault')"
            :value="allPlan?.OrundumDropCount ?? 9999"
            :min="0"
            :readonly="isLocked"
            @change="updateDefault('OrundumDropCount', Number($event))"
          />
        </a-col>
      </a-row>

      <a-table
        v-if="activityRows.length"
        size="small"
        :data-source="activityRows"
        :columns="eventColumns"
        row-key="rowKey"
        :pagination="false"
        :scroll="{ x: 520 }"
      >
        <template #bodyCell="{ column, record }">
          <template v-if="column.key === 'stage'">
            {{ record.stage?.Display || `${t(record.StageType)} ${record.StageIndex}` }}
          </template>
          <template v-else-if="column.key === 'enabled'">
            <a-switch
              size="small"
              :checked="!record.Skip"
              :disabled="isLocked"
              @change="(checked: unknown) => updateEvent(record, 'Skip', !checked)"
            />
          </template>
          <template v-else-if="column.key === 'inventory'">
            {{ record.stage ? (inventory[eventDepotItemId(record.stage)] ?? '–') : '–' }}
          </template>
          <template v-else-if="column.key === 'targetCount'">
            <a-input-number
              class="maa-table-cell-input"
              :min="0"
              :value="record.DropCount"
              :disabled="isLocked"
              @change="
                (val: string | number | null) => {
                  const num = Number(val)
                  if (Number.isFinite(num) && num >= 0) updateEvent(record, 'DropCount', num)
                }
              "
            />
          </template>
        </template>
      </a-table>
      <NoData v-else :description="t('noActivity')" />
    </template>

    <template v-else>
      <a-space wrap>
        <a-button type="primary" :disabled="isLocked" @click="depot.addPlan">
          <template #icon><PlusOutlined /></template>
          {{ t('add') }}
        </a-button>
        <a-select
          v-model:value="preset"
          style="min-width: 180px"
          :options="presetOptions"
          :disabled="isLocked"
        />
        <a-button
          :disabled="isLocked"
          :loading="loading"
          @click="run(() => depot.importPreset(preset))"
        >
          <template #icon><ImportOutlined /></template>
          {{ t('import') }}
        </a-button>
      </a-space>

      <a-table
        size="small"
        :data-source="plans"
        :columns="depotColumns"
        row-key="key"
        :pagination="false"
        :scroll="{ x: 640 }"
      >
        <template #bodyCell="{ column, record, index }">
          <template v-if="column.key === 'item'">
            <a-auto-complete
              v-model:value="record.DropId"
              class="maa-table-cell-input"
              :options="materials"
              :filter-option="filterAutocomplete"
              :disabled="isLocked"
              @select="() => depot.onItemChange(record)"
              @blur="() => depot.onItemChange(record)"
            />
          </template>
          <template v-else-if="column.key === 'stage'">
            <a-auto-complete
              v-model:value="record.Stage"
              class="maa-table-cell-input"
              :options="stageOptions[record.DropId] ?? []"
              :filter-option="filterAutocomplete"
              :disabled="isLocked"
              @select="() => depot.onStageChange(record)"
              @blur="() => depot.onStageChange(record)"
            />
          </template>
          <template v-else-if="column.key === 'inventory'">
            {{ inventory[record.DropId] ?? '–' }}
          </template>
          <template v-else-if="column.key === 'targetCount'">
            <a-input-number
              class="maa-table-cell-input"
              :min="0"
              :value="record.DropCount"
              :disabled="isLocked"
              @change="(val: string | number | null) => updateDepotCount(val, record)"
            />
          </template>
          <template v-else-if="column.key === 'actions'">
            <a-space size="small">
              <a-tooltip :title="t('moveUp')">
                <a-button
                  size="small"
                  :disabled="isLocked || index === 0"
                  @click="depot.moveRow(index, -1)"
                >
                  <template #icon><ArrowUpOutlined /></template>
                </a-button>
              </a-tooltip>
              <a-tooltip :title="t('moveDown')">
                <a-button
                  size="small"
                  :disabled="isLocked || index === plans.length - 1"
                  @click="depot.moveRow(index, 1)"
                >
                  <template #icon><ArrowDownOutlined /></template>
                </a-button>
              </a-tooltip>
              <a-button
                size="small"
                danger
                :disabled="isLocked"
                @click="depot.removePlan(record.key)"
              >
                <template #icon><DeleteOutlined /></template>
              </a-button>
            </a-space>
          </template>
        </template>
      </a-table>
    </template>
  </div>
</template>
