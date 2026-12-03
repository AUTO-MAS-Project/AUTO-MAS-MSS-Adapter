<template>
  <div
    v-if="countHint"
    class="option-count-hint"
    :class="{ 'option-count-hint--warning': countHint.warning }"
  >
    {{ countHint.text }}
  </div>

  <div
    v-for="caseItem in selectedCaseDescriptions"
    :key="`case:${caseItem.name}`"
    class="case-description"
  >
    <div v-if="option.type === 'checkbox'" class="case-description-label">
      {{ caseItem.label || caseItem.name }}
    </div>
    <MaaFWDescriptionView
      :content="caseItem.description"
      :base-path="basePath"
      :open-external="panel.openExternal"
      class="option-description"
    />
  </div>

  <MaaFWDescriptionView
    v-if="option.description"
    :content="option.description"
    :base-path="basePath"
      :open-external="panel.openExternal"
    class="option-description"
  />
</template>

<script setup lang="ts">
import { panelTranslator } from '../../shared/translatePanel'
import type { PluginPanelContext } from '@auto-mas/host'
import { computed } from 'vue'
import type { MaaFWOptionInfo, MaaFWTaskOptionValue } from '../../shared/types'
import MaaFWDescriptionView from './MaaFWDescriptionView.vue'
import { getCheckboxCountState } from './maafwOptionConstraints'
import { resolveMaaFWCheckboxValue, resolveMaaFWChoiceValue } from './maafwOptionValues'

/**
 * 一个选项控件下方的说明：多选的勾选数要求（min_count / max_count）、选中 case 的说明、
 * 选项自己的说明。只读展示，值的显示口径同编辑器（maafwOptionValues）。
 */

const props = defineProps<{
  option: MaaFWOptionInfo
  /** 这个选项已存的值（没存时按默认 case 解析） */
  value: MaaFWTaskOptionValue | undefined
  panel: PluginPanelContext
  basePath: string
}>()

const t = panelTranslator(props.panel)

const selectedCaseDescriptions = computed(() => {
  const { option, value } = props
  if (!option.cases.length) return []
  const selected = option.type === 'checkbox'
    ? resolveMaaFWCheckboxValue(option, value)
    : [resolveMaaFWChoiceValue(option, value)]
  return option.cases.filter(item => item.description && selected.includes(item.name))
})

const countHint = computed(() => {
  const state = getCheckboxCountState(
    props.option,
    resolveMaaFWCheckboxValue(props.option, props.value)
  )
  if (!state) return null
  let text: string
  if (state.max === null) {
    text = t('checkboxCountMin', { min: state.min })
  } else if (state.min === 0) {
    text = t('checkboxCountMax', { max: state.max })
  } else if (state.min === state.max) {
    text = t('checkboxCountExact', { count: state.min })
  } else {
    text = t('checkboxCountRange', { min: state.min, max: state.max })
  }
  if (state.violation) {
    text += t('checkboxCountCurrent', { count: state.count })
  }
  return { text, warning: state.violation !== null }
})
</script>

<style scoped>
.option-count-hint {
  font-size: 12px;
  color: var(--ant-color-text-secondary);
}

.option-count-hint--warning {
  color: var(--ant-color-warning);
}

.case-description-label {
  margin-bottom: 2px;
  color: var(--ant-color-text-secondary);
  font-size: 12px;
  font-weight: 600;
}

.option-description {
  color: var(--ant-color-text-secondary);
}
</style>
