<script setup lang="ts">
import { SwitchTile } from '@auto-mas/ui'

defineProps<{
  enabled: boolean
  disabled?: boolean
  t: (key: string) => string
}>()
const emit = defineEmits<{ change: [enabled: boolean] }>()
</script>

<template>
  <SwitchTile
    :title="t('mss.activityFirst')"
    :description="t('mss.activityFirstHint')"
    :checked="enabled"
    :disabled="disabled"
    @change="(checked: boolean) => emit('change', checked)"
  />
</template>
