import type {
  CliCommandRequest,
  DaySnapshot,
  PaperItem,
  ReadingStateItem,
  RecommendationItem,
  SnapshotStats,
} from '../types/paperPilot'

export type LibraryView =
  | 'recent'
  | 'pending'
  | 'all'
  | 'summarized'
  | 'feedback'
  | 'missing-index'
  | 'skipped'

export interface LibraryFilters {
  query: string
  level: string
  status: string
  view: LibraryView
}

export interface LibraryPaperRow {
  rank: number
  arxivId: string
  title: string
  authors: string[]
  date: string
  level: string
  reason: string
  preferenceRationale: string
  abstract: string
  arxivUrl: string
  pdfUrl: string
  recommended: boolean
  selected: boolean
  summarized: boolean
  indexed: boolean
  feedbackAdded: boolean
  skipped: boolean
}

export interface LibraryCounts {
  recent: number
  pending: number
  all: number
  summarized: number
  feedback: number
  missingIndex: number
  skipped: number
}

export interface LibraryAction {
  id: string
  label: string
  description: string
  request: CliCommandRequest
  confirmText: string
  variant?: 'primary' | 'success' | 'warning' | 'danger' | 'info'
  disabled?: boolean
  disabledReason?: string
}

const emptyCounts: LibraryCounts = {
  recent: 0,
  pending: 0,
  all: 0,
  summarized: 0,
  feedback: 0,
  missingIndex: 0,
  skipped: 0,
}

export function createLibraryRows(snapshot: DaySnapshot | null): LibraryPaperRow[] {
  if (!snapshot) {
    return []
  }

  const papersById = new Map<string, PaperItem>(
    snapshot.papers.map((paper) => [paper.arxiv_id, paper]),
  )
  const stateById = new Map<string, ReadingStateItem>(
    snapshot.reading_state.map((item) => [item.arxiv_id, item]),
  )
  const summarizedIds = new Set(snapshot.summarized_ids)
  const indexedIds = new Set(snapshot.indexed_ids)
  const recommendationIds = new Set(snapshot.recommendations.map((item) => item.arxiv_id))

  const recommendedRows = snapshot.recommendations.map((item) => (
    recommendationToRow(item, snapshot.date, papersById.get(item.arxiv_id), stateById.get(item.arxiv_id), summarizedIds, indexedIds)
  ))

  const paperOnlyRows = snapshot.papers
    .filter((paper) => !recommendationIds.has(paper.arxiv_id))
    .map((paper, index) => paperToRow(paper, snapshot.date, index + recommendedRows.length + 1, stateById.get(paper.arxiv_id), summarizedIds, indexedIds))

  return [...recommendedRows, ...paperOnlyRows]
}

export function filterLibraryRows(rows: LibraryPaperRow[], filters: LibraryFilters): LibraryPaperRow[] {
  const normalizedQuery = filters.query.trim().toLowerCase()

  return rows.filter((row) => (
    matchesView(row, filters.view)
    && matchesLevel(row, filters.level)
    && matchesStatus(row, filters.status)
    && matchesQuery(row, normalizedQuery)
  ))
}

export function createLibraryCounts(rows: LibraryPaperRow[]): LibraryCounts {
  if (rows.length === 0) {
    return emptyCounts
  }

  return {
    recent: rows.length,
    pending: rows.filter((row) => row.recommended && !row.summarized && !row.skipped).length,
    all: rows.length,
    summarized: rows.filter((row) => row.summarized).length,
    feedback: rows.filter((row) => row.feedbackAdded).length,
    missingIndex: rows.filter((row) => row.summarized && !row.indexed).length,
    skipped: rows.filter((row) => row.skipped).length,
  }
}

export function createLibraryStats(stats: SnapshotStats) {
  return [
    { label: '全部论文', value: stats.paperCount },
    { label: '推荐论文', value: stats.recommendationCount },
    { label: '待读论文', value: Math.max(stats.recommendationCount - stats.summarizedCount - stats.skippedCount, 0) },
    { label: '已总结', value: stats.summarizedCount },
    { label: '已反馈', value: stats.feedbackCount },
  ]
}

export function createSummarizeAction(row: LibraryPaperRow): LibraryAction {
  return createLibraryAction({
    id: `summarize-${row.arxivId}`,
    label: row.summarized ? '重新生成摘要' : '生成摘要',
    description: '下载 PDF, 抽取正文并生成本地 summary.',
    command: 'summarize',
    args: row.summarized ? [row.arxivId, '--force'] : [row.arxivId],
    confirmText: `将为 ${row.arxivId} 生成论文摘要.`,
    variant: row.summarized ? 'warning' : 'primary',
  })
}

export function createIndexAction(row: LibraryPaperRow): LibraryAction {
  return createLibraryAction({
    id: `index-${row.arxivId}`,
    label: row.indexed ? '重建索引' : '构建索引',
    description: '基于本地正文构建检索索引.',
    command: 'index',
    args: row.indexed ? [row.arxivId, '--force-index'] : [row.arxivId],
    confirmText: `将为 ${row.arxivId} 构建本地检索索引.`,
    variant: row.indexed ? 'warning' : 'success',
  })
}

export function createAskAction(row: LibraryPaperRow, question: string, webEnabled: boolean): LibraryAction {
  return createLibraryAction({
    id: `ask-${row.arxivId}`,
    label: '向这篇论文提问',
    description: '基于本地正文和索引回答单篇论文问题.',
    command: 'ask',
    args: [row.arxivId, question.trim(), ...(webEnabled ? ['--web'] : [])],
    confirmText: `将基于 ${row.arxivId} 回答问题.`,
    variant: 'primary',
    disabled: question.trim().length === 0,
    disabledReason: '请输入问题',
  })
}

export function createAskDateAction(date: string, rows: LibraryPaperRow[], question: string, webEnabled: boolean): LibraryAction {
  return createLibraryAction({
    id: 'ask-selected',
    label: '向选中论文提问',
    description: '基于选中论文集合进行跨论文问答.',
    command: 'ask-date',
    args: [
      '--date',
      date,
      '--select',
      selectionForRows(rows, 'summarized'),
      question.trim(),
      ...(webEnabled ? ['--web'] : []),
    ],
    confirmText: `将基于 ${rows.length || '已总结'} 篇论文回答问题.`,
    variant: 'primary',
    disabled: question.trim().length === 0,
    disabledReason: '请输入问题',
  })
}

export function createCompareAction(date: string, rows: LibraryPaperRow[]): LibraryAction {
  const ids = rows.map((row) => row.arxivId)
  return createLibraryAction({
    id: 'compare-selected',
    label: '对比论文',
    description: '输出结构化 Markdown 对比.',
    command: 'compare',
    args: ids.length >= 2 ? ids : ['--date', date, '--select', 'summarized'],
    confirmText: ids.length >= 2 ? `将对比 ${ids.length} 篇选中论文.` : '将对比当前日期已总结论文.',
    variant: 'warning',
    disabled: ids.length === 1,
    disabledReason: '对比至少需要两篇论文',
  })
}

export function createFeedbackAction(row: LibraryPaperRow, note: string, dryRun: boolean): LibraryAction {
  return createLibraryAction({
    id: `feedback-${row.arxivId}`,
    label: dryRun ? '预览反馈' : '记录反馈',
    description: dryRun ? '预览反馈写入内容, 不修改本地文件.' : '写入本地 feedback 日志并按 CLI 规则更新偏好.',
    command: 'feedback',
    args: [row.arxivId, '--note', note.trim(), ...(dryRun ? ['--dry-run'] : [])],
    confirmText: dryRun ? `将预览 ${row.arxivId} 的反馈.` : `将记录 ${row.arxivId} 的反馈.`,
    variant: dryRun ? 'warning' : 'danger',
    disabled: note.trim().length === 0,
    disabledReason: '请输入反馈内容',
  })
}

export function createRefreshRecommendationAction(date: string): LibraryAction {
  return createLibraryAction({
    id: 'refresh-recommendation',
    label: '刷新推荐',
    description: '重新生成当前日期推荐结果.',
    command: 'recommend',
    args: ['--date', date],
    confirmText: `将刷新 ${date} 的推荐结果.`,
    variant: 'primary',
  })
}

export function createDailyAction(date: string): LibraryAction {
  return createLibraryAction({
    id: 'daily-refresh',
    label: '刷新本地状态',
    description: '运行每日准备步骤, 跳过已有推荐并刷新报告和索引状态.',
    command: 'daily',
    args: ['--date', date, '--skip-existing-recommendation'],
    confirmText: `将刷新 ${date} 的本地阅读状态.`,
    variant: 'info',
  })
}

export function createFeedbackStatusAction(): LibraryAction {
  return createLibraryAction({
    id: 'feedback-status',
    label: '查看反馈状态',
    description: '读取本地 preference 和 feedback 日志摘要.',
    command: 'feedback-status',
    args: ['--limit', '10'],
    confirmText: '将读取本地反馈状态.',
    variant: 'info',
  })
}

function recommendationToRow(
  recommendation: RecommendationItem,
  date: string,
  paper: PaperItem | undefined,
  state: ReadingStateItem | undefined,
  summarizedIds: Set<string>,
  indexedIds: Set<string>,
): LibraryPaperRow {
  const arxivId = recommendation.arxiv_id
  return {
    rank: recommendation.rank,
    arxivId,
    title: recommendation.title || paper?.title || state?.title || arxivId,
    authors: paper?.authors ?? [],
    date,
    level: recommendation.recommendation_level || 'unknown',
    reason: recommendation.reason,
    preferenceRationale: recommendation.preference_rationale ?? '',
    abstract: paper?.abstract ?? '',
    arxivUrl: paper?.arxiv_url ?? '',
    pdfUrl: paper?.pdf_url ?? '',
    recommended: state?.recommended ?? true,
    selected: state?.selected ?? false,
    summarized: state?.summarized ?? summarizedIds.has(arxivId),
    indexed: indexedIds.has(arxivId),
    feedbackAdded: state?.feedback_added ?? false,
    skipped: state?.skipped ?? false,
  }
}

function paperToRow(
  paper: PaperItem,
  date: string,
  rank: number,
  state: ReadingStateItem | undefined,
  summarizedIds: Set<string>,
  indexedIds: Set<string>,
): LibraryPaperRow {
  return {
    rank,
    arxivId: paper.arxiv_id,
    title: paper.title,
    authors: paper.authors,
    date,
    level: 'unknown',
    reason: '',
    preferenceRationale: '',
    abstract: paper.abstract,
    arxivUrl: paper.arxiv_url,
    pdfUrl: paper.pdf_url,
    recommended: state?.recommended ?? false,
    selected: state?.selected ?? false,
    summarized: state?.summarized ?? summarizedIds.has(paper.arxiv_id),
    indexed: indexedIds.has(paper.arxiv_id),
    feedbackAdded: state?.feedback_added ?? false,
    skipped: state?.skipped ?? false,
  }
}

function matchesView(row: LibraryPaperRow, view: LibraryView) {
  if (view === 'pending') return row.recommended && !row.summarized && !row.skipped
  if (view === 'summarized') return row.summarized
  if (view === 'feedback') return row.feedbackAdded
  if (view === 'missing-index') return row.summarized && !row.indexed
  if (view === 'skipped') return row.skipped
  return true
}

function matchesLevel(row: LibraryPaperRow, level: string) {
  return level === 'all' || row.level === level
}

function matchesStatus(row: LibraryPaperRow, status: string) {
  if (status === 'all') return true
  if (status === 'recommended') return row.recommended
  if (status === 'selected') return row.selected
  if (status === 'summarized') return row.summarized
  if (status === 'indexed') return row.indexed
  if (status === 'feedback') return row.feedbackAdded
  if (status === 'skipped') return row.skipped
  if (status === 'missing-index') return row.summarized && !row.indexed
  return true
}

function matchesQuery(row: LibraryPaperRow, query: string) {
  if (!query) {
    return true
  }

  const haystack = [
    row.arxivId,
    row.title,
    row.authors.join(' '),
    row.reason,
    row.preferenceRationale,
    row.abstract,
  ].join(' ').toLowerCase()

  return haystack.includes(query)
}

function selectionForRows(rows: LibraryPaperRow[], fallback: string) {
  return rows.length > 0 ? rows.map((row) => row.arxivId).join(',') : fallback
}

function createLibraryAction(options: {
  id: string
  label: string
  description: string
  command: string
  args: string[]
  confirmText: string
  variant?: LibraryAction['variant']
  disabled?: boolean
  disabledReason?: string
}): LibraryAction {
  return {
    id: options.id,
    label: options.label,
    description: options.description,
    request: {
      command: options.command,
      args: options.args,
    },
    confirmText: options.confirmText,
    variant: options.variant,
    disabled: options.disabled,
    disabledReason: options.disabledReason,
  }
}
