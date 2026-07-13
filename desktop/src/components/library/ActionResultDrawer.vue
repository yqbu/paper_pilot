<script setup lang="ts">
import { computed } from 'vue'
import { formatCommandPreview } from '../../commands/commandCatalog'
import type { CliCommandResult } from '../../types/paperPilot'
import type { LibraryAction } from '../../library/libraryModel'

interface Props {
  modelValue: boolean
  title: string
  action: LibraryAction | null
  result: CliCommandResult | null
  error: string
  running: boolean
}

const props = defineProps<Props>()
const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  clear: []
}>()

const statusType = computed(() => {
  if (props.running) return 'info'
  if (props.error) return 'danger'
  if (props.result?.status === 'OK') return 'success'
  if (props.result?.status === 'WARN') return 'warning'
  if (props.result?.status === 'ERROR') return 'danger'
  return 'info'
})

function closeDrawer() {
  emit('update:modelValue', false)
}
</script>

<template>
  <ElDrawer
    :model-value="modelValue"
    direction="rtl"
    size="520px"
    class="action-result-drawer"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <template #header>
      <div class="drawer-heading">
        <div>
          <h3 class="drawer-title">{{ title }}</h3>
          <p class="drawer-subtitle">{{ action?.description ?? '查看本次操作结果' }}</p>
        </div>
        <ElTag :type="statusType">{{ running ? '运行中' : (result?.status ?? (error ? 'ERROR' : '等待')) }}</ElTag>
      </div>
    </template>

    <div class="drawer-body">
      <ElAlert
        v-if="error"
        type="error"
        :title="error"
        :closable="false"
      />

      <ElSkeleton v-if="running" :rows="5" animated />

      <pre v-if="result" class="result-output">{{ result.output }}</pre>

      <ElCollapse v-if="action || result" class="detail-collapse">
        <ElCollapseItem title="高级详情" name="details">
          <p v-if="action" class="command-detail">
            {{ formatCommandPreview(action.request) }}
          </p>
          <p v-if="result" class="command-detail">
            {{ result.command }}
          </p>
        </ElCollapseItem>
      </ElCollapse>
    </div>

    <template #footer>
      <div class="drawer-footer">
        <ElButton @click="emit('clear')">清空结果</ElButton>
        <ElButton type="primary" @click="closeDrawer">关闭</ElButton>
      </div>
    </template>
  </ElDrawer>
</template>

<style scoped>
.drawer-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
}

.drawer-title {
  margin: 0;
  color: var(--app-text);
  font-size: 18px;
  font-weight: 800;
}

.drawer-subtitle {
  margin: 4px 0 0;
  color: var(--app-muted);
  font-size: 13px;
}

.drawer-body {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.result-output {
  overflow: auto;
  max-height: 520px;
  margin: 0;
  border: 1px solid var(--app-border);
  border-radius: 8px;
  background: #f8fafc;
  color: var(--app-text);
  padding: 12px;
  font-size: 12px;
  line-height: 1.55;
  white-space: pre-wrap;
}

.detail-collapse {
  border-top: 1px solid var(--app-border);
}

.command-detail {
  margin: 0 0 8px;
  border-radius: 6px;
  background: #f1f5f9;
  color: #334155;
  padding: 8px;
  font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
  font-size: 12px;
  line-height: 1.4;
  overflow-wrap: anywhere;
}

.drawer-footer {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}
</style>
