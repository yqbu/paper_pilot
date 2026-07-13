<script setup lang="ts">
import { computed, shallowRef } from 'vue'
import { createAction, selectionFromIds } from '../../commands/commandCatalog'
import CliCommandPanel from '../commands/CliCommandPanel.vue'
import type { CliCommandAction, DaySnapshot, RecommendationItem } from '../../types/paperPilot'

interface Props {
  snapshot: DaySnapshot | null
  date: string
  projectDir: string
  selectedPaperIds: string[]
}

const props = defineProps<Props>()
const emit = defineEmits<{
  reload: []
}>()

const question = shallowRef('这些论文最值得追踪的共同线索是什么?')
const singleQuestion = shallowRef('这篇论文的核心证据是什么?')
const enableWeb = shallowRef(false)

const activeIds = computed(() => {
  if (props.selectedPaperIds.length > 0) {
    return props.selectedPaperIds
  }

  return props.snapshot?.reading_state
    .filter((item) => item.summarized)
    .map((item) => item.arxiv_id) ?? []
})

const firstActiveId = computed(() => activeIds.value[0] ?? '')

const selectedRows = computed<RecommendationItem[]>(() => {
  const current = props.snapshot
  if (!current) {
    return []
  }

  const recommendationById = new Map(
    current.recommendations.map((item) => [item.arxiv_id, item]),
  )

  return activeIds.value
    .map((id) => recommendationById.get(id))
    .filter((item): item is RecommendationItem => item !== undefined)
})

const commandActions = computed<CliCommandAction[]>(() => {
  const selectArg = selectionFromIds(activeIds.value, 'summarized')
  return [
    createAction({
      id: 'ask-single',
      label: '单篇提问',
      description: '调用 ask, 针对当前选中的第一篇论文提问.',
      command: 'ask',
      args: [
        firstActiveId.value,
        singleQuestion.value,
        ...(enableWeb.value ? ['--web'] : []),
      ],
      variant: 'primary',
      disabled: firstActiveId.value.length === 0,
      disabledReason: '请先在每日论文列表勾选论文, 或确保已有 summarized 论文',
    }),
    createAction({
      id: 'ask-date-selected',
      label: '跨论文提问',
      description: '调用 ask-date, 对选中论文或已总结论文提问.',
      command: 'ask-date',
      args: [
        '--date',
        props.date,
        '--select',
        selectArg,
        question.value,
        ...(enableWeb.value ? ['--web'] : []),
      ],
      variant: 'success',
    }),
    createAction({
      id: 'compare-selected',
      label: '对比论文',
      description: '调用 compare, 选中论文不足两篇时对比 summarized 集合.',
      command: 'compare',
      args: activeIds.value.length >= 2
        ? activeIds.value
        : ['--date', props.date, '--select', 'summarized'],
      variant: 'warning',
      disabled: activeIds.value.length === 1,
      disabledReason: 'compare 至少需要两篇论文, 请再勾选一篇或清空选择后使用 summarized',
    }),
  ]
})
</script>

<template>
  <section class="workbench">
    <div class="page-heading">
      <h2 class="page-title">阅读工作台</h2>
      <p class="page-meta">第一阶段只桥接 CLI, 不重写问答或对比逻辑</p>
    </div>

    <div class="workspace-grid">
      <div class="panel">
        <h3 class="panel-title">当前阅读集合</h3>
        <ElEmpty v-if="selectedRows.length === 0" description="暂无选中或已总结论文" />
        <div v-else class="selected-list">
          <div v-for="item in selectedRows" :key="item.arxiv_id" class="selected-item">
            <ElTag type="info">{{ item.arxiv_id }}</ElTag>
            <span class="selected-title">{{ item.title }}</span>
          </div>
        </div>
      </div>

      <div class="panel">
        <h3 class="panel-title">跨论文问题</h3>
        <ElInput
          v-model="question"
          type="textarea"
          :rows="5"
          maxlength="500"
          show-word-limit
          placeholder="输入 ask-date 问题"
        />
      </div>
    </div>

    <div class="panel">
      <h3 class="panel-title">单篇 ask 参数</h3>
      <div class="ask-row">
        <ElInput v-model="singleQuestion" placeholder="输入单篇论文问题" />
        <ElCheckbox v-model="enableWeb">显式启用 --web</ElCheckbox>
      </div>
    </div>

    <CliCommandPanel
      title="阅读 CLI 动作"
      :project-dir="projectDir"
      :actions="commandActions"
      @finished="emit('reload')"
    />

    <div class="panel">
      <h3 class="panel-title">日报预览</h3>
      <pre class="report-preview">{{ snapshot?.report_markdown || '暂无 report markdown' }}</pre>
    </div>
  </section>
</template>

<style scoped>
.workbench {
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

.workspace-grid {
  display: grid;
  grid-template-columns: minmax(420px, 1fr) minmax(420px, 1fr);
  gap: 16px;
}

.selected-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.selected-item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
}

.selected-title {
  color: #111827;
  line-height: 1.4;
}

.ask-row {
  display: grid;
  grid-template-columns: minmax(320px, 1fr) auto;
  gap: 12px;
  align-items: center;
}

.report-preview {
  overflow: auto;
  max-height: 360px;
  margin: 0;
  color: #344054;
  font-size: 13px;
  line-height: 1.6;
  white-space: pre-wrap;
}
</style>
