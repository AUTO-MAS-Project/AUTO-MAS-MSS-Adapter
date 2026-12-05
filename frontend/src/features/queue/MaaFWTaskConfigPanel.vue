<script setup lang="ts">
import { useOperationFeedback } from '../../shared/operationFeedback'
import { panelTranslator } from '../../shared/translatePanel'
import type { PluginPanelContext } from '@auto-mas/host'
import { computed } from 'vue'
import { DeleteOutlined } from '@ant-design/icons-vue'
import { ConfirmActionButton, NoData } from '@auto-mas/ui'
import type { MaaFWInterfacePreviewData, MaaFWTaskInfo, MaaFWTaskSnapshot } from '../../shared/types'
import MaaFWDescriptionView from './MaaFWDescriptionView.vue'
import MaaFWTaskWeekdaysField from './MaaFWTaskWeekdaysField.vue'
import TaskOptions from './TaskOptions.vue'
import { describeMaaFWMissingTaskSettings } from './maafwTaskChanges'
import { maafwDisplayedTaskWeekdays } from './maafwTaskSnapshot'
import { hideBrokenMaaFWIcon, showLoadedMaaFWIcon } from './maafwIconImage'
import { queueImageUrl } from './queueImageUrl'

type Values = MaaFWTaskSnapshot['taskOptions'][string]

const props = defineProps<{
  panel: PluginPanelContext
  preview: MaaFWInterfacePreviewData
  task?: MaaFWTaskInfo
  title: { name: string; index: number | null }
  selectedTaskId: string
  snapshot: MaaFWTaskSnapshot
  names: string[]
  controller: string
  resource: string
  save: (values: Values) => Promise<void>
  remove: () => Promise<void>
}>()
const emit = defineEmits<{ weekdays: [days: number[]] }>()
const t = panelTranslator(props.panel)
const { disabled } = useOperationFeedback()
const icon = computed(() => queueImageUrl(props.task?.icon, props.preview.path))
const groupLabels = computed(() => new Map(props.preview.groups.map(group => [group.name, group.label || group.name])))
const meta = computed(() => {
  const task = props.task
  if (!task) return t('missingTaskHint')
  return [task.entry || task.name, ...task.group.map(name => groupLabels.value.get(name) || name)].join(' | ')
})
const values = computed(() => props.snapshot.taskOptions[props.selectedTaskId] ?? {})
const missingSettings = computed(() => props.task ? [] : describeMaaFWMissingTaskSettings(values.value, props.preview.options))
</script>

<template>
  <div v-if="selectedTaskId" class="task-option-panel">
    <div class="selected-task-header">
      <img
        v-if="icon"
        :src="icon"
        alt=""
        width="32"
        height="32"
        class="selected-task-icon"
        @error="hideBrokenMaaFWIcon"
        @load="showLoadedMaaFWIcon"
      />
      <div class="selected-task-heading">
        <div class="selected-task-title" :class="{ 'task-title-missing': !task }">
          {{ title.name }}
          <span v-if="title.index !== null" class="task-copy-index">#{{ title.index }}</span>
        </div>
        <div class="selected-task-meta">{{ meta }}</div>
      </div>
    </div>

    <template v-if="task">
      <MaaFWTaskWeekdaysField
        v-if="task.entry !== 'MXU_PRETASK'"
        :key="selectedTaskId"
        :weekdays="maafwDisplayedTaskWeekdays(snapshot, selectedTaskId)"
        :disabled="disabled"
        class="selected-task-weekdays"
        @update="emit('weekdays', $event)"
      />
      <TaskOptions
        :key="selectedTaskId"
        :options="preview.options"
        :names="names"
        :controller="controller"
        :resource="resource"
        :values="values"
        :save="save"
      />
      <div v-if="task.description" class="selected-task-description">
        <div class="selected-task-description-label">{{ t('taskDescription') }}</div>
        <MaaFWDescriptionView
          :content="task.description"
          :base-path="preview.path"
          :open-external="panel.openExternal"
        />
      </div>
    </template>
    <div v-else-if="missingSettings.length" class="missing-task-settings">
      <div class="missing-task-settings-title">{{ t('missingTaskSettings') }}</div>
      <div v-for="row in missingSettings" :key="row.key" class="missing-task-setting">
        <span class="missing-task-setting-label">{{ row.label }}</span>
        <span class="missing-task-setting-value">{{ row.value }}</span>
      </div>
    </div>
    <div class="delete-task-zone">
      <ConfirmActionButton
        risk="low"
        tone="danger"
        type="text"
        size="small"
        class="delete-task-button"
        :title="t('confirmRemove')"
        :ok-text="t('ok')"
        :cancel-text="t('cancel')"
        :disabled="disabled"
        :confirm="remove"
      >
        <template #icon><DeleteOutlined /></template>
        {{ t('deleteTask') }}
      </ConfirmActionButton>
    </div>
  </div>
  <div v-else class="task-option-empty">
    <NoData :description="t('chooseTask')" />
  </div>
</template>

<style scoped>
.task-option-panel {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 20px;
  border: 1px solid var(--ant-color-border-secondary);
  border-radius: 8px;
  background: var(--ant-color-bg-container);
}

.selected-task-header {
  display: flex;
  align-items: flex-start;
  gap: 16px;
  margin-bottom: 20px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--ant-color-border-secondary);
}

.selected-task-heading {
  flex: 1;
  min-width: 0;
}

.selected-task-icon {
  width: 32px;
  height: 32px;
  object-fit: contain;
  flex: 0 0 auto;
}

.selected-task-title {
  font-size: 18px;
  font-weight: 700;
  color: var(--ant-color-text);
}

.selected-task-meta {
  margin-top: 4px;
  color: var(--ant-color-text-tertiary);
  font-size: 13px;
}

/* 同一个任务被加了多份时的副本序号（与队列行同一样式） */
.task-copy-index {
  margin-left: 6px;
  font-size: 12px;
  font-weight: 500;
  color: var(--ant-color-text-tertiary);
}

.task-title-missing {
  color: var(--ant-color-text-tertiary);
  font-weight: 400;
  text-decoration: line-through;
}

.selected-task-description {
  margin: 20px 0 0;
  padding: 16px 0 0;
  border-top: 1px solid var(--ant-color-border-secondary);
}

.selected-task-description-label {
  margin-bottom: 6px;
  color: var(--ant-color-text-secondary);
  font-size: 12px;
  font-weight: 600;
}

.missing-task-settings {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 12px 16px;
  border-radius: 6px;
  background: var(--ant-color-fill-quaternary);
}

.missing-task-settings-title {
  color: var(--ant-color-text-secondary);
  font-size: 13px;
  font-weight: 500;
}

.missing-task-setting {
  display: flex;
  gap: 16px;
}

.missing-task-setting-label {
  flex: none;
  width: 120px;
  color: var(--ant-color-text-secondary);
  overflow-wrap: anywhere;
}

.missing-task-setting-value {
  min-width: 0;
  color: var(--ant-color-text);
  overflow-wrap: anywhere;
}

.task-option-empty {
  display: flex;
  flex: 1;
  min-height: 0;
  align-items: center;
  justify-content: center;
  border: 1px dashed var(--ant-color-border);
  border-radius: 8px;
}

/* 删除放在内容底部：危险操作不常驻标题行，与旧版位置一致 */
.delete-task-zone {
  margin-top: 20px;
  padding-top: 16px;
  border-top: 1px solid var(--ant-color-border-secondary);
}

.delete-task-button {
  margin-top: 0;
}

/* 运行日在选项编辑器之前，间距同编辑器里各项之间 */
.selected-task-weekdays {
  margin-bottom: 16px;
}
</style>
