<script setup lang="ts">
import { computed, shallowRef } from 'vue'
import type { DaySnapshot, RecommendationItem, ReadingStateItem } from '../../types/paperPilot'

interface Props {
  snapshot: DaySnapshot | null
}

interface PaperRow {
  rank: number
  arxivId: string
  title: string
  level: string
  reason: string
  selected: boolean
  summarized: boolean
  indexed: boolean
  feedbackAdded: boolean
  skipped: boolean
}

const props = defineProps<Props>()
const emit = defineEmits<{
  selectPapers: [ids: string[]]
}>()

const levelFilter = shallowRef('all')
const statusFilter = shallowRef('all')
const selectedIds = shallowRef<string[]>([])

const rows = computed<PaperRow[]>(() => {
  const current = props.snapshot
  if (!current) {
    return []
  }

  const stateById = new Map<string, ReadingStateItem>(
    current.reading_state.map((item) => [item.arxiv_id, item]),
  )
  const summarizedIds = new Set(current.summarized_ids)
  const indexedIds = new Set(current.indexed_ids)

  return current.recommendations.map((item: RecommendationItem) => {
    const state = stateById.get(item.arxiv_id)
    return {
      rank: item.rank,
      arxivId: item.arxiv_id,
      title: item.title,
      level: item.recommendation_level || 'unknown',
      reason: item.reason,
      selected: state?.selected ?? false,
      summarized: state?.summarized ?? summarizedIds.has(item.arxiv_id),
      indexed: indexedIds.has(item.arxiv_id),
      feedbackAdded: state?.feedback_added ?? false,
      skipped: state?.skipped ?? false,
    }
  })
})

const visibleRows = computed(() => rows.value.filter((row) => {
  if (levelFilter.value !== 'all' && row.level !== levelFilter.value) {
    return false
  }

  if (statusFilter.value === 'selected') return row.selected
  if (statusFilter.value === 'summarized') return row.summarized
  if (statusFilter.value === 'indexed') return row.indexed
  if (statusFilter.value === 'feedback') return row.feedbackAdded
  if (statusFilter.value === 'skipped') return row.skipped

  return true
}))

function levelTagType(level: string) {
  if (level === 'high') return 'danger'
  if (level === 'medium') return 'warning'
  if (level === 'low') return 'info'
  return undefined
}

function setSelection(arxivId: string, checked: boolean) {
  const nextIds = checked
    ? Array.from(new Set([...selectedIds.value, arxivId]))
    : selectedIds.value.filter((id) => id !== arxivId)

  selectedIds.value = nextIds
  emit('selectPapers', nextIds)
}

function handleCheckboxChange(arxivId: string, checked: string | number | boolean) {
  setSelection(arxivId, Boolean(checked))
}

function isSelected(arxivId: string) {
  return selectedIds.value.includes(arxivId)
}
</script>

<template>
  <section class="paper-list">
    <div class="list-toolbar">
      <div>
        <h2 class="page-title">每日论文列表</h2>
        <p class="page-meta">基于本地 recommendations 和 reading_state 展示</p>
      </div>
      <div class="filters">
        <ElSelect v-model="levelFilter" class="filter-select" aria-label="推荐等级">
          <ElOption label="全部等级" value="all" />
          <ElOption label="high" value="high" />
          <ElOption label="medium" value="medium" />
          <ElOption label="low" value="low" />
          <ElOption label="unknown" value="unknown" />
        </ElSelect>
        <ElSelect v-model="statusFilter" class="filter-select" aria-label="状态">
          <ElOption label="全部状态" value="all" />
          <ElOption label="已选中" value="selected" />
          <ElOption label="已总结" value="summarized" />
          <ElOption label="已索引" value="indexed" />
          <ElOption label="已反馈" value="feedback" />
          <ElOption label="已跳过" value="skipped" />
        </ElSelect>
      </div>
    </div>

    <ElTable :data="visibleRows" class="paper-table" height="620" empty-text="暂无推荐数据">
      <ElTableColumn label="选择" width="72">
        <template #default="{ row }">
          <ElCheckbox
            :model-value="isSelected(row.arxivId)"
            @change="handleCheckboxChange(row.arxivId, $event)"
          />
        </template>
      </ElTableColumn>
      <ElTableColumn prop="rank" label="#" width="64" />
      <ElTableColumn prop="arxivId" label="arXiv" width="120" />
      <ElTableColumn label="标题" min-width="320">
        <template #default="{ row }">
          <div class="paper-title">{{ row.title }}</div>
          <div class="reason-text">{{ row.reason }}</div>
        </template>
      </ElTableColumn>
      <ElTableColumn label="等级" width="110">
        <template #default="{ row }">
          <ElTag :type="levelTagType(row.level)">
            {{ row.level }}
          </ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn label="状态" width="240">
        <template #default="{ row }">
          <div class="status-tags">
            <ElTag v-if="row.selected" size="small" type="success">selected</ElTag>
            <ElTag v-if="row.summarized" size="small" type="success">summary</ElTag>
            <ElTag v-if="row.indexed" size="small" type="success">index</ElTag>
            <ElTag v-if="row.feedbackAdded" size="small" type="warning">feedback</ElTag>
            <ElTag v-if="row.skipped" size="small" type="info">skipped</ElTag>
          </div>
        </template>
      </ElTableColumn>
    </ElTable>
  </section>
</template>

<style scoped>
.paper-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.list-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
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

.filters {
  display: flex;
  gap: 10px;
}

.filter-select {
  width: 142px;
}

.paper-table {
  border: 1px solid #d8dee9;
  border-radius: 8px;
}

.paper-title {
  color: #111827;
  font-weight: 700;
  line-height: 1.35;
}

.reason-text {
  display: -webkit-box;
  overflow: hidden;
  margin-top: 4px;
  color: #667085;
  font-size: 12px;
  line-height: 1.45;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.status-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}
</style>
