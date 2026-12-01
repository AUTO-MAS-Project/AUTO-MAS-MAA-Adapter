import { computed, reactive, watch } from 'vue'
import { usePanel, type HostPluginPanelContext, type Value } from '../../shared/bridge'
import { getDefaultMAAUserData } from './userDefaults'

export function useMaaUserForm(hostPanel: HostPluginPanelContext) {
  const editor = usePanel(hostPanel)
  const { config, target, disabled, commit } = editor

  const scriptId = computed(() => target.value.scriptId ?? '')
  const userId = computed(() => target.value.userId ?? '')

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
    config,
    latest => {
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

  const handleFieldSave = async (key: string, value: any) => {
    const dot = key.indexOf('.')
    if (dot === -1) return
    const group = key.slice(0, dot)
    const field = key.slice(dot + 1)
    if (formData[group]) formData[group][field] = value
    await commit(group, { [field]: value as Value })
  }

  return { editor, scriptId, userId, formData, loading: disabled, handleFieldSave }
}
