<template>
  <a-form :model="formData" layout="vertical" class="maa-script-page config-form">
    <a-alert :message="t('core.edit.howUseThis')" type="info" show-icon class="notice-alert">
      <template #description>
        <div class="notice-content">
          <p>{{ t('core.edit.annihilationLaunchesItsOwn') }}</p>
          <p>{{ t('plugins.maa_adapter.edit.maaAdapterSupportsEmulators') }}</p>
        </div>
      </template>
    </a-alert>

    <!-- 基本信息 -->
    <SectionCard variant="plain" :title="t('core.edit.basicInfo')">
      <a-row :gutter="24">
        <a-col :span="8">
          <a-form-item>
            <template #label>
              <FieldLabelWithHint :text="t('core.edit.scriptName')" variant="form" />
            </template>
            <a-input
              v-model:value="formData.Info.Name"
              :placeholder="t('core.edit.enterScriptName')"
              size="large"
              class="modern-input"
              :disabled="disabled"
              @blur="saveField('Info', 'Name', formData.Info.Name)"
            />
          </a-form-item>
        </a-col>
        <a-col :span="16">
          <a-form-item>
            <template #label>
              <FieldLabelWithHint
                :text="t('plugins.maa_adapter.edit.maaPath')"
                :hint="t('core.edit.pickFolderHoldingMaa2')"
                variant="form"
              />
            </template>
            <PathPickerField
              v-model="formData.Info.Path"
              mode="folder"
              :disabled="disabled"
              :placeholder="t('core.edit.pickFolderHoldingMaa')"
              :pick-label="t('core.edit.pickFolder')"
              @pick="selectMaaPath"
            />
          </a-form-item>
        </a-col>
      </a-row>
    </SectionCard>

    <!-- 模拟器 / 游戏绑定 -->
    <GameBindingBlock :panel="panel" />

    <!-- 运行配置 -->
    <SectionCard variant="plain" :title="t('core.edit.runConfiguration')">
      <ScriptHardTimeoutField
        v-model:value="formData.Run.HardTimeLimit"
        @save="saveField('Run', 'HardTimeLimit', formData.Run.HardTimeLimit)"
      />
      <a-row :gutter="24">
        <a-col :span="12">
          <a-form-item>
            <template #label>
              <FieldLabelWithHint :text="t('core.edit.accountSwitchingMethod')" variant="form" />
            </template>
            <a-select
              v-model:value="formData.Run.TaskTransitionMethod"
              size="large"
              :disabled="disabled"
              @change="saveField('Run', 'TaskTransitionMethod', $event)"
            >
              <a-select-option value="ExitEmulator">{{
                t('core.edit.restartEmulator')
              }}</a-select-option>
              <a-select-option value="ExitGame">{{
                t('core.edit.restartArknights')
              }}</a-select-option>
              <a-select-option value="NoAction">{{
                t('core.edit.switchAccountDirectly')
              }}</a-select-option>
            </a-select>
          </a-form-item>
        </a-col>
        <a-col :span="12">
          <ScriptRunLimitField
            v-model="formData.Run.ProxyTimesLimit"
            kind="daily"
            :label="t('core.edit.runsPerDayThis')"
            :hint="t('core.edit.skipRunOnceThis')"
            enhanced
            @save="saveField('Run', 'ProxyTimesLimit', formData.Run.ProxyTimesLimit)"
          />
        </a-col>
      </a-row>
      <a-row :gutter="24">
        <a-col :span="8">
          <a-form-item>
            <template #label>
              <FieldLabelWithHint
                :text="t('core.edit.annihilationTimeoutMinutes')"
                :hint="t('core.edit.treatAnnihilationRunAs')"
                variant="form"
              />
            </template>
            <a-input-number
              v-model:value="formData.Run.AnnihilationTimeLimit"
              :min="1"
              :max="9999"
              size="large"
              class="modern-number-input"
              style="width: 100%"
              :disabled="disabled"
              @blur="saveField('Run', 'AnnihilationTimeLimit', formData.Run.AnnihilationTimeLimit)"
            />
          </a-form-item>
        </a-col>
        <a-col :span="8">
          <a-form-item>
            <template #label>
              <FieldLabelWithHint
                :text="t('core.edit.dailyRunTimeoutMinutes')"
                :hint="t('core.edit.treatDailyRunAs2')"
                variant="form"
              />
            </template>
            <a-input-number
              v-model:value="formData.Run.RoutineTimeLimit"
              :min="1"
              :max="9999"
              size="large"
              class="modern-number-input"
              style="width: 100%"
              :disabled="disabled"
              @blur="saveField('Run', 'RoutineTimeLimit', formData.Run.RoutineTimeLimit)"
            />
          </a-form-item>
        </a-col>
        <a-col :span="8">
          <ScriptRunLimitField
            v-model="formData.Run.RunTimesLimit"
            kind="retry"
            :label="t('core.edit.retryLimit')"
            :hint="t('core.edit.ifRunStillUnfinished')"
            enhanced
            @save="saveField('Run', 'RunTimesLimit', formData.Run.RunTimesLimit)"
          />
        </a-col>
      </a-row>
    </SectionCard>

    <!-- 游戏更新 -->
    <SectionCard variant="plain" :title="t('core.edit.gameUpdate')">
      <a-row :gutter="24">
        <a-col :span="8">
          <a-form-item>
            <template #label>
              <FieldLabelWithHint
                :text="t('core.edit.checkGameUpdateBefore')"
                :hint="t('core.edit.beforeStartingMaaCompare')"
                variant="form"
              />
            </template>
            <a-select
              v-model:value="formData.Run.IfCheckGameUpdate"
              size="large"
              style="width: 100%"
              :disabled="disabled"
              @change="saveField('Run', 'IfCheckGameUpdate', $event)"
            >
              <a-select-option :value="true">{{ t('core.edit.yes') }}</a-select-option>
              <a-select-option :value="false">{{ t('core.edit.no') }}</a-select-option>
            </a-select>
          </a-form-item>
        </a-col>
        <a-col :span="8">
          <a-form-item>
            <template #label>
              <FieldLabelWithHint
                :text="t('core.edit.installGamePackageAutomatically')"
                :hint="t('core.edit.whenClientDetectedAs')"
                variant="form"
              />
            </template>
            <a-select
              v-model:value="formData.Run.IfAutoInstallGameApk"
              size="large"
              style="width: 100%"
              :disabled="disabled || !formData.Run.IfCheckGameUpdate"
              @change="saveField('Run', 'IfAutoInstallGameApk', $event)"
            >
              <a-select-option :value="true">{{ t('core.edit.yes') }}</a-select-option>
              <a-select-option :value="false">{{ t('core.edit.no') }}</a-select-option>
            </a-select>
          </a-form-item>
        </a-col>
        <a-col :span="8">
          <a-form-item>
            <template #label>
              <FieldLabelWithHint
                :text="t('core.edit.gameUpdateTimeoutMinutes')"
                :hint="t('core.edit.timeoutDownloadingInstallingGame')"
                variant="form"
              />
            </template>
            <a-input-number
              v-model:value="formData.Run.GameUpdateTimeLimit"
              :min="1"
              :max="9999"
              size="large"
              class="modern-number-input"
              style="width: 100%"
              :disabled="disabled || !formData.Run.IfCheckGameUpdate"
              @blur="saveField('Run', 'GameUpdateTimeLimit', formData.Run.GameUpdateTimeLimit)"
            />
          </a-form-item>
        </a-col>
      </a-row>
    </SectionCard>

    <!-- 更新接管 -->
    <ProgramUpdateSettings
      :ready="!disabled"
      :enabled="formData.Update.TakeoverEnabled"
      :channel="formData.Update.Channel"
      :cdk="formData.Update.MirrorChyanCDK"
      :title="t('core.edit.updateTakeover')"
      :hint="t('core.edit.updateTakeoverTip')"
      :cdk-hint="t('core.edit.updateTakeoverCdkTip')"
      @enabled="handleUpdateEnabled"
      @channel="handleUpdateChannel"
      @cdk="formData.Update.MirrorChyanCDK = $event"
      @save-cdk="handleSaveCdk"
    >
      <template #package-mode>
        <a-col :span="6">
          <UpdatePackageMode
            v-model="formData.Update.PackageMode"
            :disabled="disabled || !formData.Update.TakeoverEnabled"
            @change="saveField('Update', 'PackageMode', $event)"
          />
        </a-col>
      </template>
      <template #cdk-status>
        <MirrorCdkStatusHint :state="cdkState" :checking="cdkChecking" @retry="refreshCdk" />
      </template>
    </ProgramUpdateSettings>
  </a-form>
</template>

<script setup lang="ts">
import { computed, onScopeDispose, reactive, ref, watch } from 'vue'
import {
  FieldLabelWithHint,
  MirrorCdkStatusHint,
  PathPickerField,
  ProgramUpdateSettings,
  ScriptHardTimeoutField,
  ScriptRunLimitField,
  SectionCard,
  UpdatePackageMode,
} from '@auto-mas/ui'
import { GameBindingBlock } from '@auto-mas/blocks'
import { usePanel, type PluginPanelContext, type PluginPanelValue } from '@auto-mas/host'
import { panelRequest } from '../shared/panelRequest'
import { useI18n } from '../shared/i18n'
import { providePanelContext } from '../shared/panelContext'

const props = defineProps<{ panel: PluginPanelContext }>()

const panel = usePanel(props.panel)
providePanelContext(panel)
const { t } = useI18n()
const pending = ref(0)
const disabled = computed(() => panel.locked.value || panel.busy.value || pending.value > 0)

const formData = reactive({
  Info: {
    Name: '新 MAA 托管',
    Path: '',
  },
  Run: {
    HardTimeLimit: 120,
    TaskTransitionMethod: 'ExitEmulator',
    ProxyTimesLimit: 0,
    AnnihilationTimeLimit: 40,
    RoutineTimeLimit: 10,
    RunTimesLimit: 3,
    IfCheckGameUpdate: false,
    IfAutoInstallGameApk: false,
    GameUpdateTimeLimit: 60,
  },
  Update: {
    TakeoverEnabled: false,
    Channel: 'stable' as 'stable' | 'beta',
    PackageMode: 'full' as 'full' | 'incremental',
    MirrorChyanCDK: '',
  },
})

watch(
  [panel.values, panel.configRevision],
  ([latest]) => {
    const info = latest.Info ?? {}
    const run = latest.Run ?? {}
    const upd = latest.Update ?? {}
    formData.Info.Name = String(info.Name ?? '')
    formData.Info.Path = info.Path == null ? '' : String(info.Path)
    formData.Run.HardTimeLimit = Number(run.HardTimeLimit ?? 120)
    formData.Run.TaskTransitionMethod = String(run.TaskTransitionMethod ?? 'ExitEmulator')
    formData.Run.ProxyTimesLimit = Number(run.ProxyTimesLimit ?? 0)
    formData.Run.AnnihilationTimeLimit = Number(run.AnnihilationTimeLimit ?? 40)
    formData.Run.RoutineTimeLimit = Number(run.RoutineTimeLimit ?? 10)
    formData.Run.RunTimesLimit = Number(run.RunTimesLimit ?? 3)
    formData.Run.IfCheckGameUpdate = Boolean(run.IfCheckGameUpdate)
    formData.Run.IfAutoInstallGameApk = Boolean(run.IfAutoInstallGameApk)
    formData.Run.GameUpdateTimeLimit = Number(run.GameUpdateTimeLimit ?? 60)
    formData.Update.TakeoverEnabled = Boolean(upd.TakeoverEnabled)
    formData.Update.Channel = (upd.Channel === 'beta' ? 'beta' : 'stable')
    formData.Update.PackageMode = (upd.PackageMode === 'incremental' ? 'incremental' : 'full')
    formData.Update.MirrorChyanCDK = String(upd.MirrorChyanCDK ?? '')
  },
  { immediate: true, deep: true }
)

const saveField = async (group: string, field: string, value: PluginPanelValue) => {
  pending.value++
  try {
    const result = await panel.saveConfig([{ group, field, value }])
    if (!result.ok) throw new Error(result.message || '保存失败')
  } catch (error) {
    panel.notify('error', error instanceof Error ? error.message : String(error))
  } finally {
    pending.value--
  }
}

const selectMaaPath = async () => {
  const picked = await panel.pickPath({
    mode: 'folder',
    defaultPath: formData.Info.Path || undefined,
  })
  if (picked.path) {
    formData.Info.Path = picked.path
    saveField('Info', 'Path', picked.path)
  }
}

// ── Mirror 酱 CDK 状态校验 ──
type CdkState = { status: string; expiredTime?: number | null; usingGlobalCdk?: boolean }
const cdkChecking = ref(false)
const cdkState = ref<CdkState | null>(null)
let cdkSeq = 0

const invalidateCdk = () => {
  cdkSeq += 1
  cdkChecking.value = false
  cdkState.value = null
}

const refreshCdk = async () => {
  if (disabled.value || !formData.Update.TakeoverEnabled || cdkChecking.value) return
  const seq = ++cdkSeq
  cdkChecking.value = true
  try {
    const res = await panelRequest<{ data: CdkState }>(panel, 'POST', '/mirror-cdk', {
      type: 'MAA',
      cdk: formData.Update.MirrorChyanCDK ?? '',
    })
    if (seq === cdkSeq) cdkState.value = res.data ?? null
  } catch {
    if (seq === cdkSeq) cdkState.value = { status: 'error' }
  } finally {
    if (seq === cdkSeq) cdkChecking.value = false
  }
}

watch(() => formData.Update.MirrorChyanCDK, invalidateCdk)
watch(
  () => [disabled.value, formData.Update.TakeoverEnabled],
  () => {
    invalidateCdk()
    void refreshCdk()
  },
  { immediate: true }
)
onScopeDispose(invalidateCdk)

const handleUpdateEnabled = (enabled: boolean) => {
  formData.Update.TakeoverEnabled = enabled
  saveField('Update', 'TakeoverEnabled', enabled)
}

const handleUpdateChannel = (channel: 'stable' | 'beta') => {
  formData.Update.Channel = channel
  saveField('Update', 'Channel', channel)
}

const handleSaveCdk = () => {
  saveField('Update', 'MirrorChyanCDK', formData.Update.MirrorChyanCDK ?? '')
  void refreshCdk()
}
</script>

<style scoped>
.maa-script-page {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.notice-alert {
  border-radius: 8px;
}

.notice-content p {
  margin: 0;
  line-height: 1.6;
}

.notice-content p + p {
  margin-top: 4px;
}
</style>
