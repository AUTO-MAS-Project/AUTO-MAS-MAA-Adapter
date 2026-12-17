import { shallowRef, watch } from 'vue'
import type { PluginPanelContext } from '@auto-mas/host'
import { panelRequest } from '../../shared/panelRequest'
import type { SelectOption as Option } from '../../shared/types'

export const weekdays = [
  'monday',
  'tuesday',
  'wednesday',
  'thursday',
  'friday',
  'saturday',
  'sunday',
]
export const stageCodes = ['stage', 'stage_1', 'stage_2', 'stage_3']

// shortcut: 沿用当前区服资源上限，等 MAA 提供倍率查询接口后读取上游数据。
export const maxSeriesForServer = (server: string) =>
  server === 'Official' || server === 'Bilibili' ? 10 : 6

export function seriesOptions(max: number, auto: string, unchanged: string) {
  return [
    { label: auto, value: '0' },
    ...Array.from({ length: max }, (_, index) => {
      const value = String(max - index)
      return { label: value, value }
    }),
    { label: unchanged, value: '-1' },
  ]
}

export function labelWeekday(day: string, locale: string) {
  const date = new Date(Date.UTC(2026, 0, 5 + weekdays.indexOf(day)))
  return new Intl.DateTimeFormat(locale.replace('_', '-'), {
    weekday: 'long',
    timeZone: 'UTC',
  }).format(date)
}

export function useStageOptions(
  panel: PluginPanelContext,
  stageType: () => string,
  server: () => string,
  report: (cause: unknown) => void
) {
  const options = shallowRef<Option[]>([])
  const cache = new Map<string, Option[]>()
  watch(
    [stageType, server],
    async ([type, region], _, onCleanup) => {
      let current = true
      onCleanup(() => {
        current = false
      })
      const key = `${type}/${region}`
      options.value = cache.get(key) ?? []
      if (!region || cache.has(key)) return
      try {
        const response = await panelRequest<{ data: Option[] }>(panel, 'POST', '/stages/options', {
          type,
          server: region,
        })
        cache.set(key, response.data)
        if (current) options.value = response.data
      } catch (error) {
        if (current) report(error)
      }
    },
    { immediate: true }
  )
  return options
}
