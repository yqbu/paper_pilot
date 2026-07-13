export interface PaperItem {
  arxiv_id: string
  title: string
  authors: string[]
  abstract: string
  arxiv_url: string
  pdf_url: string
  source_email_id: string
  ingested_at: string
}

export interface RecommendationItem {
  rank: number
  arxiv_id: string
  title: string
  recommendation_level: 'high' | 'medium' | 'low' | 'unknown' | string
  reason: string
  preference_rationale?: string | null
}

export interface ReadingStateItem {
  arxiv_id: string
  title: string
  recommended: boolean
  selected: boolean
  summarized: boolean
  skipped: boolean
  feedback_added: boolean
  updated_at: string
}

export interface DaySnapshot {
  date: string
  papers: PaperItem[]
  recommendations: RecommendationItem[]
  reading_state: ReadingStateItem[]
  report_markdown: string
  summarized_ids: string[]
  indexed_ids: string[]
}

export interface DoctorResult {
  status: 'OK' | 'WARN' | 'ERROR'
  output: string
}

export interface ProjectValidationResult {
  project_dir: string
  valid: boolean
  missing: string[]
  message: string
}

export interface CliCommandRequest {
  command: string
  args: string[]
}

export interface CliCommandResult {
  status: 'OK' | 'WARN' | 'ERROR'
  command: string
  output: string
  success: boolean
}

export interface CliCommandAction {
  id: string
  label: string
  description: string
  request: CliCommandRequest
  variant?: 'primary' | 'success' | 'warning' | 'danger' | 'info'
  disabled?: boolean
  disabledReason?: string
}

export interface SnapshotStats {
  paperCount: number
  recommendationCount: number
  highCount: number
  mediumCount: number
  lowCount: number
  unknownCount: number
  selectedCount: number
  summarizedCount: number
  indexedCount: number
  feedbackCount: number
  skippedCount: number
  hasReport: boolean
}
