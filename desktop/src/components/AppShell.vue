<script setup lang="ts">
import LibraryShell from './library/LibraryShell.vue'
import { useDaySnapshot } from '../composables/useDaySnapshot'
import { useProject } from '../composables/useProject'

const {
  projectDir,
  projectDirLabel,
  projectValidation,
  projectValidating,
  projectError,
  chooseProjectDir,
  validateProjectDir,
} = useProject()
const { date, snapshot, loading, error, stats, loadSnapshot } = useDaySnapshot(projectDir)
</script>

<template>
  <LibraryShell
    v-model:project-dir="projectDir"
    v-model:date="date"
    :project-dir-label="projectDirLabel"
    :project-validation="projectValidation"
    :project-validating="projectValidating"
    :project-error="projectError"
    :snapshot="snapshot"
    :stats="stats"
    :loading="loading"
    :error="error"
    @choose-project="chooseProjectDir"
    @validate-project="validateProjectDir"
    @reload="loadSnapshot"
  />
</template>
