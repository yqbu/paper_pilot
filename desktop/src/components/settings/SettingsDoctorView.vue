<script setup lang="ts">
import { invoke } from '@tauri-apps/api/core'
import { computed, shallowRef } from 'vue'
import type { DoctorResult } from '../../types/paperPilot'

interface Props {
  date: string
  projectDir: string
  projectDirLabel: string
}

const props = defineProps<Props>()

const running = shallowRef(false)
const doctor = shallowRef<DoctorResult | null>(null)
const error = shallowRef('')

const statusType = computed(() => {
  if (!doctor.value) return 'info'
  if (doctor.value.status === 'OK') return 'success'
  if (doctor.value.status === 'WARN') return 'warning'
  return 'danger'
})

async function runDoctor() {
  running.value = true
  error.value = ''

  try {
    doctor.value = await invoke<DoctorResult>('run_doctor', {
      projectDir: props.projectDir,
      date: props.date,
    })
  } catch (caught) {
    const message = caught instanceof Error ? caught.message : String(caught)
    error.value = message
    doctor.value = null
  } finally {
    running.value = false
  }
}
</script>

<template>
  <section class="settings-view">
    <div class="page-heading">
      <div>
        <h2 class="page-title">设置与 doctor</h2>
        <p class="page-meta">只显示本地检查结果, 不显示 API key 或邮箱密码</p>
      </div>
      <ElButton type="primary" :loading="running" @click="runDoctor">
        运行 doctor
      </ElButton>
    </div>

    <ElAlert
      v-if="error"
      type="error"
      :title="error"
      :closable="false"
    />

    <div class="panel">
      <h3 class="panel-title">项目设置</h3>
      <ElDescriptions :column="2" border>
        <ElDescriptionsItem label="项目目录">
          {{ projectDirLabel }}
        </ElDescriptionsItem>
        <ElDescriptionsItem label="日期">
          {{ date }}
        </ElDescriptionsItem>
        <ElDescriptionsItem label="联网策略">
          默认不联网, 仅用户触发 CLI 时联网
        </ElDescriptionsItem>
        <ElDescriptionsItem label="secret 策略">
          不读取 .env, 不显示 secret 值
        </ElDescriptionsItem>
      </ElDescriptions>
    </div>

    <div class="panel">
      <div class="doctor-heading">
        <h3 class="panel-title">doctor 输出</h3>
        <ElTag :type="statusType">{{ doctor?.status ?? '未运行' }}</ElTag>
      </div>
      <pre class="code-panel">{{ doctor?.output ?? '点击运行 doctor 查看当前日期的数据完整性。' }}</pre>
    </div>
  </section>
</template>

<style scoped>
.settings-view {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.page-heading,
.doctor-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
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
</style>
