<script setup lang="ts">
import { computed, ref, watchEffect } from 'vue'
import { SaveOutlined, SwapOutlined } from '@ant-design/icons-vue'
import { SectionCard } from '@auto-mas/ui'
import FieldInput from '../features/stage/FieldInput.vue'
import StageFields from '../features/stage/StageFields.vue'
import { usePanel, type HostPluginPanelContext } from '../shared/bridge'
import { labelWeekday, stageCodes, useStageOptions, weekdays } from '../features/stage/stage'

const props = defineProps<{ panel: HostPluginPanelContext }>()
const editor = usePanel(props.panel)
const { config, locale, disabled, saving, changes, error, fieldErrors, t, update } = editor

const info = computed(() => config.value.Info ?? {})
const groups = computed(() => {
  if (info.value.Mode === 'Weekly') return weekdays
  if (info.value.Mode === 'Rotate') {
    return Array.from({ length: Number(info.value.RotateDays || 1) }, (_, index) => `Day${index + 1}`)
  }
  return ['ALL']
})
const modes = computed(() => ['ALL', 'Weekly', 'Rotate'].map(value => ({ value, label: t(value) })))
const group = ref('ALL')
const customStage = ref('')
const replacementStage = ref('')

watchEffect(() => {
  if (!groups.value.includes(group.value)) group.value = groups.value[0]
})

const options = useStageOptions(
  editor,
  () => (weekdays.includes(group.value) ? group.value : 'ALL'),
  () => 'Official'
)

const groupLabel = (value: string) => {
  if (value === 'ALL') return t('ALL')
  if (weekdays.includes(value)) return labelWeekday(value, locale.value)
  return `${t('day')} ${value.slice(3)}`
}

function renameStage() {
  const oldStage = customStage.value.trim()
  if (!oldStage) return
  const nextStage = replacementStage.value.trim() || '-'
  for (const [day, values] of Object.entries(config.value)) {
    const fields = stageCodes.filter(field => values[field] === oldStage)
    if (fields.length) void update(day, Object.fromEntries(fields.map(field => [field, nextStage])))
  }
  customStage.value = ''
  replacementStage.value = ''
}
</script>

<template>
  <a-form layout="vertical" class="maa-panel">
    <a-alert
      v-if="error"
      type="error"
      show-icon
      closable
      :message="error"
      @close="error = ''"
    />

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
          @click="editor.save()"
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
              :value="info.Mode ?? 'ALL'"
              :readonly="disabled"
              @change="update('Info', { Mode: $event })"
            />
          </a-col>
          <a-col v-if="info.Mode === 'Rotate'" :xs="24" :md="12">
            <FieldInput
              :label="t('cycle')"
              :value="info.RotateDays ?? 1"
              :min="1"
              :max="31"
              :readonly="disabled"
              @change="update('Info', { RotateDays: $event })"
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
          :readonly="disabled"
          :t="t"
          @change="(field, value) => update(group, { [field]: value })"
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
