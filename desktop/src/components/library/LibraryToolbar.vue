<script setup lang="ts">
import type { SnapshotStats } from '../../types/paperPilot'

interface Props {
  stats: SnapshotStats
  loading: boolean
}

defineProps<Props>()

const date = defineModel<string>('date', { required: true })
const query = defineModel<string>('query', { required: true })
const level = defineModel<string>('level', { required: true })
const status = defineModel<string>('status', { required: true })

const emit = defineEmits<{
  reload: []
  importPapers: []
  refreshRecommendation: []
}>()
</script>

<template>
  <header class="library-toolbar">
    <div class="title-block">
      <h2 class="toolbar-title">论文库</h2>
      <p class="toolbar-subtitle">
        {{ date }} · {{ stats.recommendationCount }} 篇推荐 · {{ stats.summarizedCount }} 篇已总结
      </p>
    </div>

    <div class="toolbar-search">
      <ElInput
        v-model="query"
        clearable
        placeholder="搜索标题, arXiv ID, 作者, 推荐理由, 反馈..."
      />
    </div>

    <div class="toolbar-controls">
      <ElDatePicker
        v-model="date"
        type="date"
        value-format="YYYY-MM-DD"
        format="YYYY-MM-DD"
        :clearable="false"
      />
      <ElSelect v-model="level" class="filter-select" aria-label="推荐等级">
        <ElOption label="全部等级" value="all" />
        <ElOption label="high" value="high" />
        <ElOption label="medium" value="medium" />
        <ElOption label="low" value="low" />
        <ElOption label="unknown" value="unknown" />
      </ElSelect>
      <ElSelect v-model="status" class="filter-select" aria-label="阅读状态">
        <ElOption label="全部状态" value="all" />
        <ElOption label="recommended" value="recommended" />
        <ElOption label="selected" value="selected" />
        <ElOption label="summarized" value="summarized" />
        <ElOption label="indexed" value="indexed" />
        <ElOption label="feedback" value="feedback" />
        <ElOption label="缺索引" value="missing-index" />
      </ElSelect>
      <ElButton :loading="loading" @click="emit('reload')">刷新</ElButton>
      <ElButton type="primary" @click="emit('importPapers')">导入论文</ElButton>
      <ElButton type="success" plain @click="emit('refreshRecommendation')">刷新推荐</ElButton>
    </div>
  </header>
</template>

<style scoped>
.library-toolbar {
  display: grid;
  grid-template-columns: minmax(220px, 0.7fr) minmax(320px, 1.1fr) auto;
  gap: 12px;
  align-items: center;
  border-bottom: 1px solid var(--app-border);
  background: var(--app-panel);
  padding: 14px;
}

.title-block {
  min-width: 0;
}

.toolbar-title {
  margin: 0;
  color: var(--app-text);
  font-size: 24px;
  font-weight: 850;
}

.toolbar-subtitle {
  margin: 4px 0 0;
  color: var(--app-muted);
  font-size: 13px;
}

.toolbar-search {
  min-width: 0;
}

.toolbar-controls {
  display: flex;
  align-items: center;
  gap: 8px;
}

.filter-select {
  width: 126px;
}
</style>
