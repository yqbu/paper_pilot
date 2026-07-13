import { computed, shallowRef, type Ref } from 'vue'
import { useCliCommand } from './useCliCommand'
import type { LibraryAction } from '../library/libraryModel'

export function usePaperActions(projectDir: Ref<string>) {
  const { running, error, result, runCommand, clearResult } = useCliCommand(projectDir)
  const activeAction = shallowRef<LibraryAction | null>(null)

  const activeTitle = computed(() => activeAction.value?.label ?? '操作结果')

  async function runLibraryAction(action: LibraryAction) {
    if (action.disabled) {
      throw new Error(action.disabledReason || '当前操作缺少必要输入')
    }

    activeAction.value = action
    clearResult()
    return runCommand(action.request)
  }

  function clearActionResult() {
    activeAction.value = null
    clearResult()
  }

  return {
    running,
    error,
    result,
    activeAction,
    activeTitle,
    runLibraryAction,
    clearActionResult,
  }
}
