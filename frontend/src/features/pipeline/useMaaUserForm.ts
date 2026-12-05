import { computed, reactive, ref, watch } from 'vue'
import type { PluginPanelContext, PluginPanelValue } from '@auto-mas/host'
import { getDefaultMAAUserData } from './userDefaults'

export function useMaaUserForm(panel: PluginPanelContext) {
  const pending = ref(0)
  const loading = computed(() => panel.locked.value || panel.busy.value || pending.value > 0)
  const scriptId = computed(() => panel.target.scriptId ?? '')
  const userId = computed(() => panel.target.userId ?? '')

  const defaults = getDefaultMAAUserData()
  const formData = reactive<any>({
    userName: '',
    userId: '',
    Info: { ...defaults.Info },
    Task: { ...defaults.Task },
    Stage: { ...defaults.Stage },
    Notify: { ...defaults.Notify },
    Data: { ...defaults.Data },
  })

  watch(
    [panel.values, panel.configRevision],
    ([latest]) => {
      const info = { ...defaults.Info, ...(latest.Info ?? {}) }
      const task = { ...defaults.Task, ...(latest.Task ?? {}) }
      const stage = { ...defaults.Stage, ...(latest.Stage ?? {}) }
      const notify = { ...defaults.Notify, ...(latest.Notify ?? {}) }
      const data = { ...defaults.Data, ...(latest.Data ?? {}) }
      formData.userName = String(info.Name ?? '')
      formData.userId = String(info.Id ?? '')
      Object.assign(formData.Info, info)
      Object.assign(formData.Task, task)
      Object.assign(formData.Stage, stage)
      Object.assign(formData.Notify, notify)
      Object.assign(formData.Data, data)
    },
    { immediate: true, deep: true }
  )

  const handleFieldSave = async (key: string, value: PluginPanelValue) => {
    const dot = key.indexOf('.')
    if (dot === -1) return
    const group = key.slice(0, dot)
    const field = key.slice(dot + 1)
    const previousValue =
      group === 'Stage' && (field === 'StageMode' || field === 'SeriesNumb')
        ? panel.values.value.Stage?.[field]
        : undefined
    if (formData[group]) formData[group][field] = value
    pending.value++
    try {
      const result = await panel.saveConfig([{ group, field, value }])
      if (!result.ok) throw new Error(result.message || '保存失败')
    } catch (error) {
      if (previousValue !== undefined) {
        // 账号配置未保存时，撤回面板草稿中的倍率或计划选择。
        formData[group][field] = previousValue
        await panel.saveConfig([{ group, field, value: previousValue }], 'draft')
      }
      panel.notify('error', error instanceof Error ? error.message : String(error))
    } finally {
      pending.value--
    }
  }

  return { scriptId, userId, formData, loading, handleFieldSave }
}
