<script setup lang="ts">
import type { LibraryCounts, LibraryView } from '../../library/libraryModel'

interface Props {
  counts: LibraryCounts
  activeView: LibraryView
  projectDirLabel: string
  projectValid: boolean
  indexHealthy: boolean
}

const props = defineProps<Props>()
const emit = defineEmits<{
  selectView: [view: LibraryView]
  openSettings: []
}>()

const navItems: Array<{ key: LibraryView; label: string; countKey: keyof LibraryCounts }> = [
  { key: 'recent', label: '最近推荐', countKey: 'recent' },
  { key: 'pending', label: '待读论文', countKey: 'pending' },
  { key: 'all', label: '全部论文', countKey: 'all' },
  { key: 'summarized', label: '已总结', countKey: 'summarized' },
  { key: 'feedback', label: '已反馈', countKey: 'feedback' },
  { key: 'missing-index', label: '缺少索引', countKey: 'missingIndex' },
  { key: 'skipped', label: '已跳过', countKey: 'skipped' },
]
</script>

<template>
  <aside class="library-sidebar">
    <div class="brand-row">
      <div class="brand-mark">P</div>
      <div>
        <h1 class="brand-title">Paper Pilot</h1>
        <p class="brand-subtitle">本地论文库</p>
      </div>
    </div>

    <nav class="nav-list" aria-label="论文库视图">
      <button
        v-for="item in navItems"
        :key="item.key"
        class="nav-item"
        :class="{ 'nav-item-active': item.key === activeView }"
        type="button"
        @click="emit('selectView', item.key)"
      >
        <span>{{ item.label }}</span>
        <span class="nav-count">{{ props.counts[item.countKey] }}</span>
      </button>
    </nav>

    <div class="sidebar-section">
      <p class="section-title">本地状态</p>
      <div class="status-card">
        <div class="status-line">
          <span>项目目录</span>
          <strong :class="projectValid ? 'status-ok' : 'status-warn'">
            {{ projectValid ? '可用' : '待检查' }}
          </strong>
        </div>
        <div class="status-line">
          <span>本地索引</span>
          <strong :class="indexHealthy ? 'status-ok' : 'status-warn'">
            {{ indexHealthy ? '正常' : '待构建' }}
          </strong>
        </div>
        <div class="status-line">
          <span>默认联网</span>
          <strong>关闭</strong>
        </div>
        <p class="project-path">{{ projectDirLabel }}</p>
      </div>
    </div>

    <div class="sidebar-actions">
      <button class="sidebar-link" type="button" @click="emit('openSettings')">
        设置与诊断
      </button>
    </div>
  </aside>
</template>

<style scoped>
.library-sidebar {
  display: flex;
  flex-direction: column;
  min-height: 100%;
  border-right: 1px solid var(--app-border);
  background: var(--app-panel);
  padding: 14px;
}

.brand-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 18px;
}

.brand-mark {
  display: grid;
  width: 32px;
  height: 32px;
  place-items: center;
  border-radius: 8px;
  background: var(--app-primary);
  color: #ffffff;
  font-weight: 800;
}

.brand-title {
  margin: 0;
  color: var(--app-text);
  font-size: 18px;
  font-weight: 800;
}

.brand-subtitle {
  margin: 2px 0 0;
  color: var(--app-muted);
  font-size: 12px;
}

.nav-list {
  display: grid;
  gap: 7px;
}

.nav-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: #475569;
  padding: 10px;
  text-align: left;
  cursor: pointer;
}

.nav-item:hover {
  background: #edf4fb;
}

.nav-item-active {
  background: #dbeafe;
  color: #1d4ed8;
}

.nav-count {
  border-radius: 999px;
  background: rgba(15, 23, 42, 0.08);
  padding: 2px 8px;
  font-size: 12px;
  font-weight: 700;
}

.sidebar-section {
  margin-top: 18px;
  border-top: 1px solid var(--app-border);
  padding-top: 14px;
}

.section-title {
  margin: 0 0 8px;
  color: var(--app-muted);
  font-size: 12px;
}

.status-card {
  border: 1px solid var(--app-border);
  border-radius: 9px;
  background: #ffffff;
  padding: 12px;
}

.status-line {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  color: #475569;
  font-size: 12px;
  line-height: 1.9;
}

.status-ok {
  color: var(--app-success);
}

.status-warn {
  color: var(--app-warning-text);
}

.project-path {
  overflow-wrap: anywhere;
  margin: 10px 0 0;
  border-top: 1px solid var(--app-border);
  padding-top: 10px;
  color: var(--app-muted);
  font-size: 11px;
  line-height: 1.45;
}

.sidebar-actions {
  margin-top: auto;
  padding-top: 16px;
}

.sidebar-link {
  width: 100%;
  border: 1px solid var(--app-border);
  border-radius: 8px;
  background: #ffffff;
  color: #334155;
  padding: 10px;
  cursor: pointer;
}
</style>
