<template>
  <a-button size="small" :disabled="disabled || userLoading || shellLoading" @click="openDialog">
    <template #icon>
      <ImportOutlined />
    </template>
    {{ t('configImport') }}
  </a-button>

  <AppModal
    v-model:open="modalOpen"
    wrap-class-name="mas-plugin-mss_adapter"
    :title="t('configImport')"
    :ok-text="t('apply')"
    :cancel-text="t('cancel')"
    :ok-disabled="!canApply"
    :submitting="applying"
    @ok="apply"
  >
    <a-segmented
      v-model:value="sourceKind"
      block
      class="queue-import-switch"
      :options="sourceKindOptions"
      @change="autoPick = false"
    />

    <template v-if="sourceKind === 'users'">
      <a-spin :spinning="userLoading" :class="{ 'queue-import-spin': userLoading }">
        <a-radio-group
          v-if="userCandidates.length > 0"
          v-model:value="pickedUserId"
          :name="userGroupName"
          class="queue-import-users"
          role="radiogroup"
          :aria-label="t('otherUsers')"
        >
          <a-radio
            v-for="candidate in userCandidates"
            :key="candidate.userId"
            :value="candidate.userId"
            class="queue-import-user"
            :class="{ 'queue-import-user-selected': pickedUserId === candidate.userId }"
          >
            <div class="queue-import-user-head">
              <span class="queue-import-user-name">{{ candidate.name }}</span>
              <span class="queue-import-user-count">
                {{ t('taskCount', { count: candidate.chips.length }) }}
              </span>
              <span v-if="candidate.invalidCount > 0" class="queue-invalid-tag">
                {{ t('invalidCount', { count: candidate.invalidCount }) }}
              </span>
              <span v-if="candidate.passwordCount > 0" class="queue-password-tag">
                {{ t('passwordCount', { count: candidate.passwordCount }) }}
              </span>
            </div>
            <MaaFWQueueChips :chips="candidate.chips" />
          </a-radio>
        </a-radio-group>
        <NoData
          v-else-if="!userLoading"
          class="shell-queue-import-empty"
          :description="t('noOtherUsers')"
        />
      </a-spin>
    </template>

    <template v-else>
      <div class="shell-queue-import-source">
        <span class="shell-queue-import-dir" :title="shownDir">
          {{ t('shellDirectory', { dir: shownDir }) }}
        </span>
        <a-button type="link" size="small" :disabled="shellLoading || applying" @click="pickDirectory">
          {{ t('chooseDirectory') }}
        </a-button>
      </div>

      <a-spin :spinning="shellLoading" :class="{ 'queue-import-spin': shellLoading }">
        <a-select
          v-if="instances.length > 0"
          v-bind="selectPopup"
          v-model:value="picked"
          class="shell-queue-import-select"
          :options="instanceOptions"
        />
        <NoData
          v-else-if="!shellLoading"
          class="shell-queue-import-empty"
          :description="t('noShell')"
        />
      </a-spin>
    </template>

    <a-alert type="warning" show-icon :message="t('confirmReplace')" />
  </AppModal>
</template>

<script setup lang="ts">
import { selectPopup } from '../../shared/popup'
import type { PluginPanelContext } from '@auto-mas/host'
import { useOperationFeedback } from '../../shared/operationFeedback'
import { panelTranslator } from '../../shared/translatePanel'
import { requestEditor } from '../../shared/requestEditor'
import { computed, ref, shallowRef, useId } from 'vue'
import { ImportOutlined } from '@ant-design/icons-vue'
import { AppModal, NoData } from '@auto-mas/ui'
import type {
  MaaFWInterfacePreviewData,
  MaaFWShellInstanceImportItem,
  MaaFWShellInstanceItem,
  MaaFWTaskSnapshot,
} from '../../shared/types'
import { describeMaaFWQueueSource, type MaaFWQueueSourceContext } from './maafwQueueSource'
import { normalizeTaskSnapshot } from './maafwTaskSnapshot'
import MaaFWQueueChips from './MaaFWQueueChips.vue'

const props = defineProps<{
  panel: PluginPanelContext
  preview: MaaFWInterfacePreviewData
  sourceContext: MaaFWQueueSourceContext
  replace: (source: ReturnType<typeof describeMaaFWQueueSource>) => Promise<boolean>
}>()
const emit = defineEmits<{
  imported: [snapshot: MaaFWTaskSnapshot, maskedGlobalInputs: Record<string, string[]>]
}>()

type SourceKind = 'users' | 'shell'
type UserQueue = { id: string; name: string; snapshot: MaaFWTaskSnapshot }
const { panel } = props
const t = panelTranslator(panel)
const { disabled, working: applying, run, report } = useOperationFeedback()
const userGroupName = useId()
const modalOpen = ref(false)
const sourceKind = ref<SourceKind>('users')
const pickedUserId = ref('')
const picked = ref('')
const pickedDir = ref<string>()
const userLoading = ref(false)
const shellLoading = ref(false)
const userQueues = shallowRef<UserQueue[]>([])
const instances = shallowRef<MaaFWShellInstanceItem[]>([])
let autoPick = true

const sourceKindOptions = computed(() => [
  { value: 'users', label: t('otherUsers') },
  { value: 'shell', label: t('shellSource') },
])
const userCandidates = computed(() =>
  userQueues.value.map(({ id, name, snapshot }) => ({
    userId: id,
    name,
    ...describeMaaFWQueueSource(
      normalizeTaskSnapshot(snapshot, props.preview, { keepMissing: true }),
      props.sourceContext
    ),
  })).filter(candidate => candidate.chips.length > 0)
)
const pickedUser = computed(() => userCandidates.value.find(item => item.userId === pickedUserId.value))
const canApply = computed(() => !disabled.value && (sourceKind.value === 'users'
  ? Boolean(pickedUser.value?.entries.length)
  : Boolean(picked.value) && !shellLoading.value))
const shownDir = computed(() => pickedDir.value || instances.value[0]?.sourceDir || t('shellDefaultDirectory'))
const instanceOptions = computed(() => instances.value.map(item => ({
  value: item.id,
  label: [
    item.name,
    item.source,
    item.active ? t('shellActive') : '',
    t('taskCount', { count: item.taskCount ?? 0 }),
  ].filter(Boolean).join(' · '),
})))

function loadUsers() {
  userLoading.value = true
  userQueues.value = []
  return requestEditor<UserQueue[]>(panel, 'GET', '/queues')
    .then(data => { userQueues.value = data })
    .catch(report)
    .finally(() => { userLoading.value = false })
}

function scanShell(path?: string) {
  shellLoading.value = true
  return requestEditor<{ data: MaaFWShellInstanceItem[] }>(panel, 'POST', '/shell', { path })
    .then(({ data }) => {
      pickedDir.value = path
      instances.value = data
      picked.value = (data.find(item => item.active) || data[0])?.id ?? ''
    })
    .catch(report)
    .finally(() => { shellLoading.value = false })
}

async function openDialog() {
  modalOpen.value = true
  sourceKind.value = 'users'
  pickedUserId.value = ''
  pickedDir.value = undefined
  instances.value = []
  picked.value = ''
  autoPick = true
  await Promise.all([loadUsers(), scanShell()])
  if (autoPick && !userCandidates.value.some(item => item.entries.length) && instances.value.length) {
    sourceKind.value = 'shell'
  }
}

async function pickDirectory() {
  const picked = await panel.pickPath({ mode: 'folder', defaultPath: pickedDir.value }).catch(report)
  const path = picked?.path
  if (path) await scanShell(path)
}

function apply() {
  if (!canApply.value) return
  return run(async () => {
    if (sourceKind.value === 'users') {
      const candidate = pickedUser.value
      if (candidate && await props.replace(candidate)) modalOpen.value = false
      return
    }
    if (!((await panel.confirm({ message: t('confirmReplace') })).confirmed)) return
    const { data } = await requestEditor<{
      data: {
        result: MaaFWShellInstanceImportItem
        snapshot?: MaaFWTaskSnapshot | null
        maskedGlobalInputs: Record<string, string[]>
      }
    }>(panel, 'POST', '/shell/apply', { instance: picked.value, path: pickedDir.value })
    if (!data.result.success || !data.snapshot) {
      throw new Error(data.result.error || t('shellFailed'))
    }
    emit('imported', data.snapshot, data.maskedGlobalInputs)
    modalOpen.value = false
    panel.notify('success', t('shellImportDone', { count: data.result.importedTaskCount ?? 0 }))
    if (data.result.skipped?.length) {
      panel.notify('warning', t('shellImportSkipped', { list: data.result.skipped.join('、') }))
    }
  })
}
</script>

<style scoped>
.shell-queue-import-source {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 8px;
}

.shell-queue-import-dir {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
  color: var(--ant-color-text-secondary);
}

.shell-queue-import-select {
  width: 100%;
  margin-bottom: 12px;
}

.shell-queue-import-empty {
  margin-bottom: 12px;
}

.queue-import-switch {
  margin-bottom: 12px;
}

/* 读用户列表 / 外壳实例时还没有内容，留出转圈的位置 */
.queue-import-spin {
  display: block;
  min-height: 64px;
}

.queue-import-users {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 12px;
}

.queue-import-user {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-inline-end: 0;
  padding: 12px;
  border: 1px solid var(--ant-color-border-secondary);
  border-radius: 8px;
  background: var(--ant-color-bg-container);
  cursor: pointer;
  transition:
    border-color 0.2s ease,
    background-color 0.2s ease;
}

.queue-import-users .queue-import-user :deep(.ant-radio + span) {
  flex: 1;
  min-width: 0;
}

.queue-import-user:hover {
  border-color: var(--ant-color-primary-hover);
}

.queue-import-user-selected,
.queue-import-user-selected:hover {
  border-color: var(--ant-color-primary);
  background: var(--ant-color-primary-bg);
}

.queue-import-user-head {
  margin-bottom: 8px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.queue-import-user-name {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--ant-color-text);
  font-weight: 600;
}

.queue-import-user-count {
  color: var(--ant-color-text-secondary);
  font-size: 13px;
}

/* 「N 个不可用」：虚线灰标签 */
.queue-invalid-tag {
  flex: none;
  padding: 0 7px;
  border: 1px dashed var(--ant-color-border);
  border-radius: 4px;
  color: var(--ant-color-text-secondary);
  font-size: 12px;
  line-height: 20px;
  white-space: nowrap;
}

/* 「N 项密码需重填」：警告色标签 */
.queue-password-tag {
  flex: none;
  padding: 0 7px;
  border: 1px solid var(--ant-color-warning-border);
  border-radius: 4px;
  background: var(--ant-color-warning-bg);
  color: var(--ant-color-warning-text);
  font-size: 12px;
  line-height: 20px;
  white-space: nowrap;
}
</style>
