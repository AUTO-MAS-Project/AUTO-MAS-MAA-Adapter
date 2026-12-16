import { computed, reactive, ref, watch } from 'vue'
import type { PluginPanelChange, PluginPanelContext, PluginPanelValue } from '@auto-mas/host'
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

  async function edit(changes: PluginPanelChange[]) {
    if (!panel.editPhase) pending.value++
    try {
      const result = await panel.saveConfig(changes, panel.editPhase)
      if (!result.ok) throw new Error(result.message || '保存失败')
    } catch (error) {
      // 宿主拒绝过期写入时，让库存编辑器重新读取当前列表。
      for (const { group, field } of changes) {
        formData[group][field] = panel.values.value[group]?.[field]
      }
      panel.notify('error', error instanceof Error ? error.message : String(error))
    } finally {
      if (!panel.editPhase) pending.value--
    }
  }

  async function handleFieldSave(key: string, value: PluginPanelValue) {
    const [group, field] = key.split('.')
    if (group && field) await edit([{ group, field, value }])
  }

  function changeBinding(account: string, uid: string) {
    return edit([
      { group: 'task', field: 'cultivate_skland_account', value: account },
      { group: 'task', field: 'cultivate_skland_uid', value: uid },
    ])
  }

  return { scriptId, userId, formData, loading, handleFieldSave, changeBinding }
}

export function createScriptHooksPanel(panel: PluginPanelContext): PluginPanelContext {
  if (!panel.editPhase) return panel
  return {
    ...panel,
    async saveConfig(changes, phase) {
      const [toggle] = changes
      if (toggle?.field !== 'if_script_before_task' && toggle?.field !== 'if_script_after_task')
        return panel.saveConfig(changes, phase)

      // 路径权限由已保存的开关决定。关闭前把尚可写的路径与开关一起提交。
      const info = panel.values.value.info
      const previous = info[toggle.field]
      const path = toggle.field.slice('if_'.length)
      const pathValue = info[path]
      const patch = toggle.value
        ? changes
        : [...changes, { group: 'info', field: path, value: pathValue }]
      const result = await panel.saveConfig(patch, 'commit')
      if (!result.ok) {
        const current = panel.values.value.info
        // 开启失败要撤回；关闭失败则保留关闭意图，避免下次保存只替换仍启用的脚本路径。
        if (toggle.value && result.code !== 'stale_config' && current?.[toggle.field] === true) {
          await panel.saveConfig([{ ...toggle, value: previous }], 'draft')
        } else if (!toggle.value && current?.[toggle.field] === true && current[path] === pathValue) {
          // 等待回读时被拒绝还没写入草稿。若路径已由后台替换，则不重放旧操作。
          await panel.saveConfig([toggle], 'draft')
        }
        panel.notify('error', result.message || '保存失败')
      }
      return result
    },
  }
}
