<template>
  <AppModal
    v-model:open="openModel"
    wrap-class-name="mas-plugin-mss_adapter"
    :title="t('queueTemplate')"
    footer="none"
    :width="720"
    class="preset-template-modal"
  >
    <div class="queue-template-toolbar">
      <a-segmented
        v-if="presetTemplates.length > 0"
        v-model:value="activeTab"
        :options="tabOptions"
      />
      <a-button
        v-if="activeTab === 'mine'"
        type="dashed"
        class="queue-template-save-button"
        :disabled="disabled || draft.length === 0"
        @click="openSaveDialog"
      >
        <template #icon>
          <PlusOutlined />
        </template>
        {{ t('saveTemplate') }}
      </a-button>
    </div>

    <template v-if="activeTab === 'mine'">
      <div v-if="queueTemplates.length > 0" class="preset-section-modal">
        <MaaFWQueueCard
          v-for="template in queueTemplates"
          :key="template.name"
          kind="template"
          :title="template.name"
          :task-count="template.chips.length"
          :invalid-count="template.invalidCount"
          :chips="template.chips"
        >
          <template #actions>
            <a-button
              type="primary"
              :disabled="disabled || template.entries.length === 0"
              @click="emit('applyQueueTemplate', template.name)"
            >
              {{ t('apply') }}
            </a-button>
            <a-dropdown v-bind="dropdownPopup" :trigger="['click']">
              <a-button :disabled="disabled" :aria-label="t('more')">
                <template #icon>
                  <EllipsisOutlined />
                </template>
              </a-button>
              <template #overlay>
                <a-menu>
                  <a-menu-item key="rename" @click="openRenameDialog(template.name)">
                    {{ t('rename') }}
                  </a-menu-item>
                  <a-menu-item key="delete" danger @click="confirmDelete(template.name)">
                    {{ t('remove') }}
                  </a-menu-item>
                </a-menu>
              </template>
            </a-dropdown>
          </template>
        </MaaFWQueueCard>
      </div>
      <NoData v-else :description="t('noTemplates')" />
    </template>

    <div v-else class="preset-section-modal">
      <MaaFWQueueCard
        v-for="template in presetTemplates"
        :key="template.preset.name"
        kind="preset"
        :title="template.preset.label || template.preset.name"
        :description="template.preset.description"
        :chips="template.chips"
        :disabled="template.unavailable"
      >
        <template #actions>
          <a-tooltip
            v-if="template.unavailable"
            :title="t('presetUnavailable')"
          >
            <span class="preset-apply-disabled">
              <a-button type="primary" disabled>{{ t('apply') }}</a-button>
            </span>
          </a-tooltip>
          <a-button
            v-else
            type="primary"
            :disabled="disabled"
            @click="emit('applyPresetTemplate', template.preset.name)"
          >
            {{ t('apply') }}
          </a-button>
        </template>
      </MaaFWQueueCard>
    </div>
  </AppModal>

  <AppModal
    v-model:open="nameDialogOpen"
    wrap-class-name="mas-plugin-mss_adapter"
    size="sm"
    layer="nested"
    :title="
      nameDialogMode === 'save'
        ? t('saveTemplate')
        : t('rename')
    "
    :ok-text="t('save')"
    :cancel-text="t('cancel')"
    :ok-disabled="!canSubmitName"
    :submitting="working"
    @ok="submitName"
  >
    <div class="queue-template-name-label">{{ t('templateName') }}</div>
    <a-input
      v-model:value="nameDraft"
      :disabled="disabled"
      :status="nameProblem === 'duplicate' ? 'error' : undefined"
      @press-enter="submitName"
    />
    <div v-if="nameProblem === 'duplicate'" class="queue-template-name-error">
      {{ t('invalidTemplateName') }}
    </div>
    <template v-if="nameDialogMode === 'save'">
      <div class="queue-template-draft-title">
        {{ t('currentTaskCount', { count: draft.length }) }}
      </div>
      <MaaFWQueueChips :chips="draft" />
    </template>
  </AppModal>
</template>

<script setup lang="ts">
import { dropdownPopup } from '../../shared/popup'
import { panelTranslator } from '../../shared/translatePanel'
import type { PluginPanelContext } from '@auto-mas/host'
import { useOperationFeedback } from '../../shared/operationFeedback'
import { computed, ref, watch } from 'vue'
import { AppModal, NoData } from '@auto-mas/ui'
import { EllipsisOutlined, PlusOutlined } from '@ant-design/icons-vue'
import type { MaaFWQueueSourceChip } from './maafwQueueSource'
import { checkMaaFWQueueTemplateName } from './maafwQueueTemplates'
import type { MaaFWQueueTemplateView } from './maafwQueueTemplates'
import type { MaaFWPresetTemplateView } from './maafwPresetQueue'
import MaaFWQueueCard from './MaaFWQueueCard.vue'
import MaaFWQueueChips from './MaaFWQueueChips.vue'

/**
 * 「模板」弹窗：「我的模板」（本脚本的自定义模板，存 / 套用 / 重命名 / 删除）与「项目预设」
 * （interface 自带的 preset）。这里只管显示与交回动作，读写模板与替换队列都由页面做。
 */

const props = defineProps<{
  panel: PluginPanelContext
  open: boolean
  queueTemplates: MaaFWQueueTemplateView[]
  presetTemplates: MaaFWPresetTemplateView[]
  /** 「存为模板」要存的任务（当前队列去掉虚影与受管任务） */
  draft: MaaFWQueueSourceChip[]
  saveTemplate: (name: string) => Promise<void>
  renameTemplate: (name: string, nextName: string) => Promise<void>
}>()
const { run, disabled, working } = useOperationFeedback()

const emit = defineEmits<{
  'update:open': [value: boolean]
  applyPresetTemplate: [presetName: string]
  applyQueueTemplate: [name: string]
  deleteQueueTemplate: [name: string]
}>()

type TemplateTab = 'mine' | 'presets'

const t = panelTranslator(props.panel)

const openModel = computed({
  get: () => props.open,
  set: value => emit('update:open', value),
})

const activeTab = ref<TemplateTab>('mine')
const tabOptions = computed(() => [
  { value: 'mine', label: t('myTemplates') },
  { value: 'presets', label: t('presets') },
])

// 每次打开都回到「我的模板」；项目预设没了（换了 interface）也退回去
watch(
  () => [props.open, props.presetTemplates.length] as const,
  ([open, presetCount], previous) => {
    if ((open && !previous?.[0]) || presetCount === 0) activeTab.value = 'mine'
  }
)

const nameDialogOpen = ref(false)
const nameDialogMode = ref<'save' | 'rename'>('save')
const nameDraft = ref('')
/** 重命名时的原名：改回原名不算重名 */
const renamingName = ref('')

const nameProblem = computed(() =>
  checkMaaFWQueueTemplateName(
    nameDraft.value,
    props.queueTemplates.map(item => item.name),
    nameDialogMode.value === 'rename' ? renamingName.value : undefined
  )
)

const canSubmitName = computed(() => {
  if (disabled.value || nameProblem.value) return false
  if (nameDialogMode.value === 'save') return props.draft.length > 0
  return nameDraft.value.trim() !== renamingName.value
})

const openSaveDialog = () => {
  nameDialogMode.value = 'save'
  nameDraft.value = ''
  renamingName.value = ''
  nameDialogOpen.value = true
}

const openRenameDialog = (name: string) => {
  nameDialogMode.value = 'rename'
  nameDraft.value = name
  renamingName.value = name
  nameDialogOpen.value = true
}

const submitName = () => {
  if (!canSubmitName.value) return
  const name = nameDraft.value.trim()
  return run(async () => {
    if (nameDialogMode.value === 'save') await props.saveTemplate(name)
    else await props.renameTemplate(renamingName.value, name)
    nameDialogOpen.value = false
  })
}

const confirmDelete = async (name: string) => {
  if ((await props.panel.confirm({ message: t('confirmRemoveTemplate'), danger: true })).confirmed) {
    emit('deleteQueueTemplate', name)
  }
}
</script>

<style scoped>
.queue-template-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 12px;
}

.queue-template-save-button {
  margin-left: auto;
}

/* 禁用的按钮收不到鼠标事件：提示挂在外层 span 上 */
.preset-apply-disabled {
  display: inline-block;
  cursor: not-allowed;
}

.preset-apply-disabled :deep(.ant-btn) {
  pointer-events: none;
}

.preset-section-modal {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.queue-template-name-label {
  margin-bottom: 8px;
  color: var(--ant-color-text);
}

.queue-template-name-error {
  margin-top: 4px;
  color: var(--ant-color-error);
  font-size: 13px;
}

.queue-template-draft-title {
  margin: 16px 0 8px;
  color: var(--ant-color-text-secondary);
  font-size: 13px;
}
</style>
