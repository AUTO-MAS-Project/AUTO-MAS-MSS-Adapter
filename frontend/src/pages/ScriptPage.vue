<script setup lang="ts">
import { DeclarativeGroup, GameBindingBlock } from '@auto-mas/blocks'
import type { HostPluginPanelContext } from '../shared/bridge'
import ScriptPanel from '../features/script/ScriptPanel.vue'

defineProps<{ panel: HostPluginPanelContext }>()
</script>

<template>
  <div class="mss-page">
    <ScriptPanel :panel="panel" />
    <GameBindingBlock :panel="panel" />
    <DeclarativeGroup :panel="panel" :groups="['Update']" />
  </div>
</template>

<style scoped>
.mss-page {
  display: flex;
  flex-direction: column;
  gap: 20px;
}
</style>
