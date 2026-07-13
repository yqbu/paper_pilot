import { invoke } from '@tauri-apps/api/core'
import { open } from '@tauri-apps/plugin-dialog'
import { computed, shallowRef, watch } from 'vue'
import type { ProjectValidationResult } from '../types/paperPilot'

const storageKey = 'paper-pilot.project-dir'

export function useProject() {
  const savedProjectDir = window.localStorage.getItem(storageKey) ?? ''
  const projectDir = shallowRef(savedProjectDir)
  const projectValidation = shallowRef<ProjectValidationResult | null>(null)
  const projectValidating = shallowRef(false)
  const projectError = shallowRef('')

  const projectDirLabel = computed(() => {
    const value = projectDir.value.trim()
    return value.length > 0 ? value : '自动识别当前仓库'
  })

  function setProjectDir(value: string) {
    projectDir.value = value
  }

  async function chooseProjectDir() {
    const selected = await open({
      directory: true,
      multiple: false,
      title: '选择 Paper Pilot 项目目录',
    })

    if (typeof selected === 'string') {
      projectDir.value = selected
      await validateProjectDir()
    }
  }

  async function validateProjectDir() {
    projectValidating.value = true
    projectError.value = ''

    try {
      projectValidation.value = await invoke<ProjectValidationResult>('validate_project_dir', {
        projectDir: projectDir.value,
      })
    } catch (caught) {
      const message = caught instanceof Error ? caught.message : String(caught)
      projectError.value = message
      projectValidation.value = null
    } finally {
      projectValidating.value = false
    }
  }

  watch(projectDir, (value) => {
    window.localStorage.setItem(storageKey, value)
    void validateProjectDir()
  }, { immediate: true })

  return {
    projectDir,
    projectDirLabel,
    projectValidation,
    projectValidating,
    projectError,
    setProjectDir,
    chooseProjectDir,
    validateProjectDir,
  }
}
