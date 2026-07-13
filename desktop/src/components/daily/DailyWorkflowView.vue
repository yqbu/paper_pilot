<script setup lang="ts">
import { computed, shallowRef } from 'vue'
import {
  configPrefix,
  createAction,
  dailyStepOptions,
  optionalNumberArgs,
  optionalTextArgs,
  selectionFromIds,
  splitInputList,
  withConfig,
} from '../../commands/commandCatalog'
import CliCommandPanel from '../commands/CliCommandPanel.vue'
import type { CliCommandAction, SnapshotStats } from '../../types/paperPilot'

interface Props {
  date: string
  projectDir: string
  selectedPaperIds: string[]
  stats: SnapshotStats
}

const props = defineProps<Props>()
const emit = defineEmits<{
  reload: []
}>()

const configPath = shallowRef('config.yaml')
const steps = shallowRef(['recommend', 'status', 'index', 'report'])
const ingestSource = shallowRef<'manual' | 'imap'>('manual')
const manualFile = shallowRef('')
const ingestLimit = shallowRef<number | null>(null)
const mailLimit = shallowRef(50)
const skipExistingRecommendation = shallowRef(true)
const forceRecommend = shallowRef(false)
const forceIndex = shallowRef(false)
const reviewSelect = shallowRef('high')
const forceReview = shallowRef(false)
const manualIds = shallowRef('')

const selectedOrManualIds = computed(() => {
  const typedIds = splitInputList(manualIds.value)
  return typedIds.length > 0 ? typedIds : props.selectedPaperIds
})

const dailyNeedsManualFile = computed(() => (
  steps.value.includes('ingest') && ingestSource.value === 'manual' && manualFile.value.trim().length === 0
))

const dailyActions = computed<CliCommandAction[]>(() => {
  const dailyArgs = withConfig([
    '--date',
    props.date,
    '--steps',
    steps.value.join(','),
    '--source',
    ingestSource.value,
    ...optionalTextArgs('--file', manualFile.value),
    ...optionalNumberArgs('--limit', ingestLimit.value),
    ...optionalNumberArgs('--mail-limit', mailLimit.value),
    ...(skipExistingRecommendation.value ? ['--skip-existing-recommendation'] : []),
    ...(forceRecommend.value ? ['--force-recommend'] : []),
    ...(forceIndex.value ? ['--force-index'] : []),
  ], configPath.value)

  return [
    createAction({
      id: 'daily-run',
      label: '运行每日流程',
      description: '串联选中的 daily 步骤, 但不会自动执行交互式 review.',
      command: 'daily',
      args: dailyArgs,
      variant: 'primary',
      disabled: steps.value.length === 0 || dailyNeedsManualFile.value,
      disabledReason: steps.value.length === 0 ? '至少选择一个 daily 步骤' : 'manual ingest 需要邮件文本文件路径',
    }),
    createAction({
      id: 'recommend-run',
      label: '生成推荐',
      description: '只运行 recommend, 适合导入后重新生成当天推荐.',
      command: 'recommend',
      args: withConfig(['--date', props.date], configPath.value),
      variant: 'success',
    }),
    createAction({
      id: 'status-run',
      label: '查看状态',
      description: '输出当天 recommended, selected, summarized, indexed 等状态.',
      command: 'status',
      args: withConfig(['--date', props.date], configPath.value),
      variant: 'info',
    }),
    createAction({
      id: 'index-date',
      label: '按日期构建索引',
      description: '为当天论文构建本地检索索引, 已存在索引默认跳过.',
      command: 'index',
      args: withConfig([
        '--date',
        props.date,
        ...(forceIndex.value ? ['--force-index'] : []),
      ], configPath.value),
      variant: 'warning',
    }),
  ]
})

const reviewActions = computed<CliCommandAction[]>(() => {
  const ids = selectedOrManualIds.value
  return [
    createAction({
      id: 'review-select',
      label: '半自动 review',
      description: '使用 --select 和 --yes 非交互选择论文并批量总结, 不自动写主观反馈.',
      command: 'review',
      args: withConfig([
        '--date',
        props.date,
        '--select',
        selectionFromIds(ids, reviewSelect.value),
        '--yes',
        ...(forceReview.value ? ['--force'] : []),
      ], configPath.value),
      variant: 'success',
    }),
    createAction({
      id: 'summarize-selected',
      label: '总结指定论文',
      description: '直接调用 summarize, 适合手动补齐单篇或多篇 summary.',
      command: 'summarize',
      args: [
        ...configPrefix(configPath.value),
        ...ids,
        ...(forceReview.value ? ['--force'] : []),
      ],
      variant: 'primary',
      disabled: ids.length === 0,
      disabledReason: '请选择论文或输入 arXiv ID',
    }),
  ]
})
</script>

<template>
  <section class="daily-view">
    <div class="page-heading">
      <div>
        <h2 class="page-title">每日流程</h2>
        <p class="page-meta">把常用 CLI 串成可点选步骤, 当前日期 {{ date }}</p>
      </div>
    </div>

    <div class="metric-grid">
      <div class="metric-card">
        <p class="metric-label">推荐</p>
        <p class="metric-value">{{ stats.recommendationCount }}</p>
      </div>
      <div class="metric-card">
        <p class="metric-label">已总结</p>
        <p class="metric-value">{{ stats.summarizedCount }}</p>
      </div>
      <div class="metric-card">
        <p class="metric-label">已索引</p>
        <p class="metric-value">{{ stats.indexedCount }}</p>
      </div>
      <div class="metric-card">
        <p class="metric-label">选中论文</p>
        <p class="metric-value">{{ selectedPaperIds.length }}</p>
      </div>
    </div>

    <div class="workflow-grid">
      <div class="panel">
        <h3 class="panel-title">daily 参数</h3>
        <ElForm label-position="top">
          <ElFormItem label="步骤">
            <ElCheckboxGroup v-model="steps">
              <ElCheckboxButton
                v-for="item in dailyStepOptions"
                :key="item.value"
                :label="item.value"
              >
                {{ item.label }}
              </ElCheckboxButton>
            </ElCheckboxGroup>
          </ElFormItem>
          <ElFormItem label="ingest 来源">
            <ElRadioGroup v-model="ingestSource">
              <ElRadioButton label="manual">manual</ElRadioButton>
              <ElRadioButton label="imap">imap</ElRadioButton>
            </ElRadioGroup>
          </ElFormItem>
          <ElFormItem label="手动邮件文本路径">
            <ElInput
              v-model="manualFile"
              placeholder="data/emails/raw/example.txt"
              :disabled="ingestSource !== 'manual'"
            />
          </ElFormItem>
          <div class="compact-form-row">
            <ElFormItem label="导入论文上限">
              <ElInputNumber v-model="ingestLimit" :min="1" :max="200" controls-position="right" />
            </ElFormItem>
            <ElFormItem label="IMAP 邮件检查数">
              <ElInputNumber v-model="mailLimit" :min="1" :max="500" controls-position="right" />
            </ElFormItem>
          </div>
          <div class="toggle-row">
            <ElCheckbox v-model="skipExistingRecommendation">跳过已有推荐</ElCheckbox>
            <ElCheckbox v-model="forceRecommend">强制重建推荐</ElCheckbox>
            <ElCheckbox v-model="forceIndex">强制重建索引</ElCheckbox>
          </div>
        </ElForm>
      </div>

      <div class="panel">
        <h3 class="panel-title">review 和 summarize 参数</h3>
        <ElForm label-position="top">
          <ElFormItem label="review 选择器">
            <ElInput v-model="reviewSelect" placeholder="high, summarized, 或 arXiv ID 列表" />
          </ElFormItem>
          <ElFormItem label="手动 arXiv ID">
            <ElInput
              v-model="manualIds"
              type="textarea"
              :rows="4"
              placeholder="留空时使用每日论文列表中勾选的 ID"
            />
          </ElFormItem>
          <ElCheckbox v-model="forceReview">强制重建 summary</ElCheckbox>
        </ElForm>
      </div>
    </div>

    <CliCommandPanel
      title="每日准备动作"
      :project-dir="projectDir"
      :actions="dailyActions"
      @finished="emit('reload')"
    />

    <CliCommandPanel
      title="阅读处理动作"
      :project-dir="projectDir"
      :actions="reviewActions"
      @finished="emit('reload')"
    />
  </section>
</template>

<style scoped>
.daily-view {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.workflow-grid {
  display: grid;
  grid-template-columns: minmax(420px, 1fr) minmax(420px, 1fr);
  gap: 16px;
}

.compact-form-row {
  display: grid;
  grid-template-columns: repeat(2, minmax(160px, 1fr));
  gap: 12px;
}

.toggle-row {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}
</style>
