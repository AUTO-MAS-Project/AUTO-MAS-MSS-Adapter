<script setup lang="ts">
import { selectPopup } from '../../shared/popup'
import { QuestionCircleOutlined } from '@ant-design/icons-vue'

defineProps<{
  mode: string
  plans: { label: string; value: string }[]
  queuedTaskCount: number
  disabled?: boolean
  t: (key: string) => string
}>()
const emit = defineEmits<{ change: [mode: string] }>()
</script>

<template>
  <a-form-item :extra="t('mss.planHint')">
    <template #label>
      <a-tooltip :title="t('mss.planHint')">
        <span class="mss-form-label">
          {{ t('mss.planMode') }}
          <QuestionCircleOutlined class="mss-help-icon" aria-hidden="true" />
        </span>
      </a-tooltip>
    </template>
    <a-select
      v-bind="selectPopup"
      size="large"
      :value="mode"
      :disabled="disabled"
      style="width: 100%"
      @change="(val: unknown) => emit('change', String(val ?? 'Fixed'))"
    >
      <a-select-option value="Fixed">{{ t('mss.planFixed') }}</a-select-option>
      <a-select-option v-for="plan in plans" :key="plan.value" :value="plan.value">
        {{ plan.label }}
      </a-select-option>
    </a-select>
    <a-alert
      v-if="!queuedTaskCount && mode === 'Fixed'"
      type="warning"
      show-icon
      :message="t('mss.queueEmpty')"
      style="margin-top: 8px"
    />
  </a-form-item>
</template>
