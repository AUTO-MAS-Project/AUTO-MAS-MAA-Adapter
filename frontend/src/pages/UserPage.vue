<template>
  <a-form :model="formData" layout="vertical" class="maa-user-page config-form">
    <BasicInfoBlock :panel="accountPanel" :extra-fields="accountFields" />

    <ConfigSourceBlock
      :panel="panel"
      :show-import="false"
      :base-binding="{ group: 'Info', field: 'Base' }"
      :quick-config-binding="{ group: 'Info', field: 'IfQuickConfig' }"
    />

    <SectionCard variant="plain" :title="t('core.edit.taskConfiguration')">
      <template v-if="panel.hasBackupTargets?.value" #actions>
        <a-button size="small" :disabled="loading" @click="panel.openRestoreModal?.()">
          <template #icon><HistoryOutlined /></template>
          {{ t('core.edit.configRestoreTitle') }}
        </a-button>
      </template>

      <TaskPipelineSection
        v-if="formData.Info.IfQuickConfig"
        v-model:form-data="formData"
        :loading="loading"
        :stage-options="stageOptions"
        :activity-stages="activityStages"
        :activity-template="activityTemplate"
        :activity-stage-loading="activityStageLoading"
        :activity-stage-error="activityStageError"
        :depot-item-options="depotItemOptions"
        :depot-item-options-loading="depotItemOptionsLoading"
        :depot-item-options-error="depotItemOptionsError"
        :depot-stage-candidates="depotStageCandidates"
        :depot-stage-candidates-loading="depotStageCandidatesLoading"
        :depot-inventory="depotInventory"
        :depot-inventory-time="depotInventoryTime"
        :depot-plan-editor="depotPlanEditor!"
        :event-depot-plan-editor="eventDepotPlanEditor!"
        :fight-summary="fightSummary"
        :is-edit="Boolean(userId)"
        :infrastructure-importing="importInfrastLoading"
        :infrastructure-options="infrastructureOptions"
        :infrastructure-options-loading="infrastructureLoading"
        :infrast-plan-select="infrastPlanSelect"
        :infrast-plan-state="infrastPlanState"
        @select-and-import-infrastructure-config="handleImportCustomInfrast"
        @select-infrast-plan="handleSelectInfrastPlan"
        @save="handleFieldSave"
        @retry-activity="loadActivityStages(true)"
      >
        <template #fight-detail>
          <MaaStageConfig
            v-model:form-data="formData"
            :loading="loading"
            :stage-mode-options="displayStageModeOptions"
            :stage-options="stageOptions"
            :is-plan-mode="isPlanMode"
            :plan-status="planStatus === 'ready' && !planDayFields ? 'error' : planStatus"
            :display-medicine-numb="displayMedicineNumb"
            :display-series-numb="displaySeriesNumb"
            :max-series="maxSeries"
            :display-stage="displayStage"
            :display-stage1="displayStage1"
            :display-stage2="displayStage2"
            :display-stage3="displayStage3"
            :medicine-numb-tooltip="planTooltip"
            :series-numb-tooltip="planTooltip"
            :stage-tooltip="planTooltip"
            :stage1-tooltip="planTooltip"
            :stage2-tooltip="planTooltip"
            :stage3-tooltip="planTooltip"
            @update-medicine-numb="handleStageUpdate('MedicineNumb', $event)"
            @update-series-numb="handleStageUpdate('SeriesNumb', $event)"
            @update-stage="handleStageUpdate('Stage', $event)"
            @update-stage1="handleStageUpdate('Stage_1', $event)"
            @update-stage2="handleStageUpdate('Stage_2', $event)"
            @update-stage3="handleStageUpdate('Stage_3', $event)"
            @handle-add-custom-stage="handleAddCustomStage('Stage', $event)"
            @handle-add-custom-stage1="handleAddCustomStage('Stage_1', $event)"
            @handle-add-custom-stage2="handleAddCustomStage('Stage_2', $event)"
            @handle-add-custom-stage3="handleAddCustomStage('Stage_3', $event)"
            @save="handleFieldSave"
          />
        </template>
      </TaskPipelineSection>
    </SectionCard>

    <ScriptHooksBlock :panel="panel" />

    <NotifyBlock :panel="panel" />
  </a-form>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { HistoryOutlined } from '@ant-design/icons-vue'
import { SectionCard } from '@auto-mas/ui'
import {
  BasicInfoBlock,
  ConfigSourceBlock,
  NotifyBlock,
  ScriptHooksBlock,
} from '@auto-mas/blocks'
import { usePanel, type PluginPanelContext } from '@auto-mas/host'
import { useI18n } from '../shared/i18n'
import { providePanelContext } from '../shared/panelContext'
import { useDepotState } from '../features/depot/useDepotState'
import TaskPipelineSection from '../features/pipeline/TaskPipelineSection.vue'
import { useInfrastructure } from '../features/pipeline/useInfrastructure'
import { useMaaUserForm } from '../features/pipeline/useMaaUserForm'
import MaaStageConfig from '../features/stage/MaaStageConfig.vue'
import { maxSeriesForServer } from '../features/stage/stage'
import { useStageState } from '../features/stage/useStageState'

const props = defineProps<{ panel: PluginPanelContext }>()

const panel = usePanel(props.panel)
providePanelContext(panel)
const { t } = useI18n()

const accountFields = computed(() => [
  {
    field: 'Id',
    hint: t('core.edit.usedSwitchAccountsCn'),
    placeholder: t('core.edit.enterAccountId'),
    grid: { xs: 12, md: 12 },
  },
  {
    field: 'Password',
    hint: t('core.edit.userSPasswordStored'),
    placeholder: t('core.edit.passwordStoredOnlySo'),
    grid: { xs: 12, md: 12, startRow: true },
  },
  {
    field: 'Server',
    hint: t('core.edit.pickGameServerThis'),
    placeholder: t('core.edit.pickServer'),
    grid: { xs: 12, md: 12, startRow: true },
  },
])

const { scriptId, userId, formData, loading, handleFieldSave } = useMaaUserForm(panel)
const {
  stageOptions,
  appendCustomStage,
  activityStages,
  activityTemplate,
  activityStageLoading,
  activityStageError,
  loadActivityStages,
  displayStageModeOptions,
  isPlanMode,
  planStatus,
  planDayFields,
  displayMedicineNumb,
  displaySeriesNumb,
  maxSeries,
  displayStage,
  displayStage1,
  displayStage2,
  displayStage3,
  planTooltip,
  fightSummary,
} = useStageState({ panel, scriptId, userId, formData })
const {
  infrastructureOptions,
  infrastPlanState,
  infrastPlanSelect,
  infrastructureLoading,
  importInfrastLoading,
  handleImportCustomInfrast,
  handleSelectInfrastPlan,
} = useInfrastructure({ panel, scriptId, userId, formData })
const {
  depotItemOptions,
  depotItemOptionsLoading,
  depotItemOptionsError,
  depotInventory,
  depotInventoryTime,
  depotStageCandidates,
  depotStageCandidatesLoading,
  depotPlanEditor,
  eventDepotPlanEditor,
} = useDepotState({ panel, disabled: loading, scriptId, userId, formData, handleFieldSave })

const changingServer = ref(false)
const accountPanel: PluginPanelContext = {
  ...panel,
  busy: computed(() => panel.busy.value || changingServer.value),
  // 区服下拉先更新本地选中项，弹窗期间恢复已保存的区服。
  values: computed(() =>
    changingServer.value
      ? { ...panel.values.value, Info: { ...panel.values.value.Info } }
      : panel.values.value
  ),
  async saveConfig(changes, phase) {
    const serverChange = changes.find(({ group, field }) => group === 'Info' && field === 'Server')
    if (
      !serverChange ||
      isPlanMode.value ||
      !formData.Info.IfQuickConfig ||
      formData.Info.Base === 'native'
    ) {
      return panel.saveConfig(changes, phase)
    }
    const nextServer = String(serverChange.value)
    const max = maxSeriesForServer(nextServer)
    const current = Number(displaySeriesNumb.value)
    if (current <= max) return panel.saveConfig(changes, phase)

    const server = panel.t(`Info.Server.options.${nextServer}`).split(/\s*[(（]/, 1)[0]
    changingServer.value = true
    try {
      const { confirmed } = await panel.confirm({
        title: t('core.edit.switchServer'),
        message: t('core.edit.switchServerSeriesMessage', { server, max, current }),
        confirmText: t('core.edit.switchServerSeriesConfirm', { max }),
      })
      if (!confirmed) return { ok: false, code: 'cancelled', message: '' }
      return await panel.saveConfig(
        [...changes, { group: 'Stage', field: 'SeriesNumb', value: String(max) }],
        phase
      )
    } finally {
      changingServer.value = false
    }
  },
}

const handleStageUpdate = (field: string, value: string | number) => {
  if (isPlanMode.value) return
  void handleFieldSave(`Stage.${field}`, value)
}

const handleAddCustomStage = (field: string, stageName: string) => {
  const code = stageName.trim()
  if (!code) return
  appendCustomStage(code)
  if (!isPlanMode.value) {
    void handleFieldSave(`Stage.${field}`, code)
  }
}
</script>

<style scoped>
.maa-user-page {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.maa-user-page :deep(.ant-form-item-label > label) {
  font-weight: 500;
}
</style>
