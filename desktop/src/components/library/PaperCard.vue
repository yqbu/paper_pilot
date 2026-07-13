<script setup lang="ts">
import { computed } from 'vue'
import type { LibraryPaperRow } from '../../library/libraryModel'

interface Props {
  row: LibraryPaperRow
  selected: boolean
  active: boolean
}

const props = defineProps<Props>()
const emit = defineEmits<{
  activate: [arxivId: string]
  toggleSelection: [arxivId: string]
  summarize: [row: LibraryPaperRow]
  buildIndex: [row: LibraryPaperRow]
  ask: [row: LibraryPaperRow]
  compare: [row: LibraryPaperRow]
}>()

const levelClass = computed(() => `level-${props.row.level || 'unknown'}`)
const authorsLabel = computed(() => (
  props.row.authors.length > 0 ? props.row.authors.slice(0, 4).join(' · ') : '作者信息待补充'
))
const primaryReason = computed(() => props.row.preferenceRationale || props.row.reason || props.row.abstract || '暂无推荐理由')
</script>

<template>
  <article
    class="paper-card"
    :class="{ 'paper-card-active': active }"
    @click="emit('activate', row.arxivId)"
  >
    <div class="card-top">
      <div class="paper-meta">
        <button
          class="select-button"
          :class="{ 'select-button-active': selected }"
          type="button"
          @click.stop="emit('toggleSelection', row.arxivId)"
        >
          {{ selected ? '✓' : row.rank }}
        </button>
        <span class="tag tag-domain">{{ row.level === 'unknown' ? 'paper' : row.level }}</span>
        <span class="tag" :class="levelClass">{{ row.level }}</span>
        <span class="tag tag-date">{{ row.date }}</span>
      </div>
      <div class="status-tags">
        <span v-if="row.summarized" class="status status-ok">summary</span>
        <span v-if="row.indexed" class="status status-ok">index</span>
        <span v-if="row.feedbackAdded" class="status status-warn">feedback</span>
        <span v-if="row.skipped" class="status">skipped</span>
      </div>
    </div>

    <h3 class="paper-title">{{ row.title }}</h3>
    <p class="paper-authors">{{ authorsLabel }} · {{ row.arxivId }}</p>
    <p class="paper-reason">
      <strong>{{ row.preferenceRationale ? '偏好依据' : '推荐理由' }}:</strong>
      {{ primaryReason }}
    </p>

    <div class="card-actions">
      <ElButton size="small" type="success" plain @click.stop="emit('summarize', row)">
        {{ row.summarized ? '重建摘要' : '生成摘要' }}
      </ElButton>
      <ElButton size="small" type="primary" plain @click.stop="emit('buildIndex', row)">
        {{ row.indexed ? '重建索引' : '构建索引' }}
      </ElButton>
      <ElButton size="small" plain @click.stop="emit('ask', row)">
        提问
      </ElButton>
      <ElButton size="small" plain @click.stop="emit('compare', row)">
        加入对比
      </ElButton>
    </div>
  </article>
</template>

<style scoped>
.paper-card {
  border: 1px solid var(--app-border);
  border-radius: 10px;
  background: #ffffff;
  padding: 14px;
  cursor: pointer;
  transition:
    border-color 160ms ease,
    box-shadow 160ms ease,
    transform 160ms ease;
}

.paper-card:hover {
  border-color: #bfdbfe;
  box-shadow: 0 8px 24px rgba(30, 64, 175, 0.08);
}

.paper-card-active {
  border-color: #93c5fd;
  box-shadow: 0 0 0 1px rgba(37, 99, 235, 0.18), 0 10px 26px rgba(30, 64, 175, 0.08);
}

.card-top {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 8px;
}

.paper-meta,
.status-tags {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 7px;
}

.select-button {
  display: grid;
  width: 28px;
  height: 28px;
  place-items: center;
  border: 1px solid #bfdbfe;
  border-radius: 7px;
  background: #eff6ff;
  color: #1d4ed8;
  font-weight: 800;
  cursor: pointer;
}

.select-button-active {
  background: var(--app-primary);
  color: #ffffff;
}

.tag,
.status {
  border-radius: 6px;
  padding: 4px 8px;
  font-size: 12px;
  line-height: 1;
}

.tag-domain {
  background: #eef2ff;
  color: #4338ca;
}

.tag-date {
  background: #f8fafc;
  color: #64748b;
}

.level-high {
  background: #dcfce7;
  color: #15803d;
}

.level-medium {
  background: #fef3c7;
  color: #92400e;
}

.level-low,
.level-unknown {
  background: #f1f5f9;
  color: #475569;
}

.status {
  background: #f1f5f9;
  color: #64748b;
}

.status-ok {
  background: #ecfdf5;
  color: #15803d;
}

.status-warn {
  background: #fffbeb;
  color: #92400e;
}

.paper-title {
  margin: 0 0 6px;
  color: var(--app-text);
  font-size: 20px;
  font-weight: 850;
  line-height: 1.25;
}

.paper-authors {
  margin: 0 0 9px;
  color: var(--app-muted);
  font-size: 13px;
  line-height: 1.35;
}

.paper-reason {
  display: -webkit-box;
  overflow: hidden;
  margin: 0;
  color: #475569;
  font-size: 13px;
  line-height: 1.55;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.paper-reason strong {
  color: var(--app-primary);
}

.card-actions {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
  margin-top: 13px;
}
</style>
