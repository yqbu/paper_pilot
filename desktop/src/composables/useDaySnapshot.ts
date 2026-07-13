import { invoke } from '@tauri-apps/api/core'
import { computed, shallowRef, watch, type Ref } from 'vue'
import type { DaySnapshot, SnapshotStats } from '../types/paperPilot'

const emptyStats: SnapshotStats = {
  paperCount: 0,
  recommendationCount: 0,
  highCount: 0,
  mediumCount: 0,
  lowCount: 0,
  unknownCount: 0,
  selectedCount: 0,
  summarizedCount: 0,
  indexedCount: 0,
  feedbackCount: 0,
  skippedCount: 0,
  hasReport: false,
}

export function useDaySnapshot(projectDir: Ref<string>) {
  const date = shallowRef('2026-07-02')
  const snapshot = shallowRef<DaySnapshot | null>(null)
  const loading = shallowRef(false)
  const error = shallowRef('')

  const stats = computed<SnapshotStats>(() => {
    const current = snapshot.value

    if (!current) {
      return emptyStats
    }

    const levelCounts = current.recommendations.reduce(
      (counts, item) => {
        const level = item.recommendation_level || 'unknown'
        if (level === 'high') counts.high += 1
        else if (level === 'medium') counts.medium += 1
        else if (level === 'low') counts.low += 1
        else counts.unknown += 1
        return counts
      },
      { high: 0, medium: 0, low: 0, unknown: 0 },
    )

    return {
      paperCount: current.papers.length,
      recommendationCount: current.recommendations.length,
      highCount: levelCounts.high,
      mediumCount: levelCounts.medium,
      lowCount: levelCounts.low,
      unknownCount: levelCounts.unknown,
      selectedCount: current.reading_state.filter((item) => item.selected).length,
      summarizedCount: current.summarized_ids.length,
      indexedCount: current.indexed_ids.length,
      feedbackCount: current.reading_state.filter((item) => item.feedback_added).length,
      skippedCount: current.reading_state.filter((item) => item.skipped).length,
      hasReport: current.report_markdown.trim().length > 0,
    }
  })

  async function loadSnapshot() {
    loading.value = true
    error.value = ''

    try {
      snapshot.value = await invoke<DaySnapshot>('load_day_snapshot', {
        projectDir: projectDir.value,
        date: date.value,
      })
    } catch (caught) {
      const message = caught instanceof Error ? caught.message : String(caught)
      error.value = message
      snapshot.value = null
    } finally {
      loading.value = false
    }
  }

  watch([projectDir, date], () => {
    void loadSnapshot()
  }, { immediate: true })

  return {
    date,
    snapshot,
    loading,
    error,
    stats,
    loadSnapshot,
  }
}
