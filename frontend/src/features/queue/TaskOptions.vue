<script setup lang="ts">
import type { PluginPanelContext } from '@auto-mas/host'
import { useOperationFeedback } from '../../shared/operationFeedback'
import { panelTranslator } from '../../shared/translatePanel'
import { computed, ref } from 'vue'
import { NoData } from '@auto-mas/ui'
import MaaFWDescriptionView from './MaaFWDescriptionView.vue'
import MaaFWOptionCaseLabel from './MaaFWOptionCaseLabel.vue'
import MaaFWOptionNotes from './MaaFWOptionNotes.vue'
import { queueImageUrl } from './queueImageUrl'
import { isCheckboxCaseLocked } from './maafwOptionConstraints'
import {
  activeMaaFWNestedOptionGroups,
  checkMaaFWInputValue,
  effectiveMaaFWInputFieldValue,
  isMaaFWBooleanInput,
  isMaaFWIntegerInput,
  isMaaFWDecimalInput,
  isMaaFWChoiceOption,
  isMaaFWOptionActiveFor,
  isMaaFWTruthyInputText,
  maafwInputPathKind,
  resolveMaaFWCheckboxValue,
  resolveMaaFWChoiceValue,
  storedMaaFWInputFieldValue,
} from './maafwOptionValues'
import type { MaaFWOptionInfo, MaaFWOptionInputInfo, MaaFWTaskOptionValue } from '../../shared/types'

type Values = Record<string, MaaFWTaskOptionValue>
const props = defineProps<{
  panel: PluginPanelContext
  options: readonly MaaFWOptionInfo[]
  names: readonly string[]
  controller: string
  resource: string
  basePath: string
  values: Values
  save: (values: Values) => Promise<void>
  lineage?: string[]
}>()

const { panel } = props
const { run, disabled } = useOperationFeedback()
const t = panelTranslator(panel)
const searchQuery = ref('')
const inputDrafts = ref<Record<string, string>>({})
const passwordDrafts = ref<Record<string, string>>({})

const optionByName = computed(() => new Map(props.options.map(option => [option.name, option])))

const directOptions = computed(() => {
  const seen = new Set<string>()
  const result: MaaFWOptionInfo[] = []
  for (const name of props.names) {
    const option = optionByName.value.get(name)
    if (
      !option ||
      seen.has(name) ||
      props.lineage?.includes(name) ||
      !isMaaFWOptionActiveFor(option, props.controller, props.resource)
    )
      continue
    seen.add(name)
    result.push(option)
  }
  return result
})

const filteredOptions = computed(() => {
  const query = searchQuery.value.trim().toLowerCase()
  if (!query || props.lineage) return directOptions.value
  return directOptions.value.filter(option => {
    const label = (option.label || option.name).toLowerCase()
    const desc = (option.description || '').toLowerCase()
    return label.includes(query) || option.name.toLowerCase().includes(query) || desc.includes(query)
  })
})

const showToolbar = computed(() => !props.lineage && directOptions.value.length >= 6)

const checked = (option: MaaFWOptionInfo) =>
  resolveMaaFWCheckboxValue(option, props.values[option.name])

function saveValue(option: MaaFWOptionInfo, value: MaaFWTaskOptionValue) {
  return props.save({ ...props.values, [option.name]: value })
}

function changeCheckboxGroup(option: MaaFWOptionInfo, selected: unknown) {
  const next = Array.isArray(selected) ? selected.map(String) : []
  const ordered = option.cases.filter(item => next.includes(item.name)).map(item => item.name)
  return run(() => saveValue(option, ordered))
}

function draftKey(optionName: string, fieldName: string) {
  return `${optionName}\0${fieldName}`
}

function fieldValue(option: MaaFWOptionInfo, field: MaaFWOptionInputInfo) {
  const value = effectiveMaaFWInputFieldValue(field, props.values[option.name])
  return field.password || value.startsWith('mas-dpapi:') ? '' : value
}

function currentTextValue(option: MaaFWOptionInfo, field: MaaFWOptionInputInfo) {
  const key = draftKey(option.name, field.name)
  return key in inputDrafts.value ? inputDrafts.value[key] : fieldValue(option, field)
}

function setTextDraft(option: MaaFWOptionInfo, field: MaaFWOptionInputInfo, value: string | number | null) {
  inputDrafts.value = { ...inputDrafts.value, [draftKey(option.name, field.name)]: String(value ?? '') }
}

function currentNumberValue(option: MaaFWOptionInfo, field: MaaFWOptionInputInfo) {
  const value = currentTextValue(option, field)
  return value.trim() && Number.isFinite(Number(value)) ? Number(value) : null
}

function clearTextDraft(option: MaaFWOptionInfo, field: MaaFWOptionInputInfo) {
  const next = { ...inputDrafts.value }
  delete next[draftKey(option.name, field.name)]
  inputDrafts.value = next
}

async function saveField(option: MaaFWOptionInfo, field: MaaFWOptionInputInfo, value: string) {
  const problem = checkMaaFWInputValue(field, value)
  if (problem) throw new Error(field.verifyError || field.patternMsg || t(problem))
  const current = props.values[option.name]
  const fields = typeof current === 'object' && !Array.isArray(current) ? current : {}
  await saveValue(option, { ...fields, [field.name]: value })
}

function commitTextField(option: MaaFWOptionInfo, field: MaaFWOptionInputInfo) {
  const key = draftKey(option.name, field.name)
  if (!(key in inputDrafts.value)) return
  const draft = inputDrafts.value[key]
  if (draft === fieldValue(option, field)) {
    clearTextDraft(option, field)
    return
  }
  return run(async () => {
    await saveField(option, field, draft)
    clearTextDraft(option, field)
  })
}

function commitPasswordField(option: MaaFWOptionInfo, field: MaaFWOptionInputInfo) {
  const key = draftKey(option.name, field.name)
  const draft = passwordDrafts.value[key]
  if (!draft) return
  return run(async () => {
    await saveField(option, field, draft)
    const next = { ...passwordDrafts.value }
    delete next[key]
    passwordDrafts.value = next
  })
}

function pick(option: MaaFWOptionInfo, field: MaaFWOptionInputInfo) {
  return run(async () => {
    const mode = maafwInputPathKind(field)
    if (!mode) return
    const { path } = await panel.pickPath({
      mode: mode === 'directory' ? 'folder' : 'file',
      defaultPath: fieldValue(option, field),
    })
    if (path) {
      await saveField(option, field, path)
      clearTextDraft(option, field)
    }
  })
}

function nestedGroups(option: MaaFWOptionInfo) {
  return activeMaaFWNestedOptionGroups(option, props.values[option.name])
}

const imageUrl = (rawPath?: string | null) => queueImageUrl(rawPath, props.basePath)
</script>

<template>
  <div class="mss-option-editor">
    <div v-if="showToolbar" class="mss-option-toolbar">
      <a-input
        v-model:value="searchQuery"
        allow-clear
        :placeholder="t('searchSettings')"
        class="mss-option-search"
      />
    </div>

    <NoData
      v-if="!filteredOptions.length && (!lineage || searchQuery)"
      class="mss-option-empty"
      :description="searchQuery ? t('noMatchingSettings') : t('noConfigurableOptions')"
    />

    <template v-else>
      <div v-for="option in filteredOptions" :key="option.name" class="mss-option-item">
        <div class="mss-option-label">
          <img v-if="imageUrl(option.icon)" :src="imageUrl(option.icon)" alt="" class="mss-option-icon" />
          {{ option.label || option.name }}
        </div>

        <a-radio-group
          v-if="option.type === 'switch'"
          :value="resolveMaaFWChoiceValue(option, values[option.name])"
          :disabled="disabled"
          class="mss-option-radio-group"
          @change="
            (e: { target: { value: string } }) =>
              run(() => saveValue(option, e.target.value))
          "
        >
          <a-radio v-for="item in option.cases" :key="item.name" :value="item.name">
            <MaaFWOptionCaseLabel :case-item="item" :base-path="basePath" />
          </a-radio>
        </a-radio-group>

        <a-select
          v-else-if="isMaaFWChoiceOption(option)"
          :value="resolveMaaFWChoiceValue(option, values[option.name])"
          :disabled="disabled"
          style="width: 100%"
          :placeholder="t('pleaseChoose')"
          @change="(val: unknown) => run(() => saveValue(option, String(val ?? '')))"
        >
          <a-select-option v-for="item in option.cases" :key="item.name" :value="item.name">
            <MaaFWOptionCaseLabel :case-item="item" :base-path="basePath" />
          </a-select-option>
        </a-select>

        <template v-else-if="option.type === 'checkbox'">
          <a-checkbox-group
            :value="checked(option)"
            :disabled="disabled"
            class="mss-option-checkbox-group"
            @change="(val: unknown) => changeCheckboxGroup(option, val)"
          >
            <a-checkbox
              v-for="item in option.cases"
              :key="item.name"
              :value="item.name"
              :disabled="isCheckboxCaseLocked(option, checked(option), item.name)"
            >
              <MaaFWOptionCaseLabel :case-item="item" :base-path="basePath" />
            </a-checkbox>
          </a-checkbox-group>
        </template>

        <div v-else-if="option.type === 'input'" class="mss-input-grid">
          <a-form-item
            v-for="field in option.inputs"
            :key="field.name"
            class="mss-input-item"
            :class="{ 'mss-input-item-wide': Boolean(field.description) }"
          >
            <template #label>
              <span class="mss-input-label">
                <img v-if="imageUrl(field.icon)" :src="imageUrl(field.icon)" alt="" class="mss-option-icon" />
                {{ field.label || field.name }}
              </span>
            </template>
            <a-switch
              v-if="isMaaFWBooleanInput(field) && !field.password"
              :checked-children="t('yes')"
              :un-checked-children="t('no')"
              :checked="isMaaFWTruthyInputText(fieldValue(option, field))"
              :disabled="disabled"
              @change="
                (val: boolean | string | number) =>
                  run(() => saveField(option, field, String(Boolean(val))))
              "
            />
            <div v-else-if="field.password" class="mss-inline-field">
              <a-input-password
                :value="passwordDrafts[draftKey(option.name, field.name)] ?? ''"
                :disabled="disabled"
                autocomplete="new-password"
                :placeholder="
                  storedMaaFWInputFieldValue(values[option.name], field.name)
                    ? t('configured')
                    : undefined
                "
                @update:value="
                  (val: string) =>
                    (passwordDrafts = { ...passwordDrafts, [draftKey(option.name, field.name)]: val })
                "
                @blur="commitPasswordField(option, field)"
                @press-enter="commitPasswordField(option, field)"
              />
              <a-button
                v-if="storedMaaFWInputFieldValue(values[option.name], field.name)"
                type="link"
                size="small"
                danger
                :disabled="disabled"
                @click="run(() => saveField(option, field, ''))"
              >
                {{ t('clear') }}
              </a-button>
            </div>
            <div v-else-if="maafwInputPathKind(field)" class="mss-inline-field">
              <a-input
                :value="currentTextValue(option, field)"
                :disabled="disabled"
                @update:value="(val: string) => setTextDraft(option, field, val)"
                @blur="commitTextField(option, field)"
                @press-enter="commitTextField(option, field)"
              />
              <a-button :disabled="disabled" @click="pick(option, field)">
                {{ t(maafwInputPathKind(field) === 'file' ? 'chooseFile' : 'chooseFolder') }}
              </a-button>
            </div>
            <a-input-number
              v-else-if="isMaaFWIntegerInput(field) || isMaaFWDecimalInput(field)"
              :value="currentNumberValue(option, field)"
              :precision="isMaaFWIntegerInput(field) ? 0 : undefined"
              :disabled="disabled"
              class="mss-number-input"
              @change="(val: number | string | null) => setTextDraft(option, field, val)"
              @blur="commitTextField(option, field)"
              @press-enter="commitTextField(option, field)"
            />
            <a-input
              v-else
              :placeholder="field.default || field.description || field.name"
              :value="currentTextValue(option, field)"
              :disabled="disabled"
              @update:value="(val: string) => setTextDraft(option, field, val)"
              @blur="commitTextField(option, field)"
              @press-enter="commitTextField(option, field)"
            />
            <MaaFWDescriptionView
              v-if="field.description"
              :content="field.description"
              :base-path="basePath"
              :open-external="panel.openExternal"
              class="mss-input-description"
            />
          </a-form-item>
        </div>
        <a-alert
          v-else
          type="warning"
          show-icon
          :message="t('unsupportedOptionType', { type: option.type })"
        />

        <MaaFWOptionNotes :panel="panel" :option="option" :value="values[option.name]" :base-path="basePath" />

        <div
          v-for="(group, index) in nestedGroups(option)"
          :key="index"
          class="mss-sub-options"
        >
          <TaskOptions
            :panel="panel"
            :options="options"
            :names="group"
            :controller="controller"
            :resource="resource"
            :values="values"
            :save="save"
            :base-path="basePath"
            :lineage="[...(lineage ?? []), option.name]"
          />
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.mss-option-editor {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.mss-option-toolbar {
  display: flex;
  justify-content: flex-end;
}

.mss-option-search {
  max-width: 280px;
}

.mss-option-item {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.mss-option-label,
.mss-input-label {
  display: flex;
  align-items: center;
  gap: 6px;
}

.mss-option-label {
  font-size: 14px;
  font-weight: 600;
  color: var(--ant-color-text);
}

.mss-option-icon {
  width: 18px;
  height: 18px;
  object-fit: contain;
  flex: none;
}

.mss-option-empty {
  padding: 24px;
  border: 1px dashed var(--ant-color-border);
  border-radius: 8px;
}

.mss-input-description {
  margin-top: 8px;
  color: var(--ant-color-text-secondary);
}

.mss-number-input {
  width: 100%;
}

.mss-option-radio-group,
.mss-option-checkbox-group {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
}

.mss-input-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px 16px;
}

.mss-input-item {
  margin-bottom: 0 !important;
}

.mss-input-item-wide {
  grid-column: 1 / -1;
}

.mss-inline-field {
  display: flex;
  align-items: center;
  gap: 8px;
}

.mss-inline-field > .ant-btn {
  flex: none;
}

.mss-sub-options {
  margin-top: 4px;
  margin-left: 16px;
  padding-left: 16px;
  border-left: 2px solid var(--ant-color-border-secondary);
}

@media (max-width: 768px) {
  .mss-option-toolbar {
    justify-content: stretch;
  }

  .mss-option-search {
    max-width: none;
  }

  .mss-input-grid {
    grid-template-columns: 1fr;
  }
}
</style>
