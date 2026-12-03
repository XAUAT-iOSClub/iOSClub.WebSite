import type {LogEntry, LogDistribution} from '../services/LogsService'

export type LogTimeRange = 'today' | 'yesterday' | '7days' | '30days'

export function parseLogTimestamp(value: string): Date {
  // SQLite 日志的无时区时间戳按 UTC 解析；已有偏移量时保留其含义。
  return new Date(/(?:z|[+-]\d{2}:?\d{2})$/i.test(value) ? value : `${value}Z`)
}

export function getLogTimeBounds(range: LogTimeRange, now = new Date()) {
  const start = new Date(now)
  const end = new Date(now)
  if (range === 'today' || range === 'yesterday') {
    start.setHours(0, 0, 0, 0)
    end.setHours(0, 0, 0, 0)
    if (range === 'yesterday') start.setDate(start.getDate() - 1)
    else end.setDate(end.getDate() + 1)
  } else {
    start.setDate(start.getDate() - (range === '7days' ? 7 : 30))
  }
  return {start: start.getTime(), end: end.getTime()}
}

export function buildLocalLogDistribution(logs: LogEntry[], range: LogTimeRange): LogDistribution[] {
  const buckets = new Map<string, LogDistribution>()
  const pad = (value: number) => String(value).padStart(2, '0')
  for (const log of logs) {
    const date = parseLogTimestamp(log.timestamp)
    if (Number.isNaN(date.getTime())) continue
    const timePoint = range === 'today' || range === 'yesterday'
      ? `${pad(date.getHours())}:00`
      : `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
    const bucket = buckets.get(timePoint) ?? {timePoint, totalCount: 0, errorCount: 0, infoCount: 0, warningCount: 0}
    bucket.totalCount++
    if (log.level === 'Error') bucket.errorCount++
    if (log.level === 'Information') bucket.infoCount++
    if (log.level === 'Warning') bucket.warningCount++
    buckets.set(timePoint, bucket)
  }
  return [...buckets.values()].sort((a, b) => a.timePoint.localeCompare(b.timePoint))
}
