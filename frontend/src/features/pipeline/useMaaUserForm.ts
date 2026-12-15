import { computed, reactive, watch } from 'vue'
import type { PluginPanelContext, PluginPanelValue } from '@auto-mas/host'
import { getDefaultMAAUserData } from './userDefaults'

export function useMaaUserForm(panel: PluginPanelContext) {
  // 单字段写入由宿主排队，保存中仅保护对应字段的本地显示值。
  const pending = new Map<string, { group: string; field: string; value: PluginPanelValue }>()
  const loading = computed(() => panel.locked.value || panel.busy.value)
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
      for (const [group, initial] of Object.entries(defaults)) {
        const fields = { ...initial, ...latest[group] } as Record<string, unknown>
        for (const edit of pending.values()) {
          if (edit.group === group) fields[edit.field] = edit.value
        }
        Object.assign(formData[group], fields)
      }
      formData.userName = String(formData.info.name ?? '')
      formData.userId = String(formData.info.id ?? '')
    },
    { immediate: true, deep: true }
  )

  const handleFieldSave = async (key: string, value: PluginPanelValue) => {
    const dot = key.indexOf('.')
    if (dot === -1) return
    const group = key.slice(0, dot)
    const field = key.slice(dot + 1)
    if (formData[group]) formData[group][field] = value
    const edit = { group, field, value }
    pending.set(key, edit)
    try {
      const result = await panel.saveConfig([edit])
      if (!result.ok) throw new Error(result.message || '保存失败')
      const saved = panel.values.value[group]
      if (pending.get(key) === edit && saved && Object.hasOwn(saved, field))
        formData[group][field] = saved[field]
    } catch (error) {
      panel.notify('error', error instanceof Error ? error.message : String(error))
    } finally {
      if (pending.get(key) === edit) pending.delete(key)
    }
  }

  return { scriptId, userId, formData, loading, handleFieldSave }
}
