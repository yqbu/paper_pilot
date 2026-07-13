import { invoke } from '@tauri-apps/api/core'
import { shallowRef, type Ref } from 'vue'
import type { CliCommandRequest, CliCommandResult } from '../types/paperPilot'

export function useCliCommand(projectDir: Ref<string>) {
  const running = shallowRef(false)
  const error = shallowRef('')
  const result = shallowRef<CliCommandResult | null>(null)

  async function runCommand(request: CliCommandRequest) {
    running.value = true
    error.value = ''

    try {
      result.value = await invoke<CliCommandResult>('run_cli_command', {
        projectDir: projectDir.value,
        request,
      })
      return result.value
    } catch (caught) {
      const message = caught instanceof Error ? caught.message : String(caught)
      error.value = message
      result.value = null
      throw caught
    } finally {
      running.value = false
    }
  }

  function clearResult() {
    error.value = ''
    result.value = null
  }

  return {
    running,
    error,
    result,
    runCommand,
    clearResult,
  }
}
