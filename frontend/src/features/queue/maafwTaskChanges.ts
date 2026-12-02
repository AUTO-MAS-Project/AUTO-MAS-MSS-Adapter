import type { MaaFWOptionInfo, MaaFWTaskOptionValue } from '../../shared/types'
import { MAAFW_DUPLICATE_TASK_SEPARATOR } from './maafwTaskInstance'

/** 对不上的实例 id → 原任务名：副本去掉 `__MAS_DUP__` 后缀 */
export const maafwMissingTaskName = (taskId: string) => {
  const separatorIndex = taskId.lastIndexOf(MAAFW_DUPLICATE_TASK_SEPARATOR)
  return separatorIndex > 0 ? taskId.slice(0, separatorIndex) : taskId
}

export function describeMaaFWMissingTaskSettings(
  values: Record<string, MaaFWTaskOptionValue>,
  options: readonly MaaFWOptionInfo[]
) {
  const byName = new Map(options.map(option => [option.name, option]))
  const order = new Map(options.map((option, index) => [option.name, index]))
  return Object.entries(values)
    .sort(([a], [b]) => (order.get(a) ?? Infinity) - (order.get(b) ?? Infinity))
    .map(([key, value]) => {
      const option = byName.get(key)
      const label = option?.label || key
      const caseLabel = (name: string) => option?.cases.find(item => item.name === name)?.label || name
      if (Array.isArray(value)) {
        return { key, label, value: value.map(item => maskSecret(caseLabel(item))).join(', ') }
      }
      if (value && typeof value === 'object') {
        const text = Object.entries(value).map(([field, raw]) => {
          const input = option?.inputs.find(item => item.name === field)
          const display = input?.password ? '******' : maskSecret(raw)
          return option?.inputs.length === 1 ? display : `${input?.label || field}: ${display}`
        }).join(', ')
        return { key, label, value: text }
      }
      return { key, label, value: maskSecret(caseLabel(String(value ?? ''))) }
    })
}

const maskSecret = (value: unknown) => {
  const text = String(value ?? '')
  return text.startsWith('mas-dpapi:') ? '******' : text
}
