import { shallowRef, watch } from 'vue'
import type { PluginPanelContext } from '@auto-mas/host'
import { panelRequest } from '../../shared/panelRequest'
import type { SelectOption as Option } from '../../shared/types'

export const weekdays = [
  'Monday',
  'Tuesday',
  'Wednesday',
  'Thursday',
  'Friday',
  'Saturday',
  'Sunday',
]
export const stageCodes = ['Stage', 'Stage_1', 'Stage_2', 'Stage_3']

export function labelWeekday(day: string, locale: string) {
  const date = new Date(Date.UTC(2026, 0, 5 + weekdays.indexOf(day)))
  return new Intl.DateTimeFormat(locale, { weekday: 'long', timeZone: 'UTC' }).format(date)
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
