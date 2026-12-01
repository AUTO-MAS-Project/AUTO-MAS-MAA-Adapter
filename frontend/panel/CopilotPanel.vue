<script setup lang="ts">
import { computed, onScopeDispose, ref, watch } from 'vue'
import { CloudDownloadOutlined, SearchOutlined, SyncOutlined } from '@ant-design/icons-vue'
import FieldInput from './FieldInput.vue'
import type { Editor, Option } from './bridge'
import type { CultivateGoalKind, CultivateTargetRow } from '../user/cultivateTargets'

type Result = {
  total: number
  ready: number
  trainable: number
  missing: number
  operators: {
    operatorId: string
    name: string
    owned: boolean
    goals: { kind: CultivateGoalKind; target_id: string; to_level: number }[]
  }[]
  assignments: { id: number; title: string; stage: string; state: string }[]
}
type SourceState = { count: number; running: boolean; available: boolean; error: string }

const props = defineProps<{ editor: Editor; binding: string }>()
const emit = defineEmits<{ merge: [targets: CultivateTargetRow[]] }>()
const { target, disabled, t, request, report } = props.editor
const source = ref('all')
const query = ref('')
const coverage = ref(90)
const requireModules = ref(true)
const ignoreLevelGaps = ref(false)
const busy = ref(false)
const sourceState = ref<SourceState>()
const authors = ref<Option[]>([])
const authorName = ref('')
const result = ref<Result>()
const selected = ref<string[]>([])
let poll: ReturnType<typeof setTimeout> | undefined
let sourceVersion = 0

const isLocked = computed(() => disabled.value || busy.value || !props.binding)
const operators = computed(
  () => result.value?.operators.filter(item => item.owned && item.goals.length) ?? []
)
const sourceOptions = computed(() =>
  ['all', 'author', 'set', 'copilot'].map(value => ({
    value,
    label: t(`source-${value}`),
  }))
)
const assignmentColumns = computed(() => [
  { title: t('Stage'), dataIndex: 'stage', key: 'stage', width: 120 },
  { title: t('source-copilot'), dataIndex: 'title', key: 'title' },
  { title: t('actions'), dataIndex: 'state', key: 'state', width: 120 },
])

async function run(operation: () => Promise<void>) {
  busy.value = true
  try {
    await operation()
  } catch (error) {
    report(error)
  } finally {
    busy.value = false
  }
}

function analyze() {
  const version = sourceVersion
  result.value = undefined
  void run(async () => {
    const { scriptId, userId } = target.value
    const analyzed = await request<Result>('POST', '/maa/copilot/analyze', {
      scriptId,
      userId,
      bindingKey: props.binding,
      source: source.value,
      query: query.value.trim(),
      coverage: coverage.value,
      requireModules: requireModules.value,
      ignoreLevelGaps: ignoreLevelGaps.value,
    })
    if (version !== sourceVersion) return
    result.value = analyzed
    selected.value = operators.value.map(item => item.operatorId)
  })
}

function searchAuthors() {
  void run(async () => {
    const response = await request<{ data: Option[] }>('POST', '/maa/copilot/authors', {
      keyword: authorName.value.trim(),
    })
    authors.value = response.data
    query.value = authors.value.length === 1 ? authors.value[0].value : ''
  })
}

function syncSource(refresh: boolean) {
  const version = ++sourceVersion
  clearTimeout(poll)
  const scope = { source: source.value, query: query.value.trim() }
  const sync = async (action: 'load' | 'refresh' | 'status') => {
    try {
      const next = await request<SourceState>('POST', '/maa/copilot/source', { ...scope, action })
      if (version !== sourceVersion) return
      sourceState.value = next
      if (next.running)
        poll = setTimeout(() => {
          void sync('status')
        }, 1500)
    } catch (error) {
      if (version === sourceVersion) {
        sourceState.value = undefined
        report(error)
      }
    }
  }
  void run(() => sync(refresh ? 'refresh' : 'load'))
}

function clearSource() {
  sourceVersion++
  clearTimeout(poll)
  result.value = undefined
  sourceState.value = undefined
}

function changeSource(value: unknown) {
  source.value = String(value)
  query.value = ''
}

watch([source, query, () => props.binding], clearSource)
watch(authorName, () => {
  authors.value = []
  query.value = ''
})
watch([coverage, requireModules, ignoreLevelGaps], () => {
  result.value = undefined
})
onScopeDispose(clearSource)

function merge() {
  emit(
    'merge',
    operators.value
      .filter(item => selected.value.includes(item.operatorId))
      .map(item => ({
        operatorId: item.operatorId,
        rawGoals: item.goals,
      }))
  )
}
</script>

<template>
  <a-collapse class="maa-collapse">
    <a-collapse-panel key="copilot" :header="t('copilot')">
      <div class="maa-stack">
        <a-row :gutter="[16, 12]" align="middle">
          <a-col :xs="24" :md="12">
            <FieldInput
              :label="t('copilotSource')"
              :value="source"
              :options="sourceOptions"
              :readonly="isLocked"
              @change="changeSource"
            />
          </a-col>
          <a-col v-if="source === 'set' || source === 'copilot'" :xs="24" :md="12">
            <a-form-item :label="t('copilotQuery')">
              <a-input v-model:value="query" size="large" :disabled="isLocked" />
            </a-form-item>
          </a-col>
          <a-col :xs="24" :md="12">
            <FieldInput
              :label="t('coverage')"
              :value="coverage"
              :min="1"
              :max="100"
              :readonly="isLocked"
              @change="coverage = Number($event)"
            />
          </a-col>
          <a-col :xs="24" :md="12">
            <FieldInput
              :label="t('requireModules')"
              :value="requireModules"
              :readonly="isLocked"
              @change="requireModules = Boolean($event)"
            />
          </a-col>
          <a-col :xs="24" :md="12">
            <FieldInput
              :label="t('ignoreLevelGaps')"
              :value="ignoreLevelGaps"
              :readonly="isLocked"
              @change="ignoreLevelGaps = Boolean($event)"
            />
          </a-col>
        </a-row>

        <a-row v-if="source === 'author'" :gutter="[12, 12]" align="middle">
          <a-col :xs="24" :md="10">
            <a-input
              v-model:value="authorName"
              size="large"
              :placeholder="t('searchAuthors')"
              :disabled="isLocked"
              @press-enter="searchAuthors"
            />
          </a-col>
          <a-col :xs="24" :md="4">
            <a-button
              size="large"
              block
              :disabled="isLocked || !authorName.trim()"
              :loading="busy"
              @click="searchAuthors"
            >
              <template #icon><SearchOutlined /></template>
              {{ t('searchAuthors') }}
            </a-button>
          </a-col>
          <a-col v-if="authors.length" :xs="24" :md="10">
            <a-select
              v-model:value="query"
              size="large"
              style="width: 100%"
              :placeholder="t('source-author')"
              :options="authors"
              :disabled="isLocked"
              allow-clear
            />
          </a-col>
        </a-row>

        <a-space wrap>
          <a-button
            :disabled="isLocked || (source !== 'all' && !query.trim()) || sourceState?.running"
            :loading="busy"
            @click="syncSource(false)"
          >
            <template #icon><CloudDownloadOutlined /></template>
            {{ t('loadSource') }}
          </a-button>
          <a-button
            :disabled="isLocked || (source !== 'all' && !query.trim()) || sourceState?.running"
            :loading="busy"
            @click="syncSource(true)"
          >
            <template #icon><SyncOutlined /></template>
            {{ t('syncSource') }}
          </a-button>
          <a-button
            type="primary"
            :disabled="isLocked || (source !== 'all' && !query.trim()) || sourceState?.running"
            :loading="busy"
            @click="analyze"
          >
            {{ t('analyze') }}
          </a-button>
        </a-space>

        <a-alert v-if="sourceState?.error" type="error" show-icon :message="sourceState.error" />
        <a-alert
          v-if="sourceState?.running"
          type="info"
          show-icon
          :message="t('syncInProgress')"
        />
        <p v-else-if="sourceState?.available" class="maa-hint">
          {{ t('sourceCount') }} {{ sourceState.count }}
        </p>

        <template v-if="result">
          <a-space wrap>
            <a-tag color="success">{{ t('ready') }} {{ result.ready }} / {{ result.total }}</a-tag>
            <a-tag color="processing">{{ t('trainable') }} {{ result.trainable }}</a-tag>
            <a-tag color="warning">{{ t('missing') }} {{ result.missing }}</a-tag>
          </a-space>

          <div v-if="operators.length" class="maa-result-list">
            <a-checkbox-group v-model:value="selected" :disabled="isLocked">
              <a-row :gutter="[12, 8]">
                <a-col v-for="item in operators" :key="item.operatorId" :xs="12" :sm="8" :md="6">
                  <a-checkbox :value="item.operatorId">{{ item.name }}</a-checkbox>
                </a-col>
              </a-row>
            </a-checkbox-group>
          </div>

          <div>
            <a-button
              type="primary"
              :disabled="isLocked || !selected.length"
              @click="merge"
            >
              {{ t('mergeGoals') }}
            </a-button>
          </div>

          <a-collapse class="maa-collapse">
            <a-collapse-panel
              key="assignments"
              :header="`${t('source-copilot')} (${result.assignments.length})`"
            >
              <a-table
                size="small"
                :data-source="result.assignments"
                :columns="assignmentColumns"
                row-key="id"
                :pagination="result.assignments.length > 20 ? { pageSize: 20 } : false"
              >
                <template #bodyCell="{ column, record }">
                  <template v-if="column.key === 'state'">
                    <a-tag>{{ t(record.state) }}</a-tag>
                  </template>
                </template>
              </a-table>
            </a-collapse-panel>
          </a-collapse>
        </template>
      </div>
    </a-collapse-panel>
  </a-collapse>
</template>
