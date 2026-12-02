<script setup lang="ts">
import { BasicInfoBlock, NotifyBlock, ScriptHooksBlock } from '@auto-mas/blocks'
import { computed } from 'vue'
import { usePanel, type HostPluginPanelContext } from '../shared/bridge'
import UserPanel from '../features/queue/UserPanel.vue'

const props = defineProps<{ panel: HostPluginPanelContext }>()
const { t } = usePanel(props.panel)
const extraFields = computed(() => [
  { field: 'Id', type: 'text', label: t('accountId'), placeholder: t('localAccountPlaceholder') },
  { field: 'Password', type: 'password', placeholder: t('localAccountPlaceholder') },
])
</script>

<template>
  <div class="mss-page">
    <BasicInfoBlock :panel="panel" :extra-fields="extraFields" />
    <UserPanel :panel="panel" />
    <ScriptHooksBlock :panel="panel" />
    <NotifyBlock :panel="panel" />
  </div>
</template>

<style scoped>
.mss-page {
  display: flex;
  flex-direction: column;
  gap: 20px;
}
</style>
