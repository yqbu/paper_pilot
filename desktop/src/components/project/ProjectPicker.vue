<script setup lang="ts">
import type { ProjectValidationResult } from '../../types/paperPilot'

interface Props {
  validation: ProjectValidationResult | null
  validating: boolean
  error: string
}

defineProps<Props>()

const projectDir = defineModel<string>({ required: true })

const emit = defineEmits<{
  choose: []
  validate: []
}>()
</script>

<template>
  <div class="project-picker">
    <ElInput
      v-model="projectDir"
      class="project-input"
      clearable
      placeholder="项目目录, 留空自动识别"
      @change="emit('validate')"
    >
      <template #append>
        <ElButton :loading="validating" @click="emit('choose')">
          选择
        </ElButton>
      </template>
    </ElInput>
    <ElTag
      v-if="validation"
      class="validation-tag"
      :type="validation.valid ? 'success' : 'warning'"
      effect="plain"
    >
      {{ validation.message }}
    </ElTag>
    <ElTag v-else-if="error" class="validation-tag" type="danger" effect="plain">
      {{ error }}
    </ElTag>
  </div>
</template>

<style scoped>
.project-picker {
  display: flex;
  align-items: center;
  gap: 8px;
}

.project-input {
  width: 460px;
}

.validation-tag {
  max-width: 260px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
