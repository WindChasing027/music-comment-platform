/**
 * 数据库运行日志 API（对应后端 db_trace + /api/db-logs*）
 */
import { httpClient } from '@/api'

export interface SqlLogEntry {
  id: number
  ts: number
  time: string
  level: 'INFO' | 'WARN' | 'ERROR' | 'DEBUG'
  op: string
  table: string
  sql: string
  rows: number
  elapsed: number
  api: string
  method: string
  client: string
  conn: number | null
  error: string | null
  db: string
}

export interface SqlLogStats {
  total: number
  qps: number
  avg_ms: number
  errors: number
  slow: number
  by_op: Record<string, number>
  uptime: number
  buffer: number
  database: string
}

export interface SqlLogPage {
  entries: SqlLogEntry[]
  stats: SqlLogStats
  subscribers?: number
}

export const sqlLogApi = {
  /** 首屏补历史 / 轮询增量 */
  page: (limit = 150, afterId = 0) =>
    httpClient.get<SqlLogPage>('db-logs', { params: { limit, after_id: afterId } }),

  /** 只看统计（不产生 SQL，不会自我污染日志） */
  stats: () => httpClient.get<SqlLogStats>('db-logs/stats'),

  /** 清空后端环形缓冲 */
  clear: () => httpClient.delete<{ ok: boolean }>('db-logs'),
}
