<script setup lang="ts">
import { computed, shallowRef, toRef } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import ActionResultDrawer from './ActionResultDrawer.vue'
import LibrarySidebar from './LibrarySidebar.vue'
import LibraryToolbar from './LibraryToolbar.vue'
import PaperDetailPanel from './PaperDetailPanel.vue'
import PaperList from './PaperList.vue'
import CommandCenterView from '../commands/CommandCenterView.vue'
import ProjectPicker from '../project/ProjectPicker.vue'
import SettingsDoctorView from '../settings/SettingsDoctorView.vue'
import {
  createDailyAction,
  createFeedbackStatusAction,
  createRefreshRecommendationAction,
  type LibraryAction,
  type LibraryPaperRow,
} from '../../library/libraryModel'
import { useLibraryState } from '../../composables/useLibraryState'
import { usePaperActions } from '../../composables/usePaperActions'
import type {
  DaySnapshot,
  ProjectValidationResult,
  SnapshotStats,
} from '../../types/paperPilot'

interface Props {
  projectDirLabel: string
  projectValidation: ProjectValidationResult | null
  projectValidating: boolean
  projectError: string
  snapshot: DaySnapshot | null
  stats: SnapshotStats
  loading: boolean
  error: string
}

const props = defineProps<Props>()
const emit = defineEmits<{
  chooseProject: []
  validateProject: []
  reload: []
}>()

const projectDir = defineModel<string>('projectDir', { required: true })
const date = defineModel<string>('date', { required: true })

const mode = shallowRef<'library' | 'settings' | 'advanced'>('library')
const drawerVisible = shallowRef(false)
const snapshotRef = toRef(props, 'snapshot')
const {
  searchQuery,
  levelFilter,
  statusFilter,
  activeView,
  selectedIds,
  activePaperId,
  counts,
  visibleRows,
  selectedRows,
  activePaper,
  setActiveView,
  setActivePaper,
  toggleSelection,
} = useLibraryState(snapshotRef)
const {
  running,
  error: actionError,
  result: actionResult,
  activeAction,
  activeTitle,
  runLibraryAction,
  clearActionResult,
} = usePaperActions(projectDir)

const projectValid = computed(() => props.projectValidation?.valid ?? true)
const indexHealthy = computed(() => props.stats.indexedCount > 0 || props.stats.recommendationCount === 0)

async function executeAction(action: LibraryAction) {
  if (action.disabled) {
    ElMessage.warning(action.disabledReason || '当前操作缺少必要输入')
    return
  }

  try {
    await ElMessageBox.confirm(action.confirmText, action.label, {
      confirmButtonText: '继续',
      cancelButtonText: '取消',
      type: action.variant === 'danger' ? 'warning' : 'info',
    })
  } catch {
    return
  }

  drawerVisible.value = true
  try {
    const result = await runLibraryAction(action)
    if (result.success) {
      ElMessage.success(`${action.label}完成`)
      emit('reload')
    } else {
      ElMessage.warning(`${action.label}返回警告`)
    }
  } catch (caught) {
    const message = caught instanceof Error ? caught.message : String(caught)
    ElMessage.error(message)
  }
}

function handleSummarize(row: LibraryPaperRow) {
  setActivePaper(row.arxivId)
  void executeAction({
    id: `summarize-${row.arxivId}`,
    label: row.summarized ? '重建摘要' : '生成摘要',
    description: '为选中论文生成本地 summary.',
    request: {
      command: 'summarize',
      args: row.summarized ? [row.arxivId, '--force'] : [row.arxivId],
    },
    confirmText: `将为 ${row.arxivId} 生成摘要.`,
    variant: row.summarized ? 'warning' : 'primary',
  })
}

function handleBuildIndex(row: LibraryPaperRow) {
  setActivePaper(row.arxivId)
  void executeAction({
    id: `index-${row.arxivId}`,
    label: row.indexed ? '重建索引' : '构建索引',
    description: '为选中论文构建本地检索索引.',
    request: {
      command: 'index',
      args: row.indexed ? [row.arxivId, '--force-index'] : [row.arxivId],
    },
    confirmText: `将为 ${row.arxivId} 构建索引.`,
    variant: row.indexed ? 'warning' : 'success',
  })
}

function handleAsk(row: LibraryPaperRow) {
  setActivePaper(row.arxivId)
  ElMessage.info('已在右侧详情中打开论文, 可在“问答”标签页提问')
}

function handleCompare(row: LibraryPaperRow) {
  setActivePaper(row.arxivId)
  if (!selectedIds.value.includes(row.arxivId)) {
    toggleSelection(row.arxivId)
  }
  ElMessage.info('已加入对比集合, 可在右侧“对比”标签页执行')
}

function openImportTools() {
  mode.value = 'advanced'
  ElMessage.info('导入论文需要选择来源和文件, 已打开高级工具')
}

function openSettings() {
  mode.value = 'settings'
}

function openAdvanced() {
  mode.value = 'advanced'
}

function openLibrary() {
  mode.value = 'library'
}
</script>

<template>
  <ElContainer class="library-app">
    <ElHeader class="app-topbar" height="64px">
      <div class="topbar-left">
        <ProjectPicker
          v-model="projectDir"
          :validation="projectValidation"
          :validating="projectValidating"
          :error="projectError"
          @choose="emit('chooseProject')"
          @validate="emit('validateProject')"
        />
      </div>
      <div class="topbar-status">
        <ElTag :type="projectValid ? 'success' : 'warning'" effect="plain">
          项目 {{ projectValid ? '可用' : '待检查' }}
        </ElTag>
        <ElTag :type="indexHealthy ? 'success' : 'warning'" effect="plain">
          本地索引 {{ indexHealthy ? '正常' : '待构建' }}
        </ElTag>
        <ElTag type="info" effect="plain">默认不联网</ElTag>
      </div>
    </ElHeader>

    <ElContainer class="library-frame">
      <ElAside width="230px">
        <LibrarySidebar
          :counts="counts"
          :active-view="activeView"
          :project-dir-label="projectDirLabel"
          :project-valid="projectValid"
          :index-healthy="indexHealthy"
          @select-view="setActiveView"
          @open-settings="openSettings"
        />
      </ElAside>

      <ElMain class="library-main">
        <template v-if="mode === 'library'">
          <LibraryToolbar
            v-model:date="date"
            v-model:query="searchQuery"
            v-model:level="levelFilter"
            v-model:status="statusFilter"
            :stats="stats"
            :loading="loading"
            @reload="emit('reload')"
            @import-papers="openImportTools"
            @refresh-recommendation="executeAction(createRefreshRecommendationAction(date))"
          />

          <div class="workspace">
            <section class="list-column">
              <div class="batch-bar">
                <div>
                  <strong>{{ visibleRows.length }}</strong>
                  <span> 篇论文</span>
                  <span v-if="selectedIds.length > 0"> · 已选择 {{ selectedIds.length }} 篇</span>
                </div>
                <div class="batch-actions">
                  <ElButton size="small" @click="executeAction(createDailyAction(date))">
                    刷新本地状态
                  </ElButton>
                  <ElButton size="small" @click="executeAction(createFeedbackStatusAction())">
                    反馈状态
                  </ElButton>
                  <ElButton size="small" @click="openAdvanced">
                    高级工具
                  </ElButton>
                </div>
              </div>

              <PaperList
                :rows="visibleRows"
                :selected-ids="selectedIds"
                :active-paper-id="activePaperId"
                :loading="loading"
                :error="error"
                @activate="setActivePaper"
                @toggle-selection="toggleSelection"
                @summarize="handleSummarize"
                @build-index="handleBuildIndex"
                @ask="handleAsk"
                @compare="handleCompare"
              />
            </section>

            <PaperDetailPanel
              :active-row="activePaper"
              :selected-rows="selectedRows"
              :date="date"
              @run-action="executeAction"
            />
          </div>
        </template>

        <template v-else-if="mode === 'settings'">
          <div class="secondary-header">
            <ElButton @click="openLibrary">返回论文库</ElButton>
            <ElButton type="info" plain @click="openAdvanced">高级工具</ElButton>
          </div>
          <SettingsDoctorView
            :date="date"
            :project-dir="projectDir"
            :project-dir-label="projectDirLabel"
          />
        </template>

        <template v-else>
          <div class="secondary-header">
            <ElButton @click="openLibrary">返回论文库</ElButton>
            <ElButton type="primary" plain @click="openSettings">设置与诊断</ElButton>
          </div>
          <CommandCenterView
            :date="date"
            :project-dir="projectDir"
            :selected-paper-ids="selectedIds"
            @reload="emit('reload')"
          />
        </template>
      </ElMain>
    </ElContainer>

    <ActionResultDrawer
      v-model="drawerVisible"
      :title="activeTitle"
      :action="activeAction"
      :result="actionResult"
      :error="actionError"
      :running="running"
      @clear="clearActionResult"
    />
  </ElContainer>
</template>

<style scoped>
.library-app {
  min-height: 100vh;
  color: var(--app-text);
  background: var(--app-bg);
}

.app-topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid var(--app-border);
  background: #ffffff;
  padding: 0 14px;
}

.topbar-left {
  min-width: 520px;
}

.topbar-status {
  display: flex;
  align-items: center;
  gap: 8px;
}

.library-frame {
  min-height: calc(100vh - 64px);
}

.library-main {
  overflow: hidden;
  padding: 0;
}

.workspace {
  display: grid;
  grid-template-columns: minmax(560px, 1fr) 430px;
  min-height: calc(100vh - 129px);
}

.list-column {
  display: flex;
  min-width: 0;
  min-height: 0;
  flex-direction: column;
}

.batch-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  border-bottom: 1px solid var(--app-border);
  background: #f8fbfd;
  padding: 10px 14px;
  color: #475569;
  font-size: 13px;
}

.batch-actions {
  display: flex;
  gap: 8px;
}

.secondary-header {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  border-bottom: 1px solid var(--app-border);
  background: var(--app-panel);
  padding: 12px 14px;
}
</style>
