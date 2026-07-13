import type { CliCommandAction, CliCommandRequest } from '../types/paperPilot'

type CommandVariant = CliCommandAction['variant']

interface ActionOptions {
  id: string
  label: string
  description: string
  command: string
  args?: string[]
  variant?: CommandVariant
  disabled?: boolean
  disabledReason?: string
}

export interface OptionItem {
  label: string
  value: string
}

export const dailyStepOptions: OptionItem[] = [
  { label: '摄取邮件', value: 'ingest' },
  { label: '生成推荐', value: 'recommend' },
  { label: '刷新状态', value: 'status' },
  { label: '构建索引', value: 'index' },
  { label: '生成报告', value: 'report' },
]

export const selectionOptions: OptionItem[] = [
  { label: 'high 推荐', value: 'high' },
  { label: 'medium 推荐', value: 'medium' },
  { label: 'low 推荐', value: 'low' },
  { label: '已选择', value: 'selected' },
  { label: '已总结', value: 'summarized' },
  { label: '已索引', value: 'indexed' },
  { label: '已反馈', value: 'feedback' },
]

export function createAction(options: ActionOptions): CliCommandAction {
  return {
    id: options.id,
    label: options.label,
    description: options.description,
    request: {
      command: options.command,
      args: options.args ?? [],
    },
    variant: options.variant,
    disabled: options.disabled,
    disabledReason: options.disabledReason,
  }
}

export function formatCommandPreview(request: CliCommandRequest) {
  return ['paper-pilot', request.command, ...request.args.map(quoteArg)].join(' ')
}

export function splitInputList(value: string) {
  return value
    .split(/[\s,]+/)
    .map((item) => item.trim())
    .filter(Boolean)
}

export function selectionFromIds(ids: string[], fallback: string) {
  if (ids.length === 0) {
    return fallback
  }

  return ids.join(',')
}

export function optionalTextArgs(flag: string, value: string) {
  const normalized = value.trim()
  return normalized ? [flag, normalized] : []
}

export function optionalNumberArgs(flag: string, value: number | null | undefined) {
  if (value === null || value === undefined) {
    return []
  }

  return Number.isFinite(value) && value > 0 ? [flag, String(value)] : []
}

export function withConfig(args: string[], configPath: string) {
  const normalized = configPath.trim()
  return normalized ? [...args, '--config', normalized] : args
}

export function configPrefix(configPath: string) {
  const normalized = configPath.trim()
  return normalized ? ['--config', normalized] : []
}

function quoteArg(arg: string) {
  if (arg.length === 0 || /\s/.test(arg)) {
    return `"${arg.replaceAll('"', '\\"')}"`
  }

  return arg
}
