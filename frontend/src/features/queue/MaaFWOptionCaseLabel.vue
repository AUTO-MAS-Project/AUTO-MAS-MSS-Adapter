<template>
  <span class="case-label">
    <img
      v-if="iconUrl"
      :src="iconUrl"
      alt=""
      width="16"
      height="16"
      class="case-icon"
    />
    <span>{{ caseItem.label || caseItem.name }}</span>
  </span>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { queueImageUrl } from './queueImageUrl'
import type { MaaFWOptionCaseInfo } from '../../shared/types'

const props = defineProps<{
  caseItem: MaaFWOptionCaseInfo
  basePath: string
}>()

const iconUrl = computed(() => queueImageUrl(props.caseItem.icon, props.basePath))
</script>

<style scoped>
.case-label {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.case-icon {
  width: 16px;
  height: 16px;
  object-fit: contain;
  flex: 0 0 auto;
}
</style>
