import { computed, onScopeDispose, ref, shallowReactive } from 'vue'
import type {
  PluginPanelChange,
  PluginPanelConfig,
  PluginPanelContext,
  PluginPanelFields,
  PluginPanelRequestResult,
  PluginPanelValue,
} from '@auto-mas/host'

export type Value = PluginPanelValue
export type Fields = PluginPanelFields
export type Config = PluginPanelConfig
export type Option = { label: string; value: string }
export type Change = PluginPanelChange
export type HostPluginPanelContext = PluginPanelContext
type Method = 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH'

export function usePanel(host: PluginPanelContext) {
  const error = ref('')
  const saving = ref(false)
  const changes = shallowReactive(new Map<string, Change>())
  let submitted = Promise.resolve()

  const localeCode = computed(() => host.locale.value)
  const target = computed(() => host.target)
  const fieldErrors = computed(() => host.fieldErrors.value)
  const disabled = computed(() => host.locked.value || host.busy.value || saving.value)

  const config = computed<Config>(() => {
    const base = host.values.value ?? {}
    if (!changes.size) return base
    const merged: Config = { ...base }
    for (const { group, field, value } of changes.values()) {
      merged[group] = { ...merged[group], [field]: value }
    }
    return merged
  })

  const offReload = host.onConfigReloaded(() => {
    const latest = host.values.value ?? {}
    for (const [key, { group, field, value }] of changes) {
      if (latest[group]?.[field] !== value) changes.delete(key)
    }
  })
  onScopeDispose(offReload)

  function t(key: string, params: Record<string, string | number> = {}) {
    void localeCode.value
    const full = `panel.editor.${key}`
    const translated = host.t(full, Object.keys(params).length ? params : undefined)
    return translated && translated !== full ? translated : key
  }

  function report(cause: unknown) {
    const msg = cause instanceof Error ? cause.message : String(cause)
    error.value = msg
    host.notify('error', msg)
  }

  async function request<T>(method: Method, path: string, body?: unknown): Promise<T> {
    const { ok, status, data } = (await host.request<T>(
      method,
      path,
      body
    )) as PluginPanelRequestResult<T>
    if (!ok || (data?.code !== undefined && data.code !== 200)) {
      throw new Error(data?.message || data?.detail || `HTTP ${status}`)
    }
    return data
  }

  async function update(group: string, fields: Fields) {
    const currentGroup = config.value[group] ?? {}
    const batch = Object.entries(fields)
      .map(([field, value]) => ({ group, field, value }))
      .filter(({ field, value }) => currentGroup[field] !== value)
    if (!batch.length) return
    for (const change of batch) {
      changes.set(`${group}.${change.field}`, change)
    }
    submitted = submitted
      .then(async () => {
        const result = await host.saveConfig(batch, 'draft')
        if (!result.ok) throw new Error(result.message || '保存失败')
      })
      .catch(report)
    await submitted
  }

  async function save(keys = [...changes.keys()]) {
    error.value = ''
    saving.value = true
    try {
      await submitted
      const batch = keys.flatMap(key => {
        const change = changes.get(key)
        return change ? [change] : []
      })
      const result = await host.saveConfig(batch, 'commit')
      if (!result.ok) throw new Error(result.message || '保存失败')
      for (const key of keys) changes.delete(key)
      return true
    } catch (cause) {
      report(cause)
      return false
    } finally {
      saving.value = false
    }
  }

  async function commit(group: string, fields: Fields) {
    await update(group, fields)
    return save(Object.keys(fields).map(field => `${group}.${field}`))
  }

  return {
    host,
    config,
    locale: localeCode,
    target,
    error,
    fieldErrors,
    disabled,
    saving,
    changes,
    t,
    report,
    request,
    update,
    save,
    commit,
    runAction: host.runAction,
    pickPath: host.pickPath,
    confirm: host.confirm,
    notify: host.notify,
  }
}

export type Editor = ReturnType<typeof usePanel>
