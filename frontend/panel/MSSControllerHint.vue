<script setup lang="ts">
defineProps<{ controllerType?: string; t: (key: string) => string }>()
</script>

<template>
  <a-alert
    v-if="controllerType && controllerType !== 'Win32'"
    type="warning"
    show-icon
    :message="t('mss.controllerHint')"
    style="margin-bottom: 16px"
  />
</template>
