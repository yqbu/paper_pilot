<script setup lang="ts">
import { computed } from 'vue'
import CliCommandPanel from '../commands/CliCommandPanel.vue'
import type { CliCommandAction, SnapshotStats } from '../../types/paperPilot'

interface Props {
  date: string
  projectDir: string
  projectDirValue: string
  stats: SnapshotStats
  loading: boolean
  error: string
}

const props = defineProps<Props>()

const emit = defineEmits<{
  reload: []
}>()

const commandActions = computed<CliCommandAction[]>(() => [
  {
    id: 'daily',
    label: '运行 daily',
    description: '复用已有推荐时刷新 reading state, index 和 report.',
    request: {
      command: 'daily',
      args: ['--date', props.date, '--skip-existing-recommendation'],
    },
    variant: 'primary',
  },
  {
    id: 'review-high',
    label: '总结 high',
    description: '非交互总结 high 推荐论文, 不自动写入主观反馈.',
    request: {
      command: 'review',
      args: ['--date', props.date, '--select', 'high', '--yes'],
    },
    variant: 'success',
  },
  {
    id: 'feedback-status',
    label: '查看反馈状态',
    description: '读取本地 preference 和 feedback_log, 不联网.',
    request: {
      command: 'feedback-status',
      args: ['--limit', '10'],
    },
    variant: 'info',
  },
])
</script>

<template>
  <section class="dashboard-view">
    <div class="page-heading">
      <div>
        <h2 class="page-title">Dashboard</h2>
        <p class="page-meta">{{ date }} · {{ projectDir }}</p>
      </div>
      <ElButton type="primary" :loading="loading" @click="emit('reload')">
        重新加载
      </ElButton>
    </div>

    <ElAlert
      v-if="error"
      class="state-alert"
      type="error"
      :closable="false"
      :title="error"
    />

    <div class="metric-grid">
      <div class="metric-card">
        <p class="metric-label">导入论文</p>
        <p class="metric-value">{{ stats.paperCount }}</p>
      </div>
      <div class="metric-card">
        <p class="metric-label">推荐论文</p>
        <p class="metric-value">{{ stats.recommendationCount }}</p>
      </div>
      <div class="metric-card">
        <p class="metric-label">已选中</p>
        <p class="metric-value">{{ stats.selectedCount }}</p>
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
        <p class="metric-label">已跳过</p>
        <p class="metric-value">{{ stats.skippedCount }}</p>
      </div>
    </div>

    <div class="dashboard-grid">
      <div class="panel">
        <h3 class="panel-title">推荐等级</h3>
        <div class="level-row">
          <ElTag type="danger">high {{ stats.highCount }}</ElTag>
          <ElTag type="warning">medium {{ stats.mediumCount }}</ElTag>
          <ElTag type="info">low {{ stats.lowCount }}</ElTag>
          <ElTag>unknown {{ stats.unknownCount }}</ElTag>
        </div>
      </div>

      <div class="panel">
        <h3 class="panel-title">下一步命令</h3>
        <pre class="command-list">paper-pilot doctor --date {{ date }}
paper-pilot review --date {{ date }} --select high --yes
paper-pilot ask-date --date {{ date }} --select summarized "你的问题"</pre>
      </div>
    </div>

    <div class="panel">
      <h3 class="panel-title">日报状态</h3>
      <ElDescriptions :column="3" border>
        <ElDescriptionsItem label="日报文件">
          <ElTag :type="stats.hasReport ? 'success' : 'info'">
            {{ stats.hasReport ? '存在' : '未生成' }}
          </ElTag>
        </ElDescriptionsItem>
        <ElDescriptionsItem label="反馈记录">
          {{ stats.feedbackCount }}
        </ElDescriptionsItem>
        <ElDescriptionsItem label="加载状态">
          {{ loading ? '加载中' : '空闲' }}
        </ElDescriptionsItem>
      </ElDescriptions>
    </div>

    <CliCommandPanel
      title="常用 CLI 动作"
      :project-dir="projectDirValue"
      :actions="commandActions"
      @finished="emit('reload')"
    />
  </section>
</template>

<style scoped>
.dashboard-view {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.page-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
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

.state-alert {
  max-width: 100%;
}

.dashboard-grid {
  display: grid;
  grid-template-columns: minmax(260px, 0.8fr) minmax(420px, 1.2fr);
  gap: 16px;
}

.level-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.command-list {
  margin: 0;
  color: #344054;
  font-size: 13px;
  line-height: 1.6;
  white-space: pre-wrap;
}
</style>
