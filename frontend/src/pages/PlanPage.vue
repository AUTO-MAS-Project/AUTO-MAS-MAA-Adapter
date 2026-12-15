<script setup lang="ts">
import { computed, ref, shallowReactive, watch, watchEffect } from 'vue'
import { planEditorKey } from '../features/stage/planEditorKey'
import { SaveOutlined, SwapOutlined } from '@ant-design/icons-vue'
import { SectionCard } from '@auto-mas/ui'
import FieldInput from '../features/stage/FieldInput.vue'
import StageFields from '../features/stage/StageFields.vue'
import { usePanel, type PluginPanelChange, type PluginPanelContext } from '@auto-mas/host'
import {
  labelWeekday,
  maxSeriesForServer,
  stageCodes,
  useStageOptions,
  weekdays,
} from '../features/stage/stage'

const props = defineProps<{ panel: PluginPanelContext }>()
const panel = usePanel(props.panel)
const { values: config, locale, fieldErrors } = panel
const changes = shallowReactive(new Map<string, PluginPanelChange>())
const saving = ref(false)
const error = ref('')
const disabled = computed(() => panel.locked.value || panel.busy.value || saving.value)

function t(key: string) {
  void locale.value
  const normalized = planEditorKey(key)
  const full = `panel.editor.${normalized}`
  const translated = panel.t(full)
  return translated && translated !== full ? translated : key
}

function report(cause: unknown) {
  error.value = cause instanceof Error ? cause.message : String(cause)
  panel.notify('error', error.value)
}

// 记录此页编辑过的字段，保存按钮只提交这些字段。编辑值由宿主草稿提供。
watch(panel.configRevision, () => {
  for (const [key, { group, field, value }] of changes) {
    if (config.value[group]?.[field] !== value) changes.delete(key)
  }
})

async function editFields(batch: PluginPanelChange[]) {
  const edited = batch.filter(({ group, field, value }) => {
    const previous = changes.get(`${group}.${field}`)
    return (previous ? previous.value : config.value[group]?.[field]) !== value
  })
  if (!edited.length) return
  for (const change of edited) changes.set(`${change.group}.${change.field}`, change)
  try {
    const result = await panel.saveConfig(edited, 'draft')
    if (!result.ok) throw new Error(result.message || '保存失败')
  } catch (cause) {
    report(cause)
  }
}

async function savePlan() {
  const edits = [...changes]
  error.value = ''
  saving.value = true
  try {
    const result = await panel.saveConfig(
      edits.map(([, change]) => change),
      'commit'
    )
    if (!result.ok) throw new Error(result.message || '保存失败')
    for (const [key, change] of edits) {
      if (changes.get(key) === change) changes.delete(key)
    }
  } catch (cause) {
    report(cause)
  } finally {
    saving.value = false
  }
}

const info = computed(() => config.value.info ?? {})
const groups = computed(() => {
  if (info.value.mode === 'Weekly') return weekdays
  if (info.value.mode === 'Rotate') {
    return Array.from(
      { length: Number(info.value.rotate_days || 1) },
      (_, index) => `day${index + 1}`
    )
  }
  return ['all']
})
const modes = computed(() => ['ALL', 'Weekly', 'Rotate'].map(value => ({ value, label: t(value) })))
const group = ref('all')
const customStage = ref('')
const replacementStage = ref('')

watchEffect(() => {
  if (!groups.value.includes(group.value)) group.value = groups.value[0]
})

const options = useStageOptions(
  panel,
  () =>
    weekdays.includes(group.value) ? group.value[0].toUpperCase() + group.value.slice(1) : 'ALL',
  () => 'Official',
  report
)

const groupLabel = (value: string) => {
  if (value === 'all') return t('ALL')
  if (weekdays.includes(value)) return labelWeekday(value, locale.value)
  return `${t('day')} ${value.slice(3)}`
}

function renameStage() {
  const oldStage = customStage.value.trim()
  if (!oldStage) return
  const nextStage = replacementStage.value.trim() || '-'
  const edits = Object.entries(config.value).flatMap(([day, values]) =>
    stageCodes
      .filter(field => values[field] === oldStage)
      .map(field => ({ group: day, field, value: nextStage }))
  )
  void editFields(edits)
  customStage.value = ''
  replacementStage.value = ''
}
</script>

<template>
  <a-form layout="vertical" class="maa-panel">
    <a-alert v-if="error" type="error" show-icon closable :message="error" @close="error = ''" />

    <div v-if="Object.keys(fieldErrors).length" class="maa-field-errors">
      <a-alert
        v-for="(message, key) in fieldErrors"
        :key="key"
        type="error"
        show-icon
        :message="message"
      />
    </div>

    <SectionCard variant="plain" :title="t('plan')">
      <template #actions>
        <a-button
          v-if="changes.size"
          type="primary"
          :loading="saving"
          :disabled="disabled"
          @click="savePlan"
        >
          <template #icon><SaveOutlined /></template>
          {{ t('save') }}
        </a-button>
      </template>

      <div class="maa-stack">
        <a-row :gutter="[16, 0]">
          <a-col :xs="24" :md="12">
            <FieldInput
              :label="t('mode')"
              :options="modes"
              :value="info.mode ?? 'ALL'"
              :readonly="disabled"
              @change="editFields([{ group: 'info', field: 'mode', value: $event }])"
            />
          </a-col>
          <a-col v-if="info.mode === 'Rotate'" :xs="24" :md="12">
            <FieldInput
              :label="t('cycle')"
              :value="info.rotate_days ?? 1"
              :min="1"
              :max="31"
              :readonly="disabled"
              @change="editFields([{ group: 'info', field: 'rotate_days', value: $event }])"
            />
          </a-col>
        </a-row>

        <a-tabs v-if="groups.length > 1" v-model:activeKey="group" size="small">
          <a-tab-pane v-for="day in groups" :key="day" :tab="groupLabel(day)" />
        </a-tabs>

        <StageFields
          v-if="config[group]"
          :values="config[group]"
          :options="options"
          :max-series="maxSeriesForServer('Official')"
          :readonly="disabled"
          :t="t"
          @change="(field, value) => editFields([{ group, field, value }])"
        />

        <a-collapse class="maa-collapse">
          <a-collapse-panel key="replace" :header="t('replaceStage')">
            <a-row :gutter="[12, 12]" align="middle">
              <a-col :xs="24" :sm="9">
                <a-input
                  v-model:value="customStage"
                  size="large"
                  :placeholder="t('fromStage')"
                  :disabled="disabled"
                />
              </a-col>
              <a-col :xs="24" :sm="9">
                <a-input
                  v-model:value="replacementStage"
                  size="large"
                  :placeholder="t('toStage')"
                  :disabled="disabled"
                />
              </a-col>
              <a-col :xs="24" :sm="6">
                <a-button
                  type="primary"
                  size="large"
                  block
                  :disabled="disabled || !customStage.trim()"
                  @click="renameStage"
                >
                  <template #icon><SwapOutlined /></template>
                  {{ t('apply') }}
                </a-button>
              </a-col>
            </a-row>
          </a-collapse-panel>
        </a-collapse>
      </div>
    </SectionCard>
  </a-form>
</template>
