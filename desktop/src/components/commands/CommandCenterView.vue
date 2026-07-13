<script setup lang="ts">
import { computed, shallowRef } from 'vue'
import {
  configPrefix,
  createAction,
  dailyStepOptions,
  optionalNumberArgs,
  optionalTextArgs,
  selectionOptions,
  splitInputList,
  withConfig,
} from '../../commands/commandCatalog'
import CliCommandPanel from './CliCommandPanel.vue'
import type { CliCommandAction } from '../../types/paperPilot'

interface Props {
  date: string
  projectDir: string
  selectedPaperIds: string[]
}

const props = defineProps<Props>()
const emit = defineEmits<{
  reload: []
}>()

const activeSection = shallowRef('setup')
const configPath = shallowRef('config.yaml')
const dataDir = shallowRef('data')
const memoryDir = shallowRef('memory')
const source = shallowRef<'manual' | 'imap'>('manual')
const manualFile = shallowRef('')
const limit = shallowRef<number | null>(null)
const mailLimit = shallowRef(50)
const steps = shallowRef(['recommend', 'status', 'index', 'report'])
const skipExistingRecommendation = shallowRef(true)
const forceRecommend = shallowRef(false)
const forceIndex = shallowRef(false)
const idsText = shallowRef('')
const reviewSelect = shallowRef('high')
const forceSummary = shallowRef(false)
const askPaperId = shallowRef('')
const askQuestion = shallowRef('这篇论文的核心证据是什么?')
const askDateQuestion = shallowRef('这些论文共同使用了哪些证据?')
const askDateSelect = shallowRef('summarized')
const compareIdsText = shallowRef('')
const compareSelect = shallowRef('summarized')
const webEnabled = shallowRef(false)
const feedbackId = shallowRef('')
const feedbackNote = shallowRef('后续继续追踪')
const feedbackDryRun = shallowRef(true)
const feedbackLimit = shallowRef(10)

const typedIds = computed(() => splitInputList(idsText.value))
const selectedOrTypedIds = computed(() => typedIds.value.length > 0 ? typedIds.value : props.selectedPaperIds)
const compareIds = computed(() => splitInputList(compareIdsText.value))
const ingestNeedsFile = computed(() => source.value === 'manual' && manualFile.value.trim().length === 0)

const setupActions = computed<CliCommandAction[]>(() => [
  createAction({
    id: 'center-init',
    label: 'init',
    description: '初始化本地目录, 配置模板和 .env 模板.',
    command: 'init',
    args: [
      ...optionalTextArgs('--config', configPath.value),
      ...optionalTextArgs('--data-dir', dataDir.value),
      ...optionalTextArgs('--memory-dir', memoryDir.value),
    ],
    variant: 'warning',
  }),
  createAction({
    id: 'center-ingest',
    label: 'ingest',
    description: '从 manual 或 imap 导入当天 arXiv 邮件.',
    command: 'ingest',
    args: withConfig([
      '--source',
      source.value,
      '--date',
      props.date,
      ...optionalTextArgs('--file', manualFile.value),
      ...optionalNumberArgs('--limit', limit.value),
      ...optionalNumberArgs('--mail-limit', mailLimit.value),
    ], configPath.value),
    variant: 'primary',
    disabled: ingestNeedsFile.value,
    disabledReason: 'manual 来源需要填写邮件文本文件路径',
  }),
  createAction({
    id: 'center-mailboxes',
    label: 'mailboxes',
    description: '列出邮箱可用文件夹, 用于校验 IMAP 配置.',
    command: 'mailboxes',
    args: withConfig([], configPath.value),
    variant: 'info',
  }),
])

const dataActions = computed<CliCommandAction[]>(() => [
  createAction({
    id: 'center-list',
    label: 'list',
    description: '列出当前日期保存的论文.',
    command: 'list',
    args: withConfig(['--date', props.date], configPath.value),
    variant: 'info',
  }),
  createAction({
    id: 'center-recommend',
    label: 'recommend',
    description: '为当前日期生成推荐 Markdown 和 JSON.',
    command: 'recommend',
    args: withConfig(['--date', props.date], configPath.value),
    variant: 'success',
  }),
  createAction({
    id: 'center-status',
    label: 'status',
    description: '查看当前日期阅读状态.',
    command: 'status',
    args: withConfig(['--date', props.date], configPath.value),
    variant: 'primary',
  }),
  createAction({
    id: 'center-daily',
    label: 'daily',
    description: '执行选中的每日自动化准备步骤.',
    command: 'daily',
    args: withConfig([
      '--date',
      props.date,
      '--steps',
      steps.value.join(','),
      '--source',
      source.value,
      ...optionalTextArgs('--file', manualFile.value),
      ...optionalNumberArgs('--limit', limit.value),
      ...optionalNumberArgs('--mail-limit', mailLimit.value),
      ...(skipExistingRecommendation.value ? ['--skip-existing-recommendation'] : []),
      ...(forceRecommend.value ? ['--force-recommend'] : []),
      ...(forceIndex.value ? ['--force-index'] : []),
    ], configPath.value),
    variant: 'warning',
    disabled: steps.value.length === 0 || (steps.value.includes('ingest') && ingestNeedsFile.value),
    disabledReason: steps.value.length === 0 ? '至少选择一个 daily 步骤' : 'manual ingest 需要邮件文本文件路径',
  }),
])

const readingActions = computed<CliCommandAction[]>(() => {
  const ids = selectedOrTypedIds.value
  return [
    createAction({
      id: 'center-summarize',
      label: 'summarize',
      description: '按 arXiv ID 生成或重建 summary.',
      command: 'summarize',
      args: [
        ...configPrefix(configPath.value),
        ...ids,
        ...(forceSummary.value ? ['--force'] : []),
      ],
      variant: 'primary',
      disabled: ids.length === 0,
      disabledReason: '请选择论文或输入 arXiv ID',
    }),
    createAction({
      id: 'center-index',
      label: 'index',
      description: '按输入 ID 构建索引, 未输入 ID 时按当前日期构建.',
      command: 'index',
      args: ids.length > 0
        ? [
          ...configPrefix(configPath.value),
          ...ids,
          ...(forceIndex.value ? ['--force-index'] : []),
        ]
        : withConfig([
          '--date',
          props.date,
          ...(forceIndex.value ? ['--force-index'] : []),
        ], configPath.value),
      variant: 'warning',
    }),
    createAction({
      id: 'center-review',
      label: 'review',
      description: '桌面端固定使用 --select 和 --yes, 避免交互式卡住.',
      command: 'review',
      args: withConfig([
        '--date',
        props.date,
        '--select',
        ids.length > 0 ? ids.join(',') : reviewSelect.value,
        '--yes',
        ...(forceSummary.value ? ['--force'] : []),
      ], configPath.value),
      variant: 'success',
    }),
  ]
})

const qaActions = computed<CliCommandAction[]>(() => [
  createAction({
    id: 'center-ask',
    label: 'ask',
    description: '针对单篇论文提问, 默认只用本地正文和索引.',
    command: 'ask',
    args: [
      ...configPrefix(configPath.value),
      askPaperId.value.trim(),
      askQuestion.value.trim(),
      ...(webEnabled.value ? ['--web'] : []),
    ],
    variant: 'primary',
    disabled: askPaperId.value.trim().length === 0 || askQuestion.value.trim().length === 0,
    disabledReason: 'ask 需要 arXiv ID 和问题',
  }),
  createAction({
    id: 'center-ask-date',
    label: 'ask-date',
    description: '按日期和选择器跨论文提问.',
    command: 'ask-date',
    args: [
      ...configPrefix(configPath.value),
      askDateQuestion.value.trim(),
      '--date',
      props.date,
      ...optionalTextArgs('--select', askDateSelect.value),
      ...(webEnabled.value ? ['--web'] : []),
    ],
    variant: 'success',
    disabled: askDateQuestion.value.trim().length === 0,
    disabledReason: 'ask-date 需要问题',
  }),
  createAction({
    id: 'center-compare',
    label: 'compare',
    description: '对比多篇本地已有正文的论文.',
    command: 'compare',
    args: compareIds.value.length >= 2
      ? [
        ...configPrefix(configPath.value),
        ...compareIds.value,
      ]
      : withConfig([
        '--date',
        props.date,
        '--select',
        compareSelect.value,
      ], configPath.value),
    variant: 'warning',
    disabled: compareIds.value.length === 1,
    disabledReason: 'compare 需要至少两个 arXiv ID, 或清空 ID 后使用日期选择器',
  }),
])

const feedbackActions = computed<CliCommandAction[]>(() => [
  createAction({
    id: 'center-feedback',
    label: 'feedback',
    description: '记录反馈. 默认 dry-run, 关闭后才会写入本地 feedback 日志.',
    command: 'feedback',
    args: [
      ...configPrefix(configPath.value),
      feedbackId.value.trim(),
      '--note',
      feedbackNote.value.trim(),
      ...(feedbackDryRun.value ? ['--dry-run'] : []),
    ],
    variant: feedbackDryRun.value ? 'warning' : 'danger',
    disabled: feedbackId.value.trim().length === 0 || feedbackNote.value.trim().length === 0,
    disabledReason: 'feedback 需要 arXiv ID 和反馈内容',
  }),
  createAction({
    id: 'center-feedback-status',
    label: 'feedback-status',
    description: '查看本地偏好摘要和最近反馈记录.',
    command: 'feedback-status',
    args: withConfig([
      ...optionalNumberArgs('--limit', feedbackLimit.value),
    ], configPath.value),
    variant: 'info',
  }),
  createAction({
    id: 'center-doctor',
    label: 'doctor',
    description: '检查本地配置和日期数据完整性, 不显示 secret 原文.',
    command: 'doctor',
    args: withConfig(['--date', props.date], configPath.value),
    variant: 'primary',
  }),
])

const activeActions = computed(() => {
  if (activeSection.value === 'setup') return setupActions.value
  if (activeSection.value === 'data') return dataActions.value
  if (activeSection.value === 'reading') return readingActions.value
  if (activeSection.value === 'qa') return qaActions.value
  return feedbackActions.value
})
</script>

<template>
  <section class="command-center-view">
    <div class="page-heading">
      <div>
        <h2 class="page-title">命令中心</h2>
        <p class="page-meta">完整 CLI GUI 外壳, 只拼装并执行等价 CLI 命令</p>
      </div>
    </div>

    <ElTabs v-model="activeSection" class="command-tabs">
      <ElTabPane label="初始化与导入" name="setup">
        <div class="form-grid">
          <div class="panel">
            <h3 class="panel-title">基础路径</h3>
            <ElForm label-position="top">
              <ElFormItem label="配置文件">
                <ElInput v-model="configPath" />
              </ElFormItem>
              <ElFormItem label="数据目录">
                <ElInput v-model="dataDir" />
              </ElFormItem>
              <ElFormItem label="记忆目录">
                <ElInput v-model="memoryDir" />
              </ElFormItem>
            </ElForm>
          </div>
          <div class="panel">
            <h3 class="panel-title">导入来源</h3>
            <ElForm label-position="top">
              <ElFormItem label="来源">
                <ElRadioGroup v-model="source">
                  <ElRadioButton label="manual">manual</ElRadioButton>
                  <ElRadioButton label="imap">imap</ElRadioButton>
                </ElRadioGroup>
              </ElFormItem>
              <ElFormItem label="手动邮件文本路径">
                <ElInput v-model="manualFile" :disabled="source !== 'manual'" />
              </ElFormItem>
              <div class="compact-form-row">
                <ElFormItem label="论文上限">
                  <ElInputNumber v-model="limit" :min="1" :max="200" controls-position="right" />
                </ElFormItem>
                <ElFormItem label="IMAP 邮件检查数">
                  <ElInputNumber v-model="mailLimit" :min="1" :max="500" controls-position="right" />
                </ElFormItem>
              </div>
            </ElForm>
          </div>
        </div>
      </ElTabPane>

      <ElTabPane label="数据与每日" name="data">
        <div class="panel">
          <h3 class="panel-title">daily 步骤</h3>
          <ElCheckboxGroup v-model="steps">
            <ElCheckboxButton
              v-for="item in dailyStepOptions"
              :key="item.value"
              :label="item.value"
            >
              {{ item.label }}
            </ElCheckboxButton>
          </ElCheckboxGroup>
          <div class="toggle-row">
            <ElCheckbox v-model="skipExistingRecommendation">跳过已有推荐</ElCheckbox>
            <ElCheckbox v-model="forceRecommend">强制重建推荐</ElCheckbox>
            <ElCheckbox v-model="forceIndex">强制重建索引</ElCheckbox>
          </div>
        </div>
      </ElTabPane>

      <ElTabPane label="阅读处理" name="reading">
        <div class="form-grid">
          <div class="panel">
            <h3 class="panel-title">论文 ID</h3>
            <ElInput
              v-model="idsText"
              type="textarea"
              :rows="5"
              placeholder="留空时使用每日论文列表中勾选的 ID"
            />
            <p class="form-note">当前列表选中 {{ selectedPaperIds.length }} 篇</p>
          </div>
          <div class="panel">
            <h3 class="panel-title">review 参数</h3>
            <ElForm label-position="top">
              <ElFormItem label="选择器">
                <ElInput v-model="reviewSelect" placeholder="high, selected, summarized 或 arXiv ID" />
              </ElFormItem>
              <ElCheckbox v-model="forceSummary">强制重建 summary</ElCheckbox>
              <ElCheckbox v-model="forceIndex">强制重建索引</ElCheckbox>
            </ElForm>
          </div>
        </div>
      </ElTabPane>

      <ElTabPane label="问答对比" name="qa">
        <div class="form-grid">
          <div class="panel">
            <h3 class="panel-title">单篇 ask</h3>
            <ElForm label-position="top">
              <ElFormItem label="arXiv ID">
                <ElInput v-model="askPaperId" placeholder="2607.00001" />
              </ElFormItem>
              <ElFormItem label="问题">
                <ElInput v-model="askQuestion" type="textarea" :rows="3" />
              </ElFormItem>
            </ElForm>
          </div>
          <div class="panel">
            <h3 class="panel-title">跨论文 ask-date / compare</h3>
            <ElForm label-position="top">
              <ElFormItem label="ask-date 问题">
                <ElInput v-model="askDateQuestion" type="textarea" :rows="3" />
              </ElFormItem>
              <ElFormItem label="ask-date 选择器">
                <ElSelect v-model="askDateSelect">
                  <ElOption
                    v-for="item in selectionOptions"
                    :key="item.value"
                    :label="item.label"
                    :value="item.value"
                  />
                </ElSelect>
              </ElFormItem>
              <ElFormItem label="compare ID">
                <ElInput v-model="compareIdsText" placeholder="两个以上 ID, 留空则使用日期选择器" />
              </ElFormItem>
              <ElFormItem label="compare 选择器">
                <ElSelect v-model="compareSelect">
                  <ElOption
                    v-for="item in selectionOptions"
                    :key="item.value"
                    :label="item.label"
                    :value="item.value"
                  />
                </ElSelect>
              </ElFormItem>
              <ElCheckbox v-model="webEnabled">显式启用 --web</ElCheckbox>
            </ElForm>
          </div>
        </div>
      </ElTabPane>

      <ElTabPane label="反馈诊断" name="feedback">
        <div class="form-grid">
          <div class="panel">
            <h3 class="panel-title">反馈</h3>
            <ElForm label-position="top">
              <ElFormItem label="arXiv ID">
                <ElInput v-model="feedbackId" />
              </ElFormItem>
              <ElFormItem label="反馈内容">
                <ElInput v-model="feedbackNote" type="textarea" :rows="4" />
              </ElFormItem>
              <ElCheckbox v-model="feedbackDryRun">dry-run 预览</ElCheckbox>
            </ElForm>
          </div>
          <div class="panel">
            <h3 class="panel-title">状态与诊断</h3>
            <ElForm label-position="top">
              <ElFormItem label="反馈条数">
                <ElInputNumber v-model="feedbackLimit" :min="1" :max="100" controls-position="right" />
              </ElFormItem>
            </ElForm>
          </div>
        </div>
      </ElTabPane>
    </ElTabs>

    <CliCommandPanel
      title="当前分组动作"
      :project-dir="projectDir"
      :actions="activeActions"
      @finished="emit('reload')"
    />
  </section>
</template>

<style scoped>
.command-center-view {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.command-tabs {
  border: 1px solid #d8dee9;
  border-radius: 8px;
  background: #ffffff;
  padding: 0 14px 14px;
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(360px, 1fr));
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
  margin-top: 14px;
}

.form-note {
  margin: 10px 0 0;
  color: #667085;
  font-size: 12px;
}
</style>
