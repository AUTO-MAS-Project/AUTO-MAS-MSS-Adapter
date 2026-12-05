import type { PluginPanelContext } from '@auto-mas/host'
import { panelTranslator } from '../../shared/translatePanel'
import { requestEditor } from '../../shared/requestEditor'
import { computed, ref, type Ref } from 'vue'
import type { MaaFWInterfacePreviewData, MaaFWTaskInfo, MaaFWTaskSnapshot } from '../../shared/types'
import {
  buildProjectPresetAppliedSnapshot,
  isPresetAvailableForController,
  selectPresetTemplateQueue,
} from './maafwPresetQueue'
import {
  buildMaaFWQueueReplacement,
  describeMaaFWQueueSource,
  maafwPasswordFields,
  type MaaFWQueueSource,
} from './maafwQueueSource'
import {
  addMaaFWQueueTemplate,
  buildMaaFWQueueTemplateSnapshot,
  parseMaaFWQueueTemplates,
  removeMaaFWQueueTemplate,
  renameMaaFWQueueTemplate,
  type MaaFWQueueTemplate,
} from './maafwQueueTemplates'
import { normalizeTaskSnapshot } from './maafwTaskSnapshot'

export function useQueueTemplates({
  panel, run, preview, snapshot, available, tasks, controllerName, resourceName, pretask, nameOf,
  readTemplates, updateTemplates, saveQueue,
}: {
  panel: PluginPanelContext
  run: (operation: () => Promise<void>) => Promise<void>
  preview: Ref<MaaFWInterfacePreviewData | null>
  snapshot: Ref<MaaFWTaskSnapshot>
  available: Ref<MaaFWTaskInfo[]>
  tasks: Ref<Map<string, MaaFWTaskInfo>>
  controllerName: Ref<string>
  resourceName: Ref<string>
  pretask: (id: string) => boolean
  nameOf: (id: string) => string
  readTemplates: () => string
  updateTemplates: (raw: string) => void
  saveQueue: (next: MaaFWTaskSnapshot, preset: string) => Promise<void>
}) {
  const t = panelTranslator(panel)
  const templateModalOpen = ref(false)
  const templates = computed(() => parseMaaFWQueueTemplates(readTemplates()))
  const sourceContext = computed(() => ({
    taskByName: tasks.value,
    availableTaskByName: new Map(available.value.map(task => [task.name, task])),
    isManagedTask: (task: MaaFWTaskInfo) => !!task.unselectableReason || task.entry === 'MXU_PRETASK',
    passwordFields: maafwPasswordFields(preview.value?.options ?? []),
    displayName: (task: MaaFWTaskInfo) => task.label || task.name,
  }))
  const draft = computed(() =>
    describeMaaFWQueueSource(snapshot.value, sourceContext.value).chips.filter(chip => !chip.invalid)
  )
  const queueTemplates = computed(() => templates.value.map(({ name, snapshot }) => ({
    name,
    ...describeMaaFWQueueSource(
      normalizeTaskSnapshot(snapshot, preview.value, { keepMissing: true }), sourceContext.value
    ),
  })))
  const presetTemplates = computed(() => (preview.value?.presets ?? []).flatMap(preset => {
    const supported = isPresetAvailableForController(preset, controllerName.value)
      && (!preset.resource?.length || preset.resource.includes(resourceName.value))
    const source = normalizeTaskSnapshot(preset.snapshot, preview.value)
    const queue = selectPresetTemplateQueue(
      source.taskOrder, preset.snapshot, sourceContext.value.availableTaskByName, tasks.value, pretask
    )
    if (supported && !queue) return []
    const entries = queue ? [...queue.pretaskEntries, ...queue.entries] : []
    const chips = entries.map(({ id, task }) => ({ id, label: task.label || task.name }))
    return [{ preset, source, queue, chips, unavailable: !supported }]
  }))

  async function confirmReplace() {
    return (await panel.confirm({ message: t('confirmReplace') })).confirmed
  }

  async function confirmTemplateReplace() {
    return snapshot.value.taskOrder.length === 0 || confirmReplace()
  }

  // 预设会带上自己的全局选项，队列为空也可能覆盖用户已填的值
  async function confirmPresetReplace() {
    const overwritable =
      snapshot.value.taskOrder.length > 0 || Object.keys(snapshot.value.globalOptions ?? {}).length > 0
    return !overwritable || confirmReplace()
  }

  function applyPresetTemplate(name: string) {
    return run(async () => {
      const item = presetTemplates.value.find(item => item.preset.name === name)
      if (!item?.queue || item.unavailable || !(await confirmPresetReplace())) return
      const { queue, source } = item
      const next = buildProjectPresetAppliedSnapshot(
        queue.entries, source.taskOptions, queue.pretasks, queue.pretaskEntries,
        snapshot.value, pretask, nameOf
      )
      await saveQueue({
        ...next,
        globalOptions: { ...snapshot.value.globalOptions, ...source.globalOptions },
      }, name)
      templateModalOpen.value = false
    })
  }

  async function saveQueueReplacement(source: MaaFWQueueSource) {
    const next = buildMaaFWQueueReplacement(source, snapshot.value, pretask, sourceContext.value.passwordFields)
    await saveQueue({ ...next, globalOptions: snapshot.value.globalOptions }, '')
    if (source.invalidCount) panel.notify('info', t('unavailableSkipped'))
  }

  async function replaceQueue(source: MaaFWQueueSource) {
    if (!(await confirmReplace())) return false
    await saveQueueReplacement(source)
    return true
  }

  function applyQueueTemplate(name: string) {
    return run(async () => {
      const template = queueTemplates.value.find(item => item.name === name)
      if (!template?.entries.length || !(await confirmTemplateReplace())) return
      await saveQueueReplacement(template)
      templateModalOpen.value = false
    })
  }

  async function persistTemplates(next: MaaFWQueueTemplate[] | null) {
    if (!next) throw new Error(t('invalidTemplateName'))
    const result = await requestEditor<{ templates: string }>(panel, 'PUT', '/templates', {
      before: readTemplates(),
      templates: next,
    })
    updateTemplates(result.templates)
  }

  function saveQueueTemplate(name: string) {
    const { taskOptions, taskLabels, taskChecked, taskSchedules } = snapshot.value
    const copy = buildMaaFWQueueTemplateSnapshot(
      draft.value, taskOptions, sourceContext.value.passwordFields, taskLabels, taskChecked, taskSchedules
    )
    return persistTemplates(addMaaFWQueueTemplate(templates.value, { name, snapshot: copy }))
  }

  function renameQueueTemplate(name: string, next: string) {
    return persistTemplates(renameMaaFWQueueTemplate(templates.value, name, next))
  }

  function deleteQueueTemplate(name: string) {
    return run(() => persistTemplates(removeMaaFWQueueTemplate(templates.value, name)))
  }

  return {
    templateModalOpen, sourceContext, draft, queueTemplates, presetTemplates, replaceQueue,
    applyQueueTemplate, applyPresetTemplate, saveQueueTemplate, renameQueueTemplate, deleteQueueTemplate,
  }
}
