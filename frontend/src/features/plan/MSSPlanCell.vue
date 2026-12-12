<script setup lang="ts">
import { selectPopup } from '../../shared/popup'
import { ref, watch } from 'vue'
import { difficultyLimit, type PlanKey } from './planSlots'

const props = defineProps<{
  field: keyof PlanKey
  slotValue: PlanKey
  stages: string[]
  label: string
  disabled: boolean
}>()
const emit = defineEmits<{ change: [patch: Partial<PlanKey>] }>()

const fightTimesDraft = ref<number | null>(props.slotValue.FightTimes)
watch(
  () => props.slotValue.FightTimes,
  next => {
    fightTimesDraft.value = next
  }
)

function changeStage(stage: string) {
  emit('change', {
    TribulationStage: stage,
    Difficulty: Math.min(props.slotValue.Difficulty, difficultyLimit(stage)),
  })
}

function commitFightTimes() {
  const val = fightTimesDraft.value
  if (typeof val !== 'number' || Number.isNaN(val)) {
    fightTimesDraft.value = props.slotValue.FightTimes
    return
  }
  const clamped = Math.min(99, Math.max(1, Math.trunc(val)))
  fightTimesDraft.value = clamped
  if (clamped !== props.slotValue.FightTimes) {
    emit('change', { FightTimes: clamped })
  }
}
</script>

<template>
  <a-select
    v-if="field === 'TribulationStage'"
    v-bind="selectPopup"
    size="large"
    :value="slotValue.TribulationStage"
    :disabled="disabled"
    :aria-label="label"
    style="width: 100%; min-width: 132px"
    @change="(val: unknown) => changeStage(String(val ?? ''))"
  >
    <a-select-option v-for="stage in stages" :key="stage" :value="stage">
      {{ stage.slice(stage.indexOf('-') + 1) }}
    </a-select-option>
  </a-select>

  <a-select
    v-else-if="field === 'Difficulty'"
    v-bind="selectPopup"
    size="large"
    :value="slotValue.Difficulty"
    :disabled="disabled || slotValue.SkipDifficulty"
    :aria-label="label"
    style="width: 100%; min-width: 88px"
    @change="(val: unknown) => emit('change', { Difficulty: Number(val) })"
  >
    <a-select-option v-for="level in difficultyLimit(slotValue.TribulationStage)" :key="level" :value="level">
      {{ level }}
    </a-select-option>
  </a-select>

  <a-input-number
    v-else-if="field === 'FightTimes'"
    v-model:value="fightTimesDraft"
    size="large"
    :min="1"
    :max="99"
    :precision="0"
    :disabled="disabled || slotValue.ConsumeAllEnergy"
    :aria-label="label"
    style="width: 100%; min-width: 88px"
    @blur="commitFightTimes"
    @press-enter="commitFightTimes"
  />

  <a-switch
    v-else
    :checked="Boolean(slotValue[field])"
    :disabled="disabled"
    :aria-label="label"
    @change="(checked: boolean | string | number) => emit('change', { [field]: Boolean(checked) })"
  />
</template>
