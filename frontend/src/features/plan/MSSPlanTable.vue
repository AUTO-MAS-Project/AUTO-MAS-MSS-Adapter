<script setup lang="ts">
import type { PluginPanelChange, PluginPanelContext } from '@auto-mas/host'
import { provideOperationFeedback } from '../../shared/operationFeedback'
import { panelTranslator } from '../../shared/translatePanel'
import { requestEditor } from '../../shared/requestEditor'
import { requireSaved } from '../../shared/requireSaved'
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { ReloadOutlined } from '@ant-design/icons-vue'
import { SectionCard } from '@auto-mas/ui'
import MSSPlanCell from './MSSPlanCell.vue'
import { difficultyLimit, fields, planGroups, type PlanContext, type PlanKey } from './planSlots'

const props = defineProps<{ panel: PluginPanelContext }>()
const { panel } = props
const t = panelTranslator(panel)
const { disabled, error, report, working, run } = provideOperationFeedback(
  () => panel.locked.value || panel.busy.value,
  message => panel.notify('error', message)
)
const { values: config } = panel

const context = shallowRef<PlanContext>()
const contextPending = ref(false)
let contextRevision = 0
const view = ref<'config' | 'simple'>('config')
const groups = computed(() => (context.value ? planGroups(context.value) : []))
const rows = computed(() => (view.value === 'config' ? fields : groups.value))
const columns = computed(() => (view.value === 'config' ? groups.value : fields))

function groupLabel(group: string) {
  return group.startsWith('Day') ? `${t('plan.day')} ${group.slice(3)}` : t('plan.' + group)
}

function slotValue(group: string): PlanKey {
  const slot = config.value[group]?.Key as Partial<PlanKey> | undefined
  const stage = slot?.TribulationStage ?? context.value!.stages[0]
  return {
    TribulationStage: stage,
    SkipDifficulty: slot?.SkipDifficulty ?? false,
    Difficulty: Math.min(slot?.Difficulty ?? 1, difficultyLimit(stage)),
    ConsumeAllEnergy: slot?.ConsumeAllEnergy ?? false,
    FightTimes: slot?.FightTimes ?? 1,
  }
}

function canEdit(group: string) {
  return context.value?.mode === 'ALL' ? group === 'ALL' : group !== 'ALL'
}

async function reload() {
  const revision = ++contextRevision
  contextPending.value = true
  try {
    const next = await requestEditor<PlanContext>(panel, 'GET')
    if (revision === contextRevision) context.value = next
  } finally {
    if (revision === contextRevision) contextPending.value = false
  }
}

onMounted(() => void run(reload))

watch(
  () => [panel.configRevision.value, config.value.Info?.Mode, config.value.Info?.RotateDays],
  ([revision], [previousRevision, mode, rotateDays]) => {
    if (revision === previousRevision && (mode !== undefined || rotateDays !== undefined)) {
      void reload().catch(report)
    }
  }
)

const stopReloadListener = panel.onConfigReloaded(() => {
  void reload().catch(report)
})
onBeforeUnmount(() => stopReloadListener())

function edit(group: string, patch: Partial<PlanKey>) {
  return run(async () => {
    // 宿主支持计划槽对象，SDK 的保存类型目前只描述标量。
    const change = { group, field: 'Key', value: { ...slotValue(group), ...patch } }
    requireSaved(await panel.saveConfig([change as unknown as PluginPanelChange], 'commit'))
  })
}

function fieldFor(row: string, column: string) {
  return (view.value === 'config' ? row : column) as keyof PlanKey
}

function groupFor(row: string, column: string) {
  return view.value === 'config' ? column : row
}
</script>

<template>
  <a-form layout="vertical" class="mss-panel">
    <a-alert
      v-if="error"
      type="error"
      show-icon
      closable
      :message="error"
      @close="error = ''"
    >
      <template #action>
        <a-button size="small" :disabled="working" @click="run(reload)">
          {{ t('refreshPreview') }}
        </a-button>
      </template>
    </a-alert>

    <SectionCard variant="plain" :title="t('mss.planMode')">
      <template #actions>
        <a-space wrap>
          <a-radio-group
            v-model:value="view"
            button-style="solid"
            size="small"
            :disabled="disabled || contextPending"
          >
            <a-radio-button value="config">{{ t('plan.config') }}</a-radio-button>
            <a-radio-button value="simple">{{ t('plan.simple') }}</a-radio-button>
          </a-radio-group>
          <a-button
            size="small"
            :disabled="disabled || contextPending"
            :loading="working || contextPending"
            @click="run(reload)"
          >
            <template #icon><ReloadOutlined /></template>
            {{ t('refreshPreview') }}
          </a-button>
        </a-space>
      </template>

      <a-spin v-if="!context && contextPending" />

      <div
        v-else-if="context"
        class="mss-plan-scroll"
        role="region"
        :aria-label="t('plan.config')"
        tabindex="0"
      >
        <table class="mss-plan-table">
          <thead>
            <tr>
              <th scope="col">{{ t(view === 'config' ? 'plan.field' : 'plan.time') }}</th>
              <th v-for="column in columns" :key="column" scope="col">
                {{ view === 'config' ? groupLabel(column) : t('plan.' + column) }}
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in rows" :key="row">
              <th scope="row">{{ view === 'config' ? t('plan.' + row) : groupLabel(row) }}</th>
              <td v-for="column in columns" :key="column">
                <MSSPlanCell
                  :field="fieldFor(row, column)"
                  :slot-value="slotValue(groupFor(row, column))"
                  :stages="context.stages"
                  :label="`${groupLabel(groupFor(row, column))} · ${t('plan.' + fieldFor(row, column))}`"
                  :disabled="disabled || contextPending || !canEdit(groupFor(row, column))"
                  @change="edit(groupFor(row, column), $event)"
                />
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </SectionCard>
  </a-form>
</template>

<style scoped>
.mss-plan-scroll {
  overflow-x: auto;
  border: 1px solid var(--ant-color-border-secondary);
  border-radius: 8px;
  background: var(--ant-color-bg-container);
}

.mss-plan-table {
  width: 100%;
  border-collapse: collapse;
}

.mss-plan-table :is(th, td) {
  min-width: 120px;
  padding: 10px 12px;
  border-bottom: 1px solid var(--ant-color-border-secondary);
  border-right: 1px solid var(--ant-color-border-secondary);
  text-align: center;
  vertical-align: middle;
}

.mss-plan-table :is(th, td):last-child {
  border-right: none;
}

.mss-plan-table tbody tr:last-child :is(th, td) {
  border-bottom: none;
}

.mss-plan-table thead th {
  background: var(--ant-color-fill-quaternary);
  color: var(--ant-color-text);
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
}

.mss-plan-table th:first-child {
  position: sticky;
  left: 0;
  z-index: 1;
  background: var(--ant-color-fill-quaternary);
  color: var(--ant-color-text);
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
}
</style>
