<script setup lang="ts">
import { DeclarativeGroup } from '@auto-mas/blocks'
import type { HostPluginPanelContext } from '../shared/bridge'
import MSSPlanTable from '../features/plan/MSSPlanTable.vue'

defineProps<{ panel: HostPluginPanelContext }>()
</script>

<template>
  <div class="mss-page">
    <DeclarativeGroup :panel="panel" :groups="['Info']" />
    <MSSPlanTable :panel="panel" />
  </div>
</template>

<style scoped>
.mss-page {
  display: flex;
  flex-direction: column;
  gap: 20px;
}
</style>
