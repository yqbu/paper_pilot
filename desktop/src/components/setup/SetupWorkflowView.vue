<script setup lang="ts">
import { computed, shallowRef } from 'vue'
import {
  createAction,
  optionalNumberArgs,
  optionalTextArgs,
  withConfig,
} from '../../commands/commandCatalog'
import CliCommandPanel from '../commands/CliCommandPanel.vue'
import type { CliCommandAction } from '../../types/paperPilot'

interface Props {
  date: string
  projectDir: string
}

const props = defineProps<Props>()
const emit = defineEmits<{
  reload: []
}>()

const configPath = shallowRef('config.yaml')
const dataDir = shallowRef('data')
const memoryDir = shallowRef('memory')
const ingestSource = shallowRef<'manual' | 'imap'>('manual')
const manualFile = shallowRef('')
const ingestLimit = shallowRef<number | null>(null)
const mailLimit = shallowRef(50)

const ingestNeedsFile = computed(() => ingestSource.value === 'manual' && manualFile.value.trim().length === 0)

const initActions = computed<CliCommandAction[]>(() => [
  createAction({
    id: 'init-project',
    label: '初始化项目',
    description: '创建 config, data, memory 和 .env 模板, 等价于 paper-pilot init.',
    command: 'init',
    args: [
      ...optionalTextArgs('--config', configPath.value),
      ...optionalTextArgs('--data-dir', dataDir.value),
      ...optionalTextArgs('--memory-dir', memoryDir.value),
    ],
    variant: 'warning',
  }),
])

const ingestActions = computed<CliCommandAction[]>(() => {
  const args = withConfig([
    '--source',
    ingestSource.value,
    '--date',
    props.date,
    ...optionalTextArgs('--file', manualFile.value),
    ...optionalNumberArgs('--limit', ingestLimit.value),
    ...optionalNumberArgs('--mail-limit', mailLimit.value),
  ], configPath.value)

  return [
    createAction({
      id: 'ingest-papers',
      label: '导入论文',
      description: '按当前来源导入 arXiv 邮件, 不会自动推荐或总结.',
      command: 'ingest',
      args,
      variant: 'primary',
      disabled: ingestNeedsFile.value,
      disabledReason: 'manual 来源需要填写邮件文本文件路径',
    }),
    createAction({
      id: 'list-mailboxes',
      label: '列出 IMAP 文件夹',
      description: '用于检查邮箱文件夹名称, 不读取邮件正文.',
      command: 'mailboxes',
      args: withConfig([], configPath.value),
      variant: 'info',
    }),
    createAction({
      id: 'list-papers',
      label: '查看当天论文',
      description: '列出当前日期已保存的论文 ID 和标题.',
      command: 'list',
      args: withConfig(['--date', props.date], configPath.value),
      variant: 'success',
    }),
  ]
})
</script>

<template>
  <section class="setup-view">
    <div class="page-heading">
      <div>
        <h2 class="page-title">项目准备</h2>
        <p class="page-meta">覆盖 init, ingest, mailboxes 和 list, 所有动作仍调用 CLI</p>
      </div>
    </div>

    <div class="workflow-grid">
      <div class="panel">
        <h3 class="panel-title">初始化参数</h3>
        <ElForm label-position="top">
          <ElFormItem label="配置文件">
            <ElInput v-model="configPath" placeholder="config.yaml" />
          </ElFormItem>
          <ElFormItem label="数据目录">
            <ElInput v-model="dataDir" placeholder="data" />
          </ElFormItem>
          <ElFormItem label="记忆目录">
            <ElInput v-model="memoryDir" placeholder="memory" />
          </ElFormItem>
        </ElForm>
      </div>

      <div class="panel">
        <h3 class="panel-title">导入参数</h3>
        <ElForm label-position="top">
          <ElFormItem label="来源">
            <ElRadioGroup v-model="ingestSource">
              <ElRadioButton label="manual">manual</ElRadioButton>
              <ElRadioButton label="imap">imap</ElRadioButton>
            </ElRadioGroup>
          </ElFormItem>
          <ElFormItem label="手动邮件文本路径">
            <ElInput
              v-model="manualFile"
              placeholder="data/emails/raw/example.txt"
              :disabled="ingestSource !== 'manual'"
            />
          </ElFormItem>
          <div class="compact-form-row">
            <ElFormItem label="论文上限">
              <ElInputNumber v-model="ingestLimit" :min="1" :max="200" controls-position="right" />
            </ElFormItem>
            <ElFormItem label="IMAP 邮件检查数">
              <ElInputNumber v-model="mailLimit" :min="1" :max="500" controls-position="right" />
            </ElFormItem>
          </div>
        </ElForm>
      </div>
    </div>

    <CliCommandPanel
      title="初始化动作"
      :project-dir="projectDir"
      :actions="initActions"
      @finished="emit('reload')"
    />

    <CliCommandPanel
      title="导入与查看动作"
      :project-dir="projectDir"
      :actions="ingestActions"
      @finished="emit('reload')"
    />
  </section>
</template>

<style scoped>
.setup-view {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.workflow-grid {
  display: grid;
  grid-template-columns: minmax(320px, 1fr) minmax(420px, 1.2fr);
  gap: 16px;
}

.compact-form-row {
  display: grid;
  grid-template-columns: repeat(2, minmax(160px, 1fr));
  gap: 12px;
}
</style>
