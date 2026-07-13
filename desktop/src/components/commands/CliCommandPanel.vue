<script setup lang="ts">
import { computed, shallowRef } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { formatCommandPreview } from '../../commands/commandCatalog'
import { useCliCommand } from '../../composables/useCliCommand'
import type { CliCommandAction } from '../../types/paperPilot'

interface Props {
  title: string
  projectDir: string
  actions: CliCommandAction[]
}

const props = defineProps<Props>()
const emit = defineEmits<{
  finished: []
}>()

const projectDirRef = computed(() => props.projectDir)
const { running, error, result, runCommand, clearResult } = useCliCommand(projectDirRef)
const runningActionId = shallowRef('')

async function executeAction(action: CliCommandAction) {
  if (action.disabled) {
    ElMessage.warning(action.disabledReason || '当前命令缺少必要输入')
    return
  }

  clearResult()

  const preview = formatCommandPreview(action.request)
  try {
    await ElMessageBox.confirm(preview, action.label, {
      confirmButtonText: '执行',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }

  runningActionId.value = action.id
  try {
    const commandResult = await runCommand(action.request)
    if (commandResult.success) {
      ElMessage.success('CLI 命令执行完成')
    } else {
      ElMessage.warning('CLI 命令返回非零状态')
    }
    emit('finished')
  } catch {
    ElMessage.error('CLI 命令执行失败')
  } finally {
    runningActionId.value = ''
  }
}

async function copyAction(action: CliCommandAction) {
  const preview = formatCommandPreview(action.request)
  try {
    await navigator.clipboard.writeText(preview)
    ElMessage.success('命令已复制')
  } catch {
    ElMessage.warning('当前环境无法写入剪贴板')
  }
}
</script>

<template>
  <section class="command-panel panel">
    <div class="command-heading">
      <h3 class="panel-title">{{ title }}</h3>
      <ElButton size="small" text @click="clearResult">
        清空输出
      </ElButton>
    </div>

    <ElEmpty v-if="actions.length === 0" description="暂无可执行动作" />

    <div v-else class="action-list">
      <article
        v-for="action in actions"
        :key="action.id"
        class="action-card"
        :class="{ 'action-card-disabled': action.disabled }"
      >
        <div class="action-copy">
          <h4 class="action-title">{{ action.label }}</h4>
          <p class="action-description">{{ action.description }}</p>
          <code class="command-preview">{{ formatCommandPreview(action.request) }}</code>
          <ElAlert
            v-if="action.disabled && action.disabledReason"
            class="disabled-alert"
            type="warning"
            :closable="false"
            :title="action.disabledReason"
          />
        </div>
        <div class="action-buttons">
          <ElButton size="small" @click="copyAction(action)">
            复制
          </ElButton>
          <ElButton
            size="small"
            :type="action.variant ?? 'primary'"
            :disabled="action.disabled || (running && runningActionId !== action.id)"
            :loading="running && runningActionId === action.id"
            @click="executeAction(action)"
          >
            执行
          </ElButton>
        </div>
      </article>
    </div>

    <ElAlert
      v-if="error"
      type="error"
      :title="error"
      :closable="false"
    />

    <pre v-if="result" class="code-panel">{{ result.command }}

Status: {{ result.status }}

{{ result.output }}</pre>
  </section>
</template>

<style scoped>
.command-panel {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.command-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.action-list {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
  gap: 10px;
}

.action-card {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  border: 1px solid #d8dee9;
  border-radius: 8px;
  background: #f8fafc;
  padding: 12px;
}

.action-card-disabled {
  opacity: 0.72;
}

.action-copy {
  min-width: 0;
}

.action-title {
  margin: 0;
  color: #111827;
  font-size: 14px;
  font-weight: 700;
}

.action-description {
  margin: 0;
  color: #667085;
  font-size: 12px;
  line-height: 1.45;
}

.command-preview {
  display: block;
  overflow: hidden;
  margin-top: 8px;
  border-radius: 6px;
  background: #ffffff;
  color: #344054;
  padding: 7px 8px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.disabled-alert {
  margin-top: 8px;
}

.action-buttons {
  display: flex;
  flex-shrink: 0;
  align-items: flex-start;
  gap: 6px;
}
</style>
