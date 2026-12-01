import { computed, onScopeDispose, ref, shallowReactive, type ComputedRef } from 'vue'
import locale from '../../src/maa_adapter/i18n/zh_CN.json'

export type Value = string | number | boolean | null
export type Fields = Record<string, Value>
export type Config = Record<string, Fields>
export type Option = { label: string; value: string }
export type Change = { group: string; field: string; value: Value }
export type Target = {
  kind: 'script' | 'setup' | 'user' | 'plan' | 'settings' | 'notification' | 'tools'
  scriptId: string | null
  userId: string | null
  planId: string | null
  configUid: string
}
type Method = 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH'
type Reply<T> = {
  ok: boolean
  status: number
  data: T & { code?: number; message?: string; detail?: string }
}

export interface HostPluginPanelContext {
  readonly target: Target
  readonly surface: Target['kind']
  readonly locale: ComputedRef<string>
  readonly locked: ComputedRef<boolean>
  readonly busy: ComputedRef<boolean>
  readonly values: ComputedRef<Config>
  readonly fieldErrors: ComputedRef<Record<string, string>>
  readonly configRevision: ComputedRef<number>
  t: (key: string, params?: Record<string, unknown>) => string
  request: (method: string, path: string, body?: unknown) => Promise<Reply<unknown>>
  saveConfig: (
    changes: Change[],
    phase?: 'draft' | 'commit'
  ) => Promise<{ ok: boolean; code?: string; message?: string }>
  runAction: (
    group: string,
    field: string,
    value?: unknown
  ) => Promise<'success' | 'cancelled' | 'error'>
  pickPath: (options: {
    mode: 'file' | 'folder'
    title?: string
    defaultPath?: string
    filters?: Array<{ name: string; extensions: string[] }>
  }) => Promise<{ cancelled?: boolean; path?: string | null; ok?: boolean; code?: string }>
  confirm: (options: {
    title?: string
    message: string
    confirmText?: string
    cancelText?: string
    danger?: boolean
  }) => Promise<{ confirmed: boolean }>
  notify: (severity: 'info' | 'success' | 'warning' | 'error', message: string) => void
  onConfigReloaded: (listener: (revision: number) => void) => () => void
}

const prefix = 'plugins.maa_adapter.'

export function usePanel(host: HostPluginPanelContext) {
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
    if (translated && translated !== full) return translated
    const fallback = (locale as Record<string, string>)[prefix + full] ?? key
    return fallback.replace(/\{(\w+)\}/g, (token, name) => String(params[name] ?? token))
  }

  function report(cause: unknown) {
    const message = cause instanceof Error ? cause.message : String(cause)
    error.value = message
    host.notify('error', message)
  }

  async function request<T>(method: Method, path: string, body?: unknown): Promise<T> {
    const { ok, status, data } = (await host.request(method, path, body)) as Reply<T>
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
