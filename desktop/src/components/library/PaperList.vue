<script setup lang="ts">
import PaperCard from './PaperCard.vue'
import type { LibraryPaperRow } from '../../library/libraryModel'

interface Props {
  rows: LibraryPaperRow[]
  selectedIds: string[]
  activePaperId: string
  loading: boolean
  error: string
}

defineProps<Props>()

const emit = defineEmits<{
  activate: [arxivId: string]
  toggleSelection: [arxivId: string]
  summarize: [row: LibraryPaperRow]
  buildIndex: [row: LibraryPaperRow]
  ask: [row: LibraryPaperRow]
  compare: [row: LibraryPaperRow]
}>()
</script>

<template>
  <section class="paper-list-panel">
    <ElAlert
      v-if="error"
      type="error"
      :title="error"
      :closable="false"
    />

    <ElSkeleton v-if="loading" :rows="8" animated />

    <ElEmpty
      v-else-if="rows.length === 0"
      description="暂无匹配论文"
    />

    <div v-else class="paper-list">
      <PaperCard
        v-for="row in rows"
        :key="row.arxivId"
        :row="row"
        :selected="selectedIds.includes(row.arxivId)"
        :active="activePaperId === row.arxivId"
        @activate="emit('activate', $event)"
        @toggle-selection="emit('toggleSelection', $event)"
        @summarize="emit('summarize', $event)"
        @build-index="emit('buildIndex', $event)"
        @ask="emit('ask', $event)"
        @compare="emit('compare', $event)"
      />
    </div>
  </section>
</template>

<style scoped>
.paper-list-panel {
  overflow: auto;
  min-height: 0;
  padding: 14px;
}

.paper-list {
  display: grid;
  gap: 10px;
}
</style>
