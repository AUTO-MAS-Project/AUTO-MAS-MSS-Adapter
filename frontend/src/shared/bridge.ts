import { computed, ref } from 'vue'
import type {
  PluginPanelChange,
  PluginPanelConfig,
  PluginPanelContext,
  PluginPanelRequestResult,
  PluginPanelTarget,
  PluginPanelValue,
} from '@auto-mas/host'

export type Value = PluginPanelValue
export type ConfigValue = Value | ConfigValue[] | { [key: string]: ConfigValue }
export type Config = Record<string, Record<string, ConfigValue>>
export type Target = PluginPanelTarget
export type Change = { group: string; field: string; value: ConfigValue }
export type Reply<T> = PluginPanelRequestResult<T>
export type Method = 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH'
export type HostPluginPanelContext = PluginPanelContext

export function usePanel(host: HostPluginPanelContext) {
  const working = ref(false)
  const error = ref('')
  const status = ref('')

  const config = computed<Config>(() => host.values.value ?? {})
  const localeCode = computed(() => host.locale.value)
  const target = computed(() => host.target)
  const disabled = computed(() => host.locked.value || host.busy.value || working.value)

  function t(key: string, params: Record<string, string | number> = {}) {
    // 依赖 localeCode 保证语言切换时响应式刷新
    void localeCode.value
    const full = 'panel.' + key
    const translated = host.t(full, Object.keys(params).length ? params : undefined)
    return translated && translated !== full ? translated : key
  }

  function report(cause: unknown) {
    const message = cause instanceof Error ? cause.message : String(cause)
    error.value = message
    host.notify('error', message)
  }

  function announce(messageKeyOrText: string, severity: 'success' | 'info' = 'success') {
    status.value = messageKeyOrText
    host.notify(severity, t(messageKeyOrText))
  }

  async function run(operation: () => Promise<void>) {
    if (working.value) return
    working.value = true
    error.value = ''
    try {
      await operation()
    } catch (cause) {
      report(cause)
    } finally {
      working.value = false
    }
  }

  async function request<T>(method: Method, suffix = '', body?: unknown): Promise<T> {
    const { kind, planId, scriptId, userId } = host.target
    const path =
      kind === 'plan'
        ? `plan/${planId}`
        : userId
          ? `user/${scriptId}/${userId}`
          : `script/${scriptId}`
    const { ok, status: httpStatus, data } = await host.request<T>(
      method,
      `/editor/${path}${suffix}`,
      body
    )
    if (!ok || (data?.code !== undefined && data.code !== 200)) {
      const message = data?.message || data?.detail
      throw new Error(typeof message === 'string' ? message : `HTTP ${httpStatus}`)
    }
    return data
  }

  async function save(changes: Change[]) {
    const result = await host.saveConfig(changes as PluginPanelChange[], 'commit')
    if (!result.ok) throw new Error(result.message || '保存失败')
  }

  function saveField(group: string, field: string, value: ConfigValue) {
    return save([{ group, field, value }])
  }

  function value(group: string, field: string) {
    return config.value[group]?.[field]
  }

  function fieldError(group: string, field: string) {
    return host.fieldErrors.value[`${group}.${field}`]
  }

  async function pickPath(mode: 'file' | 'folder', defaultPath?: string) {
    const reply = await host.pickPath({ mode, defaultPath })
    return reply.path ?? null
  }

  async function confirm(message: string, danger = false) {
    return (await host.confirm({ message, danger })).confirmed
  }

  return {
    host,
    config,
    locale: localeCode,
    target,
    disabled,
    working,
    error,
    status,
    t,
    report,
    announce,
    request,
    save,
    saveField,
    value,
    fieldError,
    pickPath,
    confirm,
    run,
  }
}

export type Panel = ReturnType<typeof usePanel>
