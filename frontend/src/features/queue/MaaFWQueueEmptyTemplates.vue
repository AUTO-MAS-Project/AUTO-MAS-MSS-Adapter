<template>
  <div class="preset-section">
    <template v-if="queueTemplates.length > 0">
      <div class="preset-group-title">{{ t('myTemplates') }}</div>
      <MaaFWQueueCard
        :panel="panel"
        :base-path="basePath"
        v-for="template in queueTemplates"
        :key="template.name"
        kind="template"
        :title="template.name"
        :task-count="template.chips.length"
        :invalid-count="template.invalidCount"
        :chips="template.chips"
      >
        <template #actions>
          <a-button
            type="primary"
            :disabled="disabled || template.entries.length === 0"
            @click="emit('applyQueueTemplate', template.name)"
          >
            {{ t('apply') }}
          </a-button>
        </template>
      </MaaFWQueueCard>
    </template>
    <template v-if="presetTemplates.length > 0">
      <div class="preset-group-title">{{ t('presets') }}</div>
      <MaaFWQueueCard
        :panel="panel"
        :base-path="basePath"
        v-for="template in presetTemplates"
        :key="template.preset.name"
        kind="preset"
        :title="template.preset.label || template.preset.name"
        :description="template.preset.description"
        :chips="template.chips"
        :disabled="template.unavailable"
      >
        <template #actions>
          <a-tooltip
            v-if="template.unavailable"
            :title="t('presetUnavailable')"
          >
            <span class="preset-apply-disabled">
              <a-button type="primary" disabled>{{ t('apply') }}</a-button>
            </span>
          </a-tooltip>
          <a-button
            v-else
            type="primary"
            :disabled="disabled"
            @click="emit('applyPresetTemplate', template.preset.name)"
          >
            {{ t('apply') }}
          </a-button>
        </template>
      </MaaFWQueueCard>
    </template>
  </div>
</template>

<script setup lang="ts">
import { useOperationFeedback } from '../../shared/operationFeedback'
import { panelTranslator } from '../../shared/translatePanel'
import type { PluginPanelContext } from '@auto-mas/host'
import type { MaaFWQueueTemplateView } from './maafwQueueTemplates'
import type { MaaFWPresetTemplateView } from './maafwPresetQueue'
import MaaFWQueueCard from './MaaFWQueueCard.vue'

/**
 * 队列为空时队列框里的入口：我的模板与项目预设两组卡片，点「应用」交回页面替换队列。
 * 只管显示与交回动作。
 */

const props = defineProps<{
  panel: PluginPanelContext
  basePath: string
  queueTemplates: MaaFWQueueTemplateView[]
  presetTemplates: MaaFWPresetTemplateView[]
}>()

const emit = defineEmits<{
  applyQueueTemplate: [name: string]
  applyPresetTemplate: [presetName: string]
}>()

const t = panelTranslator(props.panel)
const { disabled } = useOperationFeedback()
</script>

<style scoped>
.preset-section {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 12px;
}

/* 禁用的按钮收不到鼠标事件：提示挂在外层 span 上 */
.preset-apply-disabled {
  display: inline-block;
  cursor: not-allowed;
}

.preset-apply-disabled :deep(.ant-btn) {
  pointer-events: none;
}

/* 分组小标题：我的模板 / 项目预设 */
.preset-group-title {
  color: var(--ant-color-text-secondary);
  font-size: 13px;
  font-weight: 600;
}
</style>
