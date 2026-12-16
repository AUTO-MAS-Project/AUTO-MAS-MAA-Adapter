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
    info: { ...defaults.info },
    task: { ...defaults.task },
    stage: { ...defaults.stage },
    notify: { ...defaults.notify },
    data: { ...defaults.data },
  })

  watch(
    [panel.values, panel.configRevision],
    ([latest]) => {
      const info = { ...defaults.info, ...(latest.info ?? {}) }
      const task = { ...defaults.task, ...(latest.task ?? {}) }
      const stage = { ...defaults.stage, ...(latest.stage ?? {}) }
      const notify = { ...defaults.notify, ...(latest.notify ?? {}) }
      const data = { ...defaults.data, ...(latest.data ?? {}) }
      formData.userName = String(info.name ?? '')
      formData.userId = String(info.id ?? '')
      Object.assign(formData.info, info)
      Object.assign(formData.task, task)
      Object.assign(formData.stage, stage)
      Object.assign(formData.notify, notify)
      Object.assign(formData.data, data)
    },
    { immediate: true, deep: true }
  )

  const handleFieldSave = async (key: string, value: PluginPanelValue) => {
    const dot = key.indexOf('.')
    if (dot === -1) return
    const group = key.slice(0, dot)
    const field = key.slice(dot + 1)
    if (formData[group]) formData[group][field] = value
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

  return { scriptId, userId, formData, loading, handleFieldSave }
}
