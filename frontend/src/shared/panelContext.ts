import { inject, provide, type InjectionKey } from 'vue'
import type { HostPluginPanelContext } from './bridge'

const PANEL_KEY: InjectionKey<HostPluginPanelContext> = Symbol('maa-panel-context')

export function providePanelContext(panel: HostPluginPanelContext) {
  provide(PANEL_KEY, panel)
}

export function usePanelContext(): HostPluginPanelContext {
  const panel = inject(PANEL_KEY)
  if (!panel) throw new Error('usePanelContext must be called within a MAA panel page')
  return panel
}
