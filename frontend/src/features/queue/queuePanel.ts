import type { PluginPanelContext } from '@auto-mas/host'
import { inject, provide, type ComputedRef, type InjectionKey } from 'vue'
import { queueImageUrl } from './queueImageUrl'

export const queuePanelKey: InjectionKey<PluginPanelContext> = Symbol('MaaFW queue panel')

const queueAssetsKey: InjectionKey<{
  projectPath: ComputedRef<string>
  assetUrl: (path?: string | null) => string
}> = Symbol('MaaFW queue assets')

export function provideMaaFWAssets(projectPath: ComputedRef<string>) {
  const assetUrl = (path?: string | null) => queueImageUrl(path, projectPath.value)
  provide(queueAssetsKey, { projectPath, assetUrl })
  return assetUrl
}

export function useQueuePanel() {
  const panel = inject(queuePanelKey)
  if (!panel) throw new Error('Missing MaaFW queue panel')
  return panel
}

export function useMaaFWAssets() {
  const assets = inject(queueAssetsKey)
  if (!assets) throw new Error('Missing MaaFW queue assets')
  return { panel: useQueuePanel(), ...assets }
}
