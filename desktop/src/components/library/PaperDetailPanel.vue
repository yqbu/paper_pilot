<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import {
  createAskAction,
  createAskDateAction,
  createCompareAction,
  createFeedbackAction,
  createIndexAction,
  createSummarizeAction,
  type LibraryAction,
  type LibraryPaperRow,
} from '../../library/libraryModel'

interface Props {
  activeRow: LibraryPaperRow | null
  selectedRows: LibraryPaperRow[]
  date: string
}

const props = defineProps<Props>()
const emit = defineEmits<{
  runAction: [action: LibraryAction]
}>()

const activeTab = shallowRef('overview')
const askQuestion = shallowRef('这篇论文的核心证据是什么?')
const askDateQuestion = shallowRef('这些论文共同使用了哪些证据?')
const feedbackNote = shallowRef('后续继续追踪')
const feedbackDryRun = shallowRef(true)
const webEnabled = shallowRef(false)

const title = computed(() => props.activeRow?.title ?? '未选择论文')
const authors = computed(() => {
  const row = props.activeRow
  if (!row || row.authors.length === 0) {
    return '作者信息待补充'
  }

  return row.authors.join(' · ')
})
const selectedSummary = computed(() => (
  props.selectedRows.length > 0 ? `已选择 ${props.selectedRows.length} 篇论文` : '未选择论文集合'
))
const askAction = computed(() => (
  props.activeRow ? createAskAction(props.activeRow, askQuestion.value, webEnabled.value) : null
))
const askDateAction = computed(() => createAskDateAction(props.date, props.selectedRows, askDateQuestion.value, webEnabled.value))
const compareAction = computed(() => createCompareAction(props.date, props.selectedRows))
const feedbackAction = computed(() => (
  props.activeRow ? createFeedbackAction(props.activeRow, feedbackNote.value, feedbackDryRun.value) : null
))

watch(() => props.activeRow?.arxivId, () => {
  activeTab.value = 'overview'
})

function run(action: LibraryAction | null) {
  if (action) {
    emit('runAction', action)
  }
}
</script>

<template>
  <aside class="detail-panel">
    <ElEmpty v-if="!activeRow" description="选择一篇论文查看详情" />

    <template v-else>
      <ElTabs v-model="activeTab" class="detail-tabs">
        <ElTabPane label="概览" name="overview">
          <section class="detail-section">
            <div class="title-row">
              <div>
                <h2 class="detail-title">{{ title }}</h2>
                <p class="detail-meta">{{ activeRow.arxivId }} · {{ activeRow.date }} · {{ activeRow.level }}</p>
              </div>
              <ElTag :type="activeRow.level === 'high' ? 'success' : activeRow.level === 'medium' ? 'warning' : 'info'">
                {{ activeRow.level }}
              </ElTag>
            </div>
            <p class="authors">{{ authors }}</p>

            <div class="quick-actions">
              <ElButton type="success" plain @click="run(createSummarizeAction(activeRow))">
                {{ activeRow.summarized ? '重建摘要' : '生成摘要' }}
              </ElButton>
              <ElButton type="primary" plain @click="run(createIndexAction(activeRow))">
                {{ activeRow.indexed ? '重建索引' : '构建索引' }}
              </ElButton>
              <ElButton plain @click="activeTab = 'ask'">
                提问
              </ElButton>
            </div>

            <div class="summary-grid">
              <div class="summary-card">
                <h3>推荐理由</h3>
                <p>{{ activeRow.reason || '暂无推荐理由' }}</p>
              </div>
              <div class="summary-card">
                <h3>偏好依据</h3>
                <p>{{ activeRow.preferenceRationale || '暂无偏好依据' }}</p>
              </div>
              <div class="summary-card">
                <h3>摘要状态</h3>
                <p>{{ activeRow.summarized ? '本地 summary 已生成' : '尚未生成 summary' }}</p>
              </div>
              <div class="summary-card">
                <h3>建议阅读重点</h3>
                <p>{{ activeRow.abstract || activeRow.reason || '生成摘要后可获得更完整的阅读重点' }}</p>
              </div>
            </div>
          </section>
        </ElTabPane>

        <ElTabPane label="问答" name="ask">
          <section class="detail-section">
            <h3 class="section-heading">单篇提问</h3>
            <ElInput
              v-model="askQuestion"
              type="textarea"
              :rows="4"
              maxlength="500"
              show-word-limit
            />
            <div class="inline-actions">
              <ElCheckbox v-model="webEnabled">显式启用联网检索</ElCheckbox>
              <ElButton type="primary" @click="run(askAction)">
                向这篇论文提问
              </ElButton>
            </div>

            <h3 class="section-heading">选中论文集合提问</h3>
            <p class="muted-line">{{ selectedSummary }}</p>
            <ElInput
              v-model="askDateQuestion"
              type="textarea"
              :rows="4"
              maxlength="500"
              show-word-limit
            />
            <div class="inline-actions">
              <ElButton type="primary" plain @click="run(askDateAction)">
                向选中论文提问
              </ElButton>
            </div>
          </section>
        </ElTabPane>

        <ElTabPane label="对比" name="compare">
          <section class="detail-section">
            <h3 class="section-heading">对比集合</h3>
            <p class="muted-line">{{ selectedSummary }}</p>
            <div class="compare-list">
              <div
                v-for="row in selectedRows"
                :key="row.arxivId"
                class="compare-item"
              >
                <ElTag size="small">{{ row.arxivId }}</ElTag>
                <span>{{ row.title }}</span>
              </div>
            </div>
            <ElButton type="warning" class="wide-button" @click="run(compareAction)">
              对比选中论文
            </ElButton>
          </section>
        </ElTabPane>

        <ElTabPane label="反馈" name="feedback">
          <section class="detail-section">
            <h3 class="section-heading">记录反馈</h3>
            <ElInput
              v-model="feedbackNote"
              type="textarea"
              :rows="5"
              maxlength="400"
              show-word-limit
            />
            <div class="inline-actions">
              <ElCheckbox v-model="feedbackDryRun">先 dry-run 预览</ElCheckbox>
              <ElButton :type="feedbackDryRun ? 'warning' : 'danger'" @click="run(feedbackAction)">
                {{ feedbackDryRun ? '预览反馈' : '记录反馈' }}
              </ElButton>
            </div>
          </section>
        </ElTabPane>
      </ElTabs>
    </template>
  </aside>
</template>

<style scoped>
.detail-panel {
  overflow: auto;
  min-height: 0;
  border-left: 1px solid var(--app-border);
  background: var(--app-panel);
  padding: 14px;
}

.detail-tabs {
  min-height: 100%;
}

.detail-section {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.title-row {
  display: flex;
  justify-content: space-between;
  gap: 12px;
}

.detail-title {
  margin: 0;
  color: var(--app-text);
  font-size: 22px;
  font-weight: 850;
  line-height: 1.25;
}

.detail-meta,
.authors,
.muted-line {
  margin: 5px 0 0;
  color: var(--app-muted);
  font-size: 13px;
  line-height: 1.45;
}

.quick-actions,
.inline-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.summary-card {
  min-height: 112px;
  border: 1px solid var(--app-border);
  border-radius: 9px;
  background: #ffffff;
  padding: 12px;
}

.summary-card h3,
.section-heading {
  margin: 0;
  color: var(--app-text);
  font-size: 15px;
  font-weight: 800;
}

.summary-card p {
  display: -webkit-box;
  overflow: hidden;
  margin: 8px 0 0;
  color: #475569;
  font-size: 13px;
  line-height: 1.5;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 4;
}

.compare-list {
  display: grid;
  gap: 8px;
}

.compare-item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  border: 1px solid var(--app-border);
  border-radius: 8px;
  background: #ffffff;
  padding: 9px;
  color: #334155;
  font-size: 13px;
  line-height: 1.45;
}

.wide-button {
  width: 100%;
}
</style>
