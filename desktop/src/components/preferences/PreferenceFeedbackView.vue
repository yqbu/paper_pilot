<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import { createAction } from '../../commands/commandCatalog'
import CliCommandPanel from '../commands/CliCommandPanel.vue'
import type { CliCommandAction, DaySnapshot } from '../../types/paperPilot'

interface Props {
  snapshot: DaySnapshot | null
  projectDir: string
  selectedPaperIds: string[]
}

const props = defineProps<Props>()
const emit = defineEmits<{
  reload: []
}>()

const note = shallowRef('后续继续追踪')
const selectedFeedbackId = shallowRef('')
const dryRun = shallowRef(true)
const feedbackLimit = shallowRef(10)

const feedbackReadyRows = computed(() => {
  const ids = new Set(props.selectedPaperIds)
  return props.snapshot?.reading_state.filter((item) => (
    ids.size === 0 ? item.selected : ids.has(item.arxiv_id)
  )) ?? []
})

const feedbackOptions = computed(() => feedbackReadyRows.value.map((item) => ({
  label: `${item.arxiv_id} | ${item.title}`,
  value: item.arxiv_id,
})))

watch(feedbackReadyRows, (rows) => {
  if (rows.length === 0) {
    selectedFeedbackId.value = ''
    return
  }

  if (!rows.some((item) => item.arxiv_id === selectedFeedbackId.value)) {
    selectedFeedbackId.value = rows[0].arxiv_id
  }
}, { immediate: true })

const commandActions = computed<CliCommandAction[]>(() => {
  return [
    createAction({
      id: 'feedback-selected',
      label: dryRun.value ? '反馈 dry-run' : '写入反馈',
      description: dryRun.value
        ? '预览将写入的 feedback, 不修改 memory 文件.'
        : '正式写入本地 feedback 日志, 并按 CLI 规则更新偏好.',
      command: 'feedback',
      args: [
        selectedFeedbackId.value,
        '--note',
        note.value,
        ...(dryRun.value ? ['--dry-run'] : []),
      ],
      variant: dryRun.value ? 'warning' : 'danger',
      disabled: selectedFeedbackId.value.length === 0 || note.value.trim().length === 0,
      disabledReason: selectedFeedbackId.value.length === 0 ? '请选择反馈论文' : '请输入反馈备注',
    }),
    createAction({
      id: 'feedback-status',
      label: '查看反馈状态',
      description: '读取本地 preference 和 feedback_log 摘要, 不联网.',
      command: 'feedback-status',
      args: ['--limit', String(feedbackLimit.value)],
      variant: 'info',
    }),
  ]
})
</script>

<template>
  <section class="preference-view">
    <div class="page-heading">
      <h2 class="page-title">偏好与反馈</h2>
      <p class="page-meta">桌面端不读取 secret, 反馈仍由 CLI 写入本地 memory 文件</p>
    </div>

    <div class="metric-grid">
      <div class="metric-card">
        <p class="metric-label">候选反馈论文</p>
        <p class="metric-value">{{ feedbackReadyRows.length }}</p>
      </div>
      <div class="metric-card">
        <p class="metric-label">已写入反馈</p>
        <p class="metric-value">{{ snapshot?.reading_state.filter((item) => item.feedback_added).length ?? 0 }}</p>
      </div>
      <div class="metric-card">
        <p class="metric-label">本地偏好</p>
        <p class="metric-value">CLI</p>
      </div>
    </div>

    <div class="panel">
      <h3 class="panel-title">反馈参数</h3>
      <ElForm label-position="top">
        <ElFormItem label="反馈论文">
          <ElSelect v-model="selectedFeedbackId" filterable placeholder="选择论文">
            <ElOption
              v-for="item in feedbackOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="反馈备注">
          <ElInput
            v-model="note"
            type="textarea"
            :rows="3"
            maxlength="300"
            show-word-limit
            placeholder="输入反馈备注"
          />
        </ElFormItem>
        <div class="feedback-options">
          <ElCheckbox v-model="dryRun">dry-run 预览</ElCheckbox>
          <ElInputNumber v-model="feedbackLimit" :min="1" :max="100" controls-position="right" />
        </div>
      </ElForm>
    </div>

    <CliCommandPanel
      title="反馈 CLI 动作"
      :project-dir="projectDir"
      :actions="commandActions"
      @finished="emit('reload')"
    />

    <div class="panel">
      <h3 class="panel-title">候选论文</h3>
      <ElTable :data="feedbackReadyRows" empty-text="暂无候选论文">
        <ElTableColumn prop="arxiv_id" label="arXiv" width="130" />
        <ElTableColumn prop="title" label="标题" min-width="320" />
        <ElTableColumn label="状态" width="220">
          <template #default="{ row }">
            <div class="status-tags">
              <ElTag v-if="row.selected" size="small" type="success">selected</ElTag>
              <ElTag v-if="row.summarized" size="small" type="success">summary</ElTag>
              <ElTag v-if="row.feedback_added" size="small" type="warning">feedback</ElTag>
              <ElTag v-if="row.skipped" size="small" type="info">skipped</ElTag>
            </div>
          </template>
        </ElTableColumn>
      </ElTable>
    </div>
  </section>
</template>

<style scoped>
.preference-view {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.page-title {
  margin: 0;
  color: #111827;
  font-size: 22px;
  font-weight: 800;
}

.page-meta {
  margin: 4px 0 0;
  color: #667085;
  font-size: 13px;
}

.status-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.feedback-options {
  display: flex;
  align-items: center;
  gap: 14px;
}
</style>
