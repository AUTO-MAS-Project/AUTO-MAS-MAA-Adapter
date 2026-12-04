import { computed, onMounted, ref, watch, type ComputedRef } from 'vue'
import type { PluginPanelContext } from '@auto-mas/host'
import { panelRequest } from '../../shared/panelRequest'
import type { SelectOption as Option } from '../../shared/types'
import { useI18n } from '../../shared/i18n'
import type { ActivityItem, SelectOption } from '../../shared/types'
import { summarizeFight } from '../pipeline/taskSummaries'

export function useStageState(options: {
  panel: PluginPanelContext
  scriptId: ComputedRef<string>
  userId: ComputedRef<string>
  formData: any
}) {
  const { panel, scriptId, userId, formData } = options
  const { t } = useI18n()

  const stageOptions = ref<SelectOption[]>([])
  const activityStages = ref<ActivityItem[]>([])
  const activityTemplate = ref<('material' | 'orundum')[]>([])
  const activityStageLoading = ref(false)
  const activityStageError = ref('')

  const appendCustomStage = (code: string) => {
    const trimmed = code.trim()
    if (!trimmed || trimmed === '-') return
    if (!stageOptions.value.some(opt => opt.value === trimmed)) {
      stageOptions.value = [...stageOptions.value, { label: trimmed, value: trimmed }]
    }
  }

  const loadStageOptions = async () => {
    const server = String(formData.Info.Server || 'Official')
    try {
      const res = await panelRequest<{ data: SelectOption[] }>(panel, 'POST', '/stages/options', {
        type: 'User',
        server,
      })
      stageOptions.value = res.data ?? []
      for (const field of ['Stage', 'Stage_1', 'Stage_2', 'Stage_3'] as const) {
        appendCustomStage(String(formData.Stage[field] ?? ''))
      }
    } catch {
      // 忽略首次离线失败，保留当前值
    }
  }

  const loadActivityStages = async (refresh = false) => {
    const server = String(formData.Info.Server || 'Official')
    activityStageLoading.value = true
    activityStageError.value = ''
    try {
      const res = await panelRequest<{
        data: Record<
          string,
          { Activity?: ActivityItem[]; ActivityTemplate?: ('material' | 'orundum')[] }
        >
      }>(panel, 'POST', `/stages/overview?refresh=${refresh}`)
      const ov = res.data?.[server]
      activityStages.value = ov?.Activity ?? []
      activityTemplate.value = ov?.ActivityTemplate ?? []
    } catch (e) {
      activityStageError.value = e instanceof Error ? e.message : String(e)
    } finally {
      activityStageLoading.value = false
    }
  }

  const stageModeOptions = ref<SelectOption[]>([{ label: t('core.edit.fixed'), value: 'Fixed' }])
  const planStatus = ref<'idle' | 'loading' | 'ready' | 'error'>('idle')
  const planDayFields = ref<Record<string, any> | null>(null)
  const isPlanMode = computed(() =>
    Boolean(formData.Stage.StageMode && formData.Stage.StageMode !== 'Fixed')
  )

  const loadPlanOptions = async () => {
    if (!scriptId.value || !userId.value) return
    try {
      const res = await panelRequest<{ plans?: Option[] }>(
        panel,
        'GET',
        `/editor/user/${scriptId.value}/${userId.value}`
      )
      stageModeOptions.value = [
        { label: t('core.edit.fixed'), value: 'Fixed' },
        ...(res.plans ?? []),
      ]
    } catch {
      // 保留 Fixed 兜底
    }
  }

  const displayStageModeOptions = computed(() => {
    const mode = String(formData.Stage.StageMode ?? 'Fixed')
    if (!mode || mode === 'Fixed' || stageModeOptions.value.some(opt => opt.value === mode)) {
      return stageModeOptions.value
    }
    const label = t(
      planStatus.value === 'error'
        ? 'core.edit.couldNotLoadPlan'
        : planStatus.value === 'ready'
          ? 'core.edit.fromPlan'
          : 'core.edit.loadingConfiguration'
    )
    return [...stageModeOptions.value, { label, value: mode, disabled: true }]
  })

  const displayMedicineNumb = computed(() =>
    isPlanMode.value && planDayFields.value?.MedicineNumb !== undefined
      ? Number(planDayFields.value.MedicineNumb)
      : Number(formData.Stage.MedicineNumb ?? 0)
  )
  const displaySeriesNumb = computed(() =>
    isPlanMode.value && planDayFields.value?.SeriesNumb !== undefined
      ? String(planDayFields.value.SeriesNumb)
      : String(formData.Stage.SeriesNumb ?? '0')
  )
  const displayStage = computed(() =>
    isPlanMode.value && planDayFields.value?.Stage !== undefined
      ? String(planDayFields.value.Stage)
      : String(formData.Stage.Stage ?? '-')
  )
  const displayStage1 = computed(() =>
    isPlanMode.value && planDayFields.value?.Stage_1 !== undefined
      ? String(planDayFields.value.Stage_1)
      : String(formData.Stage.Stage_1 ?? '')
  )
  const displayStage2 = computed(() =>
    isPlanMode.value && planDayFields.value?.Stage_2 !== undefined
      ? String(planDayFields.value.Stage_2)
      : String(formData.Stage.Stage_2 ?? '')
  )
  const displayStage3 = computed(() =>
    isPlanMode.value && planDayFields.value?.Stage_3 !== undefined
      ? String(planDayFields.value.Stage_3)
      : String(formData.Stage.Stage_3 ?? '')
  )
  const planTooltip = computed(() => (isPlanMode.value ? t('core.edit.fromPlan') : ''))
  const fightSummary = computed(() =>
    isPlanMode.value && (!planDayFields.value || planStatus.value !== 'ready')
      ? ''
      : summarizeFight({
          enabled: Boolean(formData.Task.IfFight),
          planLabel: isPlanMode.value
            ? displayStageModeOptions.value.find(opt => opt.value === formData.Stage.StageMode)
                ?.label || ''
            : '',
          stage: displayStage.value,
          series: displaySeriesNumb.value,
          medicine: displayMedicineNumb.value,
        })
  )

  watch(
    () => formData.Info.Server,
    () => {
      void loadStageOptions()
      void loadActivityStages(false)
    }
  )
  watch(
    [
      () => String(formData.Stage.StageMode ?? 'Fixed'),
      () => String(formData.Info.Server || 'Official'),
    ],
    async ([mode, server], _previous, onCleanup) => {
      let active = true
      onCleanup(() => {
        active = false
      })

      planDayFields.value = null
      if (!mode || mode === 'Fixed') {
        planStatus.value = 'idle'
        return
      }

      planStatus.value = 'loading'
      try {
        const fields = await panelRequest<Record<string, any>>(
          panel,
          'GET',
          `/editor/plan/${encodeURIComponent(mode)}/active?server=${encodeURIComponent(server)}`
        )
        if (!active) return
        planDayFields.value = fields
        planStatus.value = 'ready'
      } catch {
        if (active) planStatus.value = 'error'
      }
    },
    { immediate: true, flush: 'sync' }
  )
  onMounted(() => {
    void Promise.all([loadStageOptions(), loadActivityStages(false), loadPlanOptions()])
  })

  return {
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
    displayStage,
    displayStage1,
    displayStage2,
    displayStage3,
    planTooltip,
    fightSummary,
  }
}
