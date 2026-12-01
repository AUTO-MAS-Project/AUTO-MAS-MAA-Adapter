<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { SectionCard } from '@auto-mas/ui'
import CultivationPanel from './CultivationPanel.vue'
import DepotPanel from './DepotPanel.vue'
import FieldInput from './FieldInput.vue'
import InfrastructurePanel from './InfrastructurePanel.vue'
import StageFields from './StageFields.vue'
import { usePanel, type Fields, type HostPluginPanelContext, type Option, type Value } from './bridge'
import { labelWeekday, useStageOptions, weekdays } from './stage'

const props = defineProps<{ panel: HostPluginPanelContext }>()
const editor = usePanel(props.panel)
const { config, target, locale, disabled, error, fieldErrors, t, request, update, report } = editor

const task = computed(() => config.value.Task ?? {})
const stage = computed(() => config.value.Stage ?? {})
const user = ref<{ server: string; quickConfig: boolean; plans: Option[] }>()
const planFields = ref<Fields>()
const activePanels = ref<string[]>([])
const opened = ref({ infrast: false, event: false, cultivate: false, depot: false, fight: false })
const isFixed = computed(() => stage.value.StageMode === 'Fixed')
const options = useStageOptions(
  editor,
  () => 'User',
  () => user.value?.server ?? ''
)

const daily = ['IfStartUp', 'IfRecruit', 'IfMall', 'IfAward', 'IfSwitchTheme', 'IfGreenTicketStore']
const annihilationOptions = [
  'Close',
  'Annihilation',
  'Chernobog@Annihilation',
  'LungmenOutskirts@Annihilation',
  'LungmenDowntown@Annihilation',
]
const toggle = (field: string, value: Value) => update('Task', { [field]: value })

watch(activePanels, keys => {
  if (keys.includes('infrast')) opened.value.infrast = true
  if (keys.includes('event')) opened.value.event = true
  if (keys.includes('cultivate')) opened.value.cultivate = true
  if (keys.includes('depot')) opened.value.depot = true
  if (keys.includes('fight')) opened.value.fight = true
})

watch(
  config,
  async (_, __, onCleanup) => {
    let current = true
    onCleanup(() => {
      current = false
    })
    try {
      const { scriptId, userId } = target.value
      const next = await request<NonNullable<typeof user.value>>(
        'GET',
        `/editor/user/${scriptId}/${userId}`
      )
      if (current) user.value = next
    } catch (cause) {
      if (current) report(cause)
    }
  },
  { immediate: true }
)

watch(
  () => [stage.value.StageMode, user.value?.server] as const,
  async ([mode, server], _, onCleanup) => {
    let current = true
    onCleanup(() => {
      current = false
    })
    planFields.value = undefined
    if (!server || !mode || mode === 'Fixed') return
    try {
      const day = await request<Fields>(
        'GET',
        `/editor/plan/${encodeURIComponent(String(mode))}/active?server=${encodeURIComponent(server)}`
      )
      if (current) planFields.value = day
    } catch (cause) {
      if (current) report(cause)
    }
  },
  { immediate: true }
)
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

    <SectionCard variant="plain" :title="t('pipeline')">
      <a-spin v-if="!user" />
      <a-alert v-else-if="!user.quickConfig" type="info" show-icon :message="t('quickConfigOff')" />
      <div v-else class="maa-stack">
        <a-row :gutter="[16, 12]">
          <a-col v-for="field in daily" :key="field" :xs="24" :sm="12" :lg="8">
            <FieldInput
              :label="t(field)"
              :value="Boolean(task[field])"
              :readonly="disabled"
              @change="toggle(field, $event)"
            />
          </a-col>
        </a-row>

        <a-row :gutter="[16, 0]">
          <a-col :xs="24" :md="12">
            <FieldInput
              :label="t('Annihilation')"
              :value="task.Annihilation ?? 'Close'"
              :options="annihilationOptions.map(value => ({ value, label: t(value) }))"
              :readonly="disabled"
              @change="toggle('Annihilation', $event)"
            />
          </a-col>
          <a-col v-if="task.Annihilation && task.Annihilation !== 'Close'" :xs="24" :md="12">
            <FieldInput
              :label="t('AnnihilationStartWeekday')"
              :value="task.AnnihilationStartWeekday ?? 'Monday'"
              :options="weekdays.map(value => ({ value, label: labelWeekday(value, locale) }))"
              :readonly="disabled"
              @change="toggle('AnnihilationStartWeekday', $event)"
            />
          </a-col>
        </a-row>

        <a-collapse v-model:activeKey="activePanels" class="maa-collapse">
          <a-collapse-panel key="infrast" :header="t('IfInfrast')">
            <template #extra>
              <a-tag :color="task.IfInfrast ? 'processing' : 'default'">
                {{ task.IfInfrast ? t('enabled') : t('Close') }}
              </a-tag>
            </template>
            <InfrastructurePanel v-if="opened.infrast" :editor="editor" />
          </a-collapse-panel>

          <a-collapse-panel key="event" :header="t('IfEventDepotMaintain')">
            <template #extra>
              <a-tag :color="task.IfEventDepotMaintain ? 'processing' : 'default'">
                {{ task.IfEventDepotMaintain ? t('enabled') : t('Close') }}
              </a-tag>
            </template>
            <div class="maa-stack">
              <FieldInput
                :label="t('enabled')"
                :value="Boolean(task.IfEventDepotMaintain)"
                :readonly="disabled"
                @change="toggle('IfEventDepotMaintain', $event)"
              />
              <DepotPanel v-if="opened.event" :editor="editor" :server="user.server" event-mode />
            </div>
          </a-collapse-panel>

          <a-collapse-panel key="cultivate" :header="t('IfCultivate')">
            <template #extra>
              <a-tag :color="task.IfCultivate ? 'processing' : 'default'">
                {{ task.IfCultivate ? t('enabled') : t('Close') }}
              </a-tag>
            </template>
            <div class="maa-stack">
              <FieldInput
                :label="t('enabled')"
                :value="Boolean(task.IfCultivate)"
                :readonly="disabled"
                @change="toggle('IfCultivate', $event)"
              />
              <CultivationPanel v-if="opened.cultivate" :editor="editor" />
            </div>
          </a-collapse-panel>

          <a-collapse-panel key="depot" :header="t('IfDepotMaintain')">
            <template #extra>
              <a-tag :color="task.IfDepotMaintain ? 'processing' : 'default'">
                {{ task.IfDepotMaintain ? t('enabled') : t('Close') }}
              </a-tag>
            </template>
            <div class="maa-stack">
              <FieldInput
                :label="t('enabled')"
                :value="Boolean(task.IfDepotMaintain)"
                :readonly="disabled"
                @change="toggle('IfDepotMaintain', $event)"
              />
              <DepotPanel v-if="opened.depot" :editor="editor" :server="user.server" />
            </div>
          </a-collapse-panel>

          <a-collapse-panel key="fight" :header="t('IfFight')">
            <template #extra>
              <a-tag :color="task.IfFight ? 'processing' : 'default'">
                {{ task.IfFight ? t('enabled') : t('Close') }}
              </a-tag>
            </template>
            <div class="maa-stack">
              <a-row :gutter="[16, 12]" align="middle">
                <a-col :xs="24" :md="12">
                  <FieldInput
                    :label="t('enabled')"
                    :value="Boolean(task.IfFight)"
                    :readonly="disabled"
                    @change="toggle('IfFight', $event)"
                  />
                </a-col>
                <a-col :xs="24" :md="12">
                  <FieldInput
                    :label="t('StageMode')"
                    :value="stage.StageMode ?? 'Fixed'"
                    :options="[{ value: 'Fixed', label: t('fixed') }, ...user.plans]"
                    :readonly="disabled"
                    @change="update('Stage', { StageMode: $event })"
                  />
                </a-col>
              </a-row>
              <StageFields
                v-if="isFixed || planFields"
                :values="isFixed ? stage : planFields!"
                :options="options"
                :readonly="disabled || !isFixed"
                :t="t"
                @change="(field, value) => update('Stage', { [field]: value })"
              />
            </div>
          </a-collapse-panel>
        </a-collapse>
      </div>
    </SectionCard>
  </a-form>
</template>
