<script setup lang="ts">
import { usePanel, type PluginPanelContext } from '@auto-mas/host'
import { DeclarativeGroup } from '@auto-mas/blocks'
import MSSPlanTable from '../features/plan/MSSPlanTable.vue'

const props = defineProps<{ panel: PluginPanelContext }>()
const panel = usePanel(props.panel)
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
