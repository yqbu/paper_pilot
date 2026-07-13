import { computed, shallowRef, watch, type Ref } from 'vue'
import {
  createLibraryCounts,
  createLibraryRows,
  filterLibraryRows,
  type LibraryFilters,
  type LibraryPaperRow,
  type LibraryView,
} from '../library/libraryModel'
import type { DaySnapshot } from '../types/paperPilot'

export function useLibraryState(snapshot: Ref<DaySnapshot | null>) {
  const searchQuery = shallowRef('')
  const levelFilter = shallowRef('all')
  const statusFilter = shallowRef('all')
  const activeView = shallowRef<LibraryView>('recent')
  const selectedIds = shallowRef<string[]>([])
  const activePaperId = shallowRef('')

  const rows = computed(() => createLibraryRows(snapshot.value))
  const counts = computed(() => createLibraryCounts(rows.value))
  const filters = computed<LibraryFilters>(() => ({
    query: searchQuery.value,
    level: levelFilter.value,
    status: statusFilter.value,
    view: activeView.value,
  }))
  const visibleRows = computed(() => filterLibraryRows(rows.value, filters.value))
  const selectedRows = computed(() => {
    const ids = new Set(selectedIds.value)
    return rows.value.filter((row) => ids.has(row.arxivId))
  })
  const activePaper = computed<LibraryPaperRow | null>(() => (
    rows.value.find((row) => row.arxivId === activePaperId.value)
    ?? visibleRows.value[0]
    ?? null
  ))

  watch(rows, (nextRows) => {
    const validIds = new Set(nextRows.map((row) => row.arxivId))
    selectedIds.value = selectedIds.value.filter((id) => validIds.has(id))

    if (!activePaperId.value || !validIds.has(activePaperId.value)) {
      activePaperId.value = nextRows[0]?.arxivId ?? ''
    }
  }, { immediate: true })

  function setActiveView(view: LibraryView) {
    activeView.value = view
  }

  function setActivePaper(arxivId: string) {
    activePaperId.value = arxivId
  }

  function toggleSelection(arxivId: string) {
    const selected = selectedIds.value.includes(arxivId)
    selectedIds.value = selected
      ? selectedIds.value.filter((id) => id !== arxivId)
      : [...selectedIds.value, arxivId]
    activePaperId.value = arxivId
  }

  function clearSelection() {
    selectedIds.value = []
  }

  return {
    searchQuery,
    levelFilter,
    statusFilter,
    activeView,
    selectedIds,
    activePaperId,
    rows,
    counts,
    visibleRows,
    selectedRows,
    activePaper,
    setActiveView,
    setActivePaper,
    toggleSelection,
    clearSelection,
  }
}
