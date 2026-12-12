<script setup lang="ts">
import { dropdownPopup } from '../../shared/popup'
import { DEFAULT_DROPDOWN_OVERLAY_STYLE, resolvePluginPopupContainer } from '@auto-mas/controls'
import { restoreMaaFWShellGlobalInputs } from './maafwGlobalOptions'
import type { PluginPanelContext } from '@auto-mas/host'
import { provideOperationFeedback } from '../../shared/operationFeedback'
import { panelTranslator } from '../../shared/translatePanel'
import { requestEditor } from '../../shared/requestEditor'
import { requireSaved } from '../../shared/requireSaved'
import { computed, onBeforeUnmount, onMounted, provide, ref, shallowRef, watch } from 'vue'
import draggable from 'vuedraggable'
import { HistoryOutlined, PlusOutlined } from '@ant-design/icons-vue'
import { AppModal, NoData, SectionCard } from '@auto-mas/ui'
import ConfigField from '../script/ConfigField.vue'
import MSSActivityFirstField from './MSSActivityFirstField.vue'
import MSSPlanModeField from './MSSPlanModeField.vue'
import MaaFWGlobalOptionsPanel from './MaaFWGlobalOptionsPanel.vue'
import MaaFWQueueContextBar from './MaaFWQueueContextBar.vue'
import MaaFWQueueEmptyTemplates from './MaaFWQueueEmptyTemplates.vue'
import MaaFWQueueGlobalOptionsRow from './MaaFWQueueGlobalOptionsRow.vue'
import MaaFWQueueTaskRow from './MaaFWQueueTaskRow.vue'
import MaaFWQueueTemplateModal from './MaaFWQueueTemplateModal.vue'
import MaaFWTaskConfigPanel from './MaaFWTaskConfigPanel.vue'
import ShellQueueImportSection from './ShellQueueImportSection.vue'
import {
  buildMaaFWAddTaskMenuGroups,
  maafwAddTaskSearchText,
  MAAFW_ADD_TASK_UNGROUPED_KEY,
  matchesMaaFWAddTaskKeyword,
} from './maafwAddTaskMenu'
import { backfillVisibleTaskOrder } from './maafwQueueOrder'
import { provideMaaFWAssets, queuePanelKey } from './queuePanel'
import { useQueueTemplates } from './useQueueTemplates'
import { isMaaFWTaskActiveFor } from './maafwHiddenTasks'
import { getCheckboxCountState } from './maafwOptionConstraints'
import { isMaaFWOptionActiveFor, resolveMaaFWCheckboxValue } from './maafwOptionValues'
import { maafwMissingTaskName } from './maafwTaskChanges'
import {
  buildMaaFWTaskInstanceIds,
  MAAFW_MAX_TASK_REPEAT_COUNT,
  resolveMaaFWTaskName,
} from './maafwTaskInstance'
import {
  applyMaaFWTaskWeekdaysSelection,
  duplicateMaaFWQueuedTask,
  MAAFW_TASK_LABEL_MAX_LENGTH,
  maafwQueueEntryTitle,
  normalizeTaskSnapshot,
  withMaaFWTaskLabel,
  type MaaFWQueueEntry,
} from './maafwTaskSnapshot'
import {
  isSupportedMaaFWControllerType,
  type MaaFWInterfacePreviewData,
  type MaaFWTaskInfo,
  type MaaFWTaskSnapshot,
} from '../../shared/types'

type PlanBinding = {
  planMode: string
  plans: { label: string; value: string }[]
}

type Context = PlanBinding & {
  controller: string
  resource: string
  preferAdb: boolean
  templates: string
  preview: MaaFWInterfacePreviewData | null
}

const props = defineProps<{ panel: PluginPanelContext }>()
const { panel } = props
const t = panelTranslator(panel)
const { disabled, error, working, run, report } = provideOperationFeedback(
  () => panel.locked.value || panel.busy.value,
  message => panel.notify('error', message)
)

const context = shallowRef<Context>()
const loadingContext = ref(true)
const preview = computed(() => context.value?.preview ?? null)
provide(queuePanelKey, panel)
const assetUrl = provideMaaFWAssets(computed(() => preview.value?.path ?? ''))
const tasks = computed(() => new Map(preview.value?.tasks.map(task => [task.name, task])))
const optionMap = computed(() => new Map(preview.value?.options.map(opt => [opt.name, opt])))
const sourceSnapshot = computed(() => {
  void panel.configRevision.value
  return panel.values.value.Task?.TaskSnapshot
})
const importedSnapshot = shallowRef<MaaFWTaskSnapshot>()
watch(sourceSnapshot, () => {
  importedSnapshot.value = undefined
})

const snapshot = computed(() =>
  normalizeTaskSnapshot(
    importedSnapshot.value ??
      (typeof sourceSnapshot.value === 'string' ? sourceSnapshot.value : null),
    preview.value,
    { keepMissing: true }
  )
)

const selected = ref('')
const globalSelected = ref(false)
const contextMenuOpen = ref(false)
const contextTaskId = ref('')
const renameOpen = ref(false)
const renameTaskId = ref('')
const labelDraft = ref('')
const addTaskPath = ref<string[]>([])
const menuColumnStyle = { ...DEFAULT_DROPDOWN_OVERLAY_STYLE, minWidth: '180px' }

onBeforeUnmount(panel.onConfigReloaded(() => {
  importedSnapshot.value = undefined
  void reload().catch(report)
}))

const activityFirst = computed(() => {
  void panel.configRevision.value
  return panel.values.value.Info?.IfActivityFirst === true
})

function savePlanMode(value: string) {
  return run(async () => {
    // 绑定时校验计划仍存在，避免引用归一把过期选项写成「固定」。
    const { planMode, plans } = await requestEditor<PlanBinding>(panel, 'PUT', '/flavor', {
      planMode: value,
    })
    if (context.value) context.value = { ...context.value, planMode, plans }
  })
}

function saveActivityFirst(value: boolean) {
  return run(async () => {
    const change = { group: 'Info', field: 'IfActivityFirst', value }
    requireSaved(await panel.saveConfig([change], 'commit'))
  })
}

const controller = computed(() => {
  const controllers =
    preview.value?.controllers.filter(item => isSupportedMaaFWControllerType(item.type)) ?? []
  return (
    controllers.find(item => item.name === context.value?.controller) ??
    (context.value?.preferAdb ? controllers.find(item => item.type === 'Adb') : undefined) ??
    controllers[0]
  )
})
const controllerName = computed(() => controller.value?.name ?? '')
const resource = computed(() => {
  const resources =
    preview.value?.resources.filter(
      item => !item.controller.length || item.controller.includes(controllerName.value)
    ) ?? []
  return resources.find(item => item.name === context.value?.resource) ?? resources[0]
})
const resourceName = computed(() => resource.value?.name ?? '')

const available = computed(() =>
  [...tasks.value.values()].filter(
    task =>
      !task.unselectableReason &&
      isMaaFWTaskActiveFor(task, controllerName.value, resourceName.value)
  )
)

const addTaskOptions = computed(() => {
  const groups = buildMaaFWAddTaskMenuGroups(available.value, preview.value?.groups ?? [])
  const taskOptions = (items: MaaFWTaskInfo[]) => items.map(task => {
    const label = task.label || task.name
    return { value: task.name, label, searchText: maafwAddTaskSearchText(task, label) }
  })
  if (groups.length === 1 && groups[0].key === MAAFW_ADD_TASK_UNGROUPED_KEY) {
    return taskOptions(groups[0].tasks)
  }
  return groups.map(group => {
    const name = group.key === MAAFW_ADD_TASK_UNGROUPED_KEY ? t('ungrouped') : group.label
    const label = `${name} (${group.tasks.length})`
    return { value: group.key, label, children: taskOptions(group.tasks) }
  })
})
const addTaskSearch = { filter: matchesMaaFWAddTaskKeyword, matchInputWidth: false }

const nameOf = (id: string) => resolveMaaFWTaskName(id, tasks.value)
const taskFor = (id: string) => tasks.value.get(nameOf(id))
const pretask = (id: string) => taskFor(id)?.entry === 'MXU_PRETASK'

const visibleOrder = computed(() =>
  snapshot.value.taskOrder.filter(id => {
    const task = taskFor(id)
    return !task || isMaaFWTaskActiveFor(task, controllerName.value, resourceName.value)
  })
)

const knownTaskCount = computed(() => visibleOrder.value.filter(id => {
  const task = taskFor(id)
  return task && !task.unselectableReason && snapshot.value.taskChecked[id] !== false
}).length)

const showGlobalOptions = computed(() => preview.value?.globalOption.some(name => {
  const option = optionMap.value.get(name)
  return option && isMaaFWOptionActiveFor(option, controllerName.value, resourceName.value)
}))
const globalPanelActive = computed(() => globalSelected.value && showGlobalOptions.value)
watch(visibleOrder, ids => {
  if (!ids.includes(selected.value)) selected.value = ids[0] ?? ''
})
watch(showGlobalOptions, show => {
  if (!show) globalSelected.value = false
})
watch([visibleOrder, contextTaskId], ([ids, id]) => {
  if (!ids.includes(id)) contextMenuOpen.value = false
})

const draggableItems = computed({
  get: () => visibleOrder.value.map(id => ({ id })),
  set: (items: { id: string }[]) => {
    const previous = visibleOrder.value
    const reordered = items.map(item => item.id)
    void run(() => save({
      ...snapshot.value,
      taskOrder: backfillVisibleTaskOrder(snapshot.value.taskOrder, previous, reordered),
    }))
  },
})
const pretaskCount = computed(() => visibleOrder.value.filter(pretask).length)
function canDragTask(event: { draggedContext: { element: { id: string }; futureIndex: number } }) {
  const { element, futureIndex } = event.draggedContext
  return pretask(element.id) === (futureIndex < pretaskCount.value)
}

const selectedTask = computed(() => taskFor(selected.value))
const queueEntries = computed(() => {
  const counts = new Map<string, number>()
  const baseNames = snapshot.value.taskOrder.map(id => {
    const task = taskFor(id)
    const name = task?.name ?? maafwMissingTaskName(id)
    counts.set(name, (counts.get(name) ?? 0) + 1)
    return { id, name, task, customLabel: snapshot.value.taskLabels?.[id] }
  })
  const indexes = new Map<string, number>()
  return new Map(baseNames.map(({ id, name, task, customLabel }) => {
    const copyIndex = (indexes.get(name) ?? 0) + 1
    indexes.set(name, copyIndex)
    const details = { id, customLabel, copyIndex, copyTotal: counts.get(name) ?? 1 }
    const entry: MaaFWQueueEntry = task
      ? { ...details, missing: false, task }
      : { ...details, missing: true, name }
    return [id, entry]
  }))
})
const selectedTitle = computed(() => {
  const entry = queueEntries.value.get(selected.value)
  return entry ? maafwQueueEntryTitle(entry) : { name: '', index: null }
})

const contextTask = computed(() => taskFor(contextTaskId.value))
const canDuplicateContextTask = computed(() => {
  const task = contextTask.value
  return task && available.value.includes(task)
    && snapshot.value.taskOrder.filter(id => nameOf(id) === task.name).length < MAAFW_MAX_TASK_REPEAT_COUNT
})

function select(id: string) {
  globalSelected.value = false
  selected.value = id
}

function openContextMenu(id: string) {
  contextTaskId.value = id
  select(id)
}

function handleContextMenu({ key }: { key: string | number }) {
  const id = contextTaskId.value
  contextMenuOpen.value = false
  if (key === 'duplicate') return duplicate(id)
  if (key === 'delete') return confirmRemove(id)
  if (key === 'rename') {
    const entry = queueEntries.value.get(id)
    if (!entry) return
    renameTaskId.value = id
    labelDraft.value = maafwQueueEntryTitle(entry).name
    renameOpen.value = true
  }
}

function confirmRemove(id: string) {
  return run(async () => {
    if ((await panel.confirm({ message: t('confirmRemove'), danger: true })).confirmed) await deleteTask(id)
  })
}

function optionNamesFor(task: MaaFWTaskInfo | undefined, id: string) {
  if (!task) return []
  if (pretask(id)) return task.option
  return [
    ...new Set([
      ...(resource.value?.option ?? []),
      ...(controller.value?.option ?? []),
      ...task.option,
    ]),
  ]
}

const selectedOptions = computed(() => optionNamesFor(selectedTask.value, selected.value))

const issueIds = computed(() => {
  const set = new Set<string>()
  if (!optionMap.value.size) return set
  for (const id of visibleOrder.value) {
    const task = taskFor(id)
    if (!task || snapshot.value.taskChecked[id] === false) continue
    const values = snapshot.value.taskOptions[id] ?? {}
    for (const optName of optionNamesFor(task, id)) {
      const opt = optionMap.value.get(optName)
      if (!opt || opt.type !== 'checkbox') continue
      if (!isMaaFWOptionActiveFor(opt, controllerName.value, resourceName.value)) continue
      const state = getCheckboxCountState(opt, resolveMaaFWCheckboxValue(opt, values[optName]))
      if (state?.violation) {
        set.add(id)
        break
      }
    }
  }
  return set
})

function rowWeekdays(id: string) {
  if (!taskFor(id) || pretask(id) || snapshot.value.taskChecked[id] === false) return null
  const days = snapshot.value.taskSchedules?.[id]?.weekdays
  return days && days.length > 0 && days.length < 7 ? days : null
}

let contextRequest = 0

async function reload() {
  const currentRequest = ++contextRequest
  const revision = panel.configRevision.value
  const next = await requestEditor<Context>(panel, 'GET')
  if (currentRequest === contextRequest && revision === panel.configRevision.value) {
    context.value = next
  }
}

onMounted(async () => {
  await run(reload)
  loadingContext.value = false
})

async function save(next: MaaFWTaskSnapshot, preset = '') {
  const changes = [
    {
      group: 'Task',
      field: 'TaskSnapshot',
      value: JSON.stringify({ ...next, keepUnchecked: true }),
    },
    { group: 'Task', field: 'SelectedPreset', value: preset },
  ]
  requireSaved(await panel.saveConfig(changes, 'commit'))
  importedSnapshot.value = undefined
}

function handleAddTask(path: string[] | undefined) {
  addTaskPath.value = []
  const taskName = path?.at(-1)
  if (!taskName) return
  return run(async () => {
    const task = tasks.value.get(taskName)
    if (!task) return
    const next = snapshot.value
    const ids = buildMaaFWTaskInstanceIds(task.name, task.repeatCount, next.taskOrder)
    const order = [...next.taskOrder, ...ids]
    await save({
      ...next,
      taskOrder: [...order.filter(pretask), ...order.filter(id => !pretask(id))],
      taskChecked: { ...next.taskChecked, ...Object.fromEntries(ids.map(id => [id, true])) },
    })
    select(ids[0])
  })
}

function toggleChecked(id: string) {
  const current = snapshot.value.taskChecked[id] !== false
  return run(() =>
    save({
      ...snapshot.value,
      taskChecked: { ...snapshot.value.taskChecked, [id]: !current },
    })
  )
}

function duplicate(id: string) {
  return run(async () => {
    const result = duplicateMaaFWQueuedTask(snapshot.value, id, nameOf(id))
    if (!result) return
    await save(result.snapshot)
    select(result.taskId)
  })
}

function move(id: string, offset: -1 | 1) {
  return run(async () => {
    const order = [...snapshot.value.taskOrder]
    const sibling = visibleOrder.value[visibleOrder.value.indexOf(id) + offset]
    if (!sibling || pretask(id) !== pretask(sibling)) return
    const from = order.indexOf(id)
    const to = order.indexOf(sibling)
    ;[order[from], order[to]] = [order[to], order[from]]
    await save({ ...snapshot.value, taskOrder: order })
  })
}

async function deleteTask(id: string) {
  const next = normalizeTaskSnapshot(
    { ...snapshot.value, taskOrder: snapshot.value.taskOrder.filter(item => item !== id) },
    preview.value,
    { keepMissing: true }
  )
  await save(next)
}

function remove(id: string) {
  return run(() => deleteTask(id))
}

function updateWeekdays(id: string, days: number[]) {
  return run(() =>
    save({ ...snapshot.value, ...applyMaaFWTaskWeekdaysSelection(snapshot.value, id, days) })
  )
}

function setTaskOptions(values: MaaFWTaskSnapshot['taskOptions'][string]) {
  return save({
    ...snapshot.value,
    taskOptions: { ...snapshot.value.taskOptions, [selected.value]: values },
  })
}

function commitLabel() {
  const id = renameTaskId.value
  const task = taskFor(id)
  if (!renameOpen.value || !task || disabled.value) return
  const taskLabels = withMaaFWTaskLabel(snapshot.value.taskLabels, id, labelDraft.value, task.label || task.name)
  return run(async () => {
    await save({ ...snapshot.value, taskLabels })
    renameOpen.value = false
  })
}

function selectFirst() {
  select(visibleOrder.value[0] ?? '')
}

const {
  templateModalOpen, sourceContext, draft, queueTemplates, presetTemplates, replaceQueue,
  applyQueueTemplate, applyPresetTemplate, saveQueueTemplate, renameQueueTemplate, deleteQueueTemplate,
} = useQueueTemplates({
  panel,
  run,
  preview,
  snapshot,
  available,
  tasks,
  controllerName,
  resourceName,
  pretask,
  nameOf,
  readTemplates: () => context.value?.templates ?? '',
  updateTemplates: templates => {
    if (context.value) context.value = { ...context.value, templates }
  },
  async saveQueue(next, preset) {
    await save(next, preset)
    selectFirst()
  },
})

function onShellImported(next: MaaFWTaskSnapshot, maskedGlobalInputs: Record<string, string[]>) {
  importedSnapshot.value = {
    ...next,
    globalOptions: restoreMaaFWShellGlobalInputs(
      next.globalOptions,
      snapshot.value.globalOptions,
      maskedGlobalInputs
    ),
  }
  selectFirst()
}
</script>

<template>
  <a-form layout="vertical" class="mss-panel">
    <a-alert v-if="error" type="error" show-icon closable :message="error" @close="error = ''" />

    <SectionCard v-if="context" variant="plain" :title="t('mss.planMode')">
      <a-row :gutter="24" align="top">
        <a-col :xs="24" :md="12">
          <MSSPlanModeField
            :mode="context.planMode"
            :plans="context.plans"
            :queued-task-count="knownTaskCount"
            :disabled="disabled"
            :t="t"
            @change="savePlanMode"
          />
        </a-col>
        <a-col :xs="24" :md="12" class="mss-activity-col">
          <MSSActivityFirstField
            :enabled="activityFirst"
            :disabled="disabled"
            :t="t"
            @change="saveActivityFirst"
          />
        </a-col>
      </a-row>
    </SectionCard>

    <SectionCard variant="plain" :title="t('queueConfiguration')">
      <template #actions>
        <a-space>
          <ShellQueueImportSection
            v-if="preview"
            :panel="panel"
            :preview="preview"
            :source-context="sourceContext"
            :replace="replaceQueue"
            @imported="onShellImported"
          />
          <a-button
            v-if="props.panel.hasBackupTargets?.value"
            size="small"
            :disabled="disabled"
            @click="props.panel.openRestoreModal?.()"
          >
            <template #icon><HistoryOutlined /></template>
            {{ t('configRestore') }}
          </a-button>
        </a-space>
      </template>

      <a-alert type="info" show-icon class="queue-hint" :message="t('mss.queueHint')" />

      <div v-if="loadingContext" class="task-loading">
        <a-spin :tip="t('loadingInterface')">
          <a-alert type="info" show-icon :message="t('loadingInterface')" />
        </a-spin>
      </div>
      <NoData v-else-if="!preview" :description="t('projectRequired')" class="task-empty" />

      <a-row v-else :gutter="24" class="task-editor-layout">
        <a-col :xs="24" :lg="9" class="task-list-column">
          <div class="column-header">
            <span class="column-title">{{ t('queue') }}</span>
            <div class="column-actions">
              <a-button type="link" size="small" :disabled="disabled" @click="templateModalOpen = true">
                {{ t('queueTemplate') }}
              </a-button>
              <a-cascader
                v-model:value="addTaskPath"
                :options="addTaskOptions"
                :show-search="addTaskSearch"
                :get-popup-container="resolvePluginPopupContainer"
                :dropdown-menu-column-style="menuColumnStyle"
                :placeholder="t('addTask')"
                expand-trigger="hover"
                class="add-task-cascader"
                :disabled="disabled || !available.length"
                @change="handleAddTask"
              >
                <template #suffixIcon><PlusOutlined /></template>
              </a-cascader>
            </div>
          </div>

          <div class="task-list">
            <MaaFWQueueContextBar
              :t="t"
              :preview-data="preview"
              :task-snapshot="snapshot"
              :task-by-name="tasks"
              :effective-controller-name="controllerName"
              :effective-resource-name="resourceName"
            />
            <MaaFWQueueGlobalOptionsRow
              v-if="showGlobalOptions"
              :selected="Boolean(globalPanelActive)"
              @select="globalSelected = true"
            />

            <MaaFWQueueEmptyTemplates
              v-if="!visibleOrder.length && (queueTemplates.length || presetTemplates.length)"
              :queue-templates="queueTemplates"
              :preset-templates="presetTemplates"
              @apply-queue-template="applyQueueTemplate"
              @apply-preset-template="applyPresetTemplate"
            />
            <NoData v-else-if="!visibleOrder.length" :description="t('emptyQueue')" />
            <a-dropdown
              v-else
              v-bind="dropdownPopup"
              :open="contextMenuOpen"
              :trigger="['contextmenu']"
              @open-change="(open: boolean) => contextMenuOpen = open && Boolean(contextTaskId)"
            >
              <div class="task-queue-menu-area" @contextmenu.capture="contextTaskId = ''">
                <draggable
                  v-model="draggableItems"
                  item-key="id"
                  :animation="200"
                  handle=".task-drag-handle"
                  ghost-class="task-row-ghost"
                  chosen-class="task-row-chosen"
                  drag-class="task-row-drag"
                  class="task-queue-list"
                  :disabled="disabled"
                  :move="canDragTask"
                >
                  <template #item="{ element, index }">
                    <MaaFWQueueTaskRow
                      :entry="queueEntries.get(element.id)!"
                      :selected="!globalPanelActive && selected === element.id"
                      :skipped="snapshot.taskChecked[element.id] === false"
                      :disabled="disabled"
                      :can-move-up="index > 0 && pretask(element.id) === pretask(visibleOrder[index - 1])"
                      :can-move-down="index + 1 < visibleOrder.length && pretask(element.id) === pretask(visibleOrder[index + 1])"
                      :option-issue="issueIds.has(element.id)"
                      :weekdays="rowWeekdays(element.id)"
                      :icon-url="assetUrl(taskFor(element.id)?.icon)"
                      @select="select(element.id)"
                      @open-menu="openContextMenu(element.id)"
                      @toggle-checked="toggleChecked(element.id)"
                      @move="offset => move(element.id, offset)"
                      @delete="remove(element.id)"
                    />
                  </template>
                </draggable>
              </div>

              <template #overlay>
                <a-menu @click="handleContextMenu">
                  <template v-if="contextTask">
                    <a-menu-item key="duplicate" :disabled="disabled || !canDuplicateContextTask">
                      {{ t('duplicateTask') }}
                    </a-menu-item>
                    <a-menu-item key="rename" :disabled="disabled">{{ t('rename') }}</a-menu-item>
                  </template>
                  <a-menu-item key="delete" danger :disabled="disabled">{{ t('deleteTask') }}</a-menu-item>
                </a-menu>
              </template>
            </a-dropdown>
          </div>
        </a-col>

        <a-col :xs="24" :lg="15" class="task-option-column">
          <div class="column-header">{{ t('taskConfiguration') }}</div>
          <MaaFWGlobalOptionsPanel
            v-if="showGlobalOptions"
            v-show="globalPanelActive"
            :preview="preview"
            :values="snapshot.globalOptions ?? {}"
            :controller="controllerName"
            :resource="resourceName"
            :save="values => save({ ...snapshot, globalOptions: values })"
          />
          <MaaFWTaskConfigPanel
            v-show="!globalPanelActive"
            :panel="panel"
            :preview="preview"
            :task="selectedTask"
            :title="selectedTitle"
            :selected-task-id="selected"
            :snapshot="snapshot"
            :names="selectedOptions"
            :controller="controllerName"
            :resource="resourceName"
            :save="setTaskOptions"
            :remove="() => remove(selected)"
            @weekdays="days => updateWeekdays(selected, days)"
          />
        </a-col>
      </a-row>
    </SectionCard>

    <MaaFWQueueTemplateModal
      v-if="preview"
      v-model:open="templateModalOpen"
      :panel="panel"
      :queue-templates="queueTemplates"
      :preset-templates="presetTemplates"
      :draft="draft"
      :save-template="saveQueueTemplate"
      :rename-template="renameQueueTemplate"
      @apply-queue-template="applyQueueTemplate"
      @apply-preset-template="applyPresetTemplate"
      @delete-queue-template="deleteQueueTemplate"
    />

    <AppModal
      v-model:open="renameOpen"
      wrap-class-name="mas-plugin-mss_adapter"
      :title="t('renameTask')"
      size="sm"
      :ok-text="t('ok')"
      :cancel-text="t('cancel')"
      :submitting="working"
      @ok="commitLabel"
    >
      <a-input
        v-model:value="labelDraft"
        :placeholder="t('taskLabel')"
        :maxlength="MAAFW_TASK_LABEL_MAX_LENGTH"
        autofocus
        @press-enter="commitLabel"
      />
    </AppModal>

    <SectionCard variant="plain" :title="t('deviceOverrides')">
      <a-row :gutter="24">
        <a-col v-if="!controller || controller.type === 'Adb'" :xs="24" :md="12">
          <ConfigField :panel="panel" group="Device" field="AdbAddress" />
        </a-col>
        <a-col
          v-if="!controller || controller.type === 'Win32' || controller.type === 'Gamepad'"
          :xs="24"
          :md="12"
        >
          <ConfigField :panel="panel" group="Device" field="HWnd" kind="number" :min="0" />
        </a-col>
        <template v-if="!controller || controller.type === 'PlayCover'">
          <a-col :xs="24" :md="12">
            <ConfigField :panel="panel" group="Device" field="PlayCoverAddress" />
          </a-col>
          <a-col :xs="24" :md="12">
            <ConfigField :panel="panel" group="Device" field="PlayCoverUuid" />
          </a-col>
        </template>
      </a-row>
    </SectionCard>
  </a-form>
</template>

<style scoped>
.mss-activity-col {
  padding-top: 28px;
}

.queue-hint {
  margin-bottom: 8px;
}

.task-loading {
  padding: 24px;
}

.task-loading :deep(.ant-spin-container) {
  opacity: 1;
}

.task-empty {
  padding: 24px;
  border: 1px dashed var(--ant-color-border);
  border-radius: 8px;
}

/* 左右两栏等高、高度固定：队列再长也不把页面撑长，各自在框里滚 */
.task-editor-layout {
  height: 640px;
}

.task-list-column,
.task-option-column {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}

/* 两栏标题行同高：左边有 32px 的级联选择器，右边只有文字，不定高的话两个框的顶边差 7px */
.column-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-height: 32px;
  margin-bottom: 16px;
  color: var(--ant-color-text);
  font-size: 16px;
  font-weight: 600;
}

.column-title {
  white-space: nowrap;
}

.column-actions {
  display: flex;
  flex: 1;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  min-width: 0;
}

.add-task-cascader {
  flex: 0 1 220px;
  min-width: 140px;
}

.task-list {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  border: 1px solid var(--ant-color-border-secondary);
  border-radius: 8px;
  overflow-x: hidden;
  overflow-y: auto;
  background: var(--ant-color-bg-container);
}

/* 右键菜单的触发区：撑满队列框余下的高度（基准 0 才是定高），拖拽列表的 min-height: 100% 才有定高可依 */
.task-queue-menu-area {
  flex: 1 0 0;
}

.task-queue-list {
  min-height: 100%;
}

/* 搜索时悬停出现的清除图标和后缀在同一个位置：加号和它一样大看不出来，NEW 标签更宽会露半截 */
:deep(.add-task-cascader:has(.ant-select-clear):hover .ant-select-arrow) {
  opacity: 0;
}

/* 与 :lg 断点对齐：栅格在 992px 以下就折成上下两块，定高要在同一宽度放开，否则两栏叠在 640px 里溢出 */
@media (max-width: 991px) {
  .mss-activity-col {
    padding-top: 0;
  }

  .column-header {
    flex-direction: column;
    align-items: stretch;
  }

  /* 折成上下两块后整行不再定高，改成每一栏各自定高 */
  .task-editor-layout {
    height: auto;
    row-gap: 16px;
  }

  .task-list-column,
  .task-option-column {
    height: 420px;
  }

  .add-task-cascader {
    flex: 1 1 auto;
  }

  .task-editor-layout :deep(.ant-col) {
    max-width: 100%;
    flex: 0 0 100%;
  }
}
</style>
