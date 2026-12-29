/**
 * 音乐评论分析平台 API 层
 * 对齐详细设计的 12 个 Flask 接口；后端不可用时自动回退 mock 数据，
 * 前端可独立演示，联调阶段无需改动页面代码。
 */
import { httpClient } from '@/api'
import * as mock from '@/pages/Music/mock'

/** 尝试请求后端，失败则回退 mock */
async function withFallback<T>(url: string, fallback: T | (() => T), params?: Record<string, unknown>): Promise<T> {
  try {
    const res: any = await httpClient.get(url, { params })
    // 约定：后端直接返回数据体；若包裹在 { data: ... } 中则解包
    return (res && typeof res === 'object' && 'data' in res && !('thread_id' in res) ? res.data : res) as T
  } catch {
    return typeof fallback === 'function' ? (fallback as () => T)() : fallback
  }
}

/** 全局资源筛选参数：逗号分隔的 thread_id 列表 */
function threadIdsParam(threadIds?: string[]): Record<string, unknown> | undefined {
  return threadIds?.length ? { thread_ids: threadIds.join(',') } : undefined
}

export const musicApi = {
  /** 总览榜 + 平台统计（v_resource_overview） */
  overview: () => withFallback('overview', { rows: mock.overview, summary: mock.summary }),

  /** 单资源趋势（granularity: day=stats_daily 按天 / hour=comment 按小时聚合最近 48h） */
  trend: (threadId: string, days = 30, granularity: 'day' | 'hour' = 'day') =>
    withFallback(`trend/${threadId}`, () => mock.trend(threadId, days), { days, granularity }),

  /** 蹿升热评榜（v_rising_comments，拉链表 + LAG；source=all/auto/manual，分页） */
  rising: (source: 'all' | 'auto' | 'manual' = 'all', threadIds?: string[], page = 1, perPage = 20) =>
    withFallback('rising', () => {
      const list = mock.rising.filter((r) => !threadIds?.length || threadIds.includes(r.thread_id))
      const start = (page - 1) * perPage
      return {
        rows: list.slice(start, start + perPage),
        total: list.length,
        page,
        per_page: perPage,
      }
    }, { source, page, per_page: perPage, ...threadIdsParam(threadIds) }),

  /** 回复树（递归 CTE） */
  replyTree: (commentId: number | string) => withFallback(`reply-tree/${commentId}`, mock.replyTree),

  /** 被回复 Top（分页 + 用户名搜索，支持全局资源筛选） */
  replyHot: (threadIds?: string[], page = 1, perPage = 10, q?: string) =>
    withFallback('reply-hot', () => {
      let all = mock.replyHot.filter((r) => !threadIds?.length || threadIds.includes(r.thread_id))
      if (q) all = all.filter((r) => r.user_nickname.toLowerCase().includes(q.toLowerCase()))
      return {
        total: all.length, page, per_page: perPage,
        rows: all.slice((page - 1) * perPage, page * perPage),
      }
    }, { page, per_page: perPage, q: q?.trim() || undefined, ...threadIdsParam(threadIds) }),

  /** 属地分布（v_ip_distribution，支持多资源逗号分隔） */
  ipDist: (threadIds?: string[]) =>
    withFallback('ip-dist',
      mock.ipDist.filter((r) => !threadIds?.length || threadIds.includes(r.thread_id)),
      threadIds?.length ? { thread_id: threadIds.join(',') } : undefined),

  /** 演唱会选址潜力（省份级评论量/点赞/情感聚合） */
  concertPotential: (threadIds?: string[]) =>
    withFallback('concert-potential', mock.concertPotential(threadIds), threadIdsParam(threadIds)),

  /** 采集任务列表 */
  crawlTasks: () => withFallback('crawl/tasks', mock.crawlTasks),

  /** 采集游标 */
  crawlCursors: () => withFallback('crawl/cursors', mock.crawlCursors),

  /** 采集日志（task_id 传入时查该任务的逐页日志） */
  crawlLogs: (taskId?: number) =>
    withFallback('crawl/logs', taskId ? [] : mock.crawlLogs, { task_id: taskId }),

  /** 手动批量采集（串行执行，来源标记 manual） */
  crawlBatch: (threadIds: string[]) =>
    httpClient.post('crawl/batch', { thread_ids: threadIds }).catch(() => ({ ok: true, mocked: true })),

  /** 采集目标白名单 */
  crawlTargets: () => withFallback('crawl/targets', mock.crawlTargets),

  /** 添加采集目标（纯数字网易云 ID + 类型） */
  addTarget: (payload: { resource_type: 'playlist' | 'song'; resource_id: string }) =>
    httpClient.post('crawl/targets', payload).catch(() => ({ ok: true, mocked: true })),

  /** 移除采集目标 */
  removeTarget: (targetId: number) =>
    httpClient.delete(`crawl/targets/${targetId}`).catch(() => ({ ok: true, mocked: true })),

  /** 定时采集配置（开关 + 每日时刻 + 每目标页数） */
  crawlSchedule: () => withFallback('crawl/schedule', mock.crawlSchedule),

  /** 保存定时采集配置 */
  saveCrawlSchedule: (payload: { enabled: boolean; schedule_time: string; pages_per_target: number }) =>
    httpClient.post('crawl/schedule', payload).catch(() => ({ ok: true, mocked: true })),

  /** 建采集任务（手动真实采集） */
  createTask: (payload: { thread_id: string; task_type: 'full' | 'incremental' }) =>
    httpClient.post('crawl', payload).catch(() => ({ ok: true, mocked: true })),

  /** 指标字典 */
  metricDict: () => withFallback('query/metrics', mock.metricDict),

  /** 维度字典 */
  dimensionDict: () => withFallback('query/dimensions', mock.dimensionDict),

  /** EXPLAIN 实验结果 */
  explain: () => withFallback('explain', mock.explainResult),

  /** 审计日志 */
  auditLog: () => withFallback('audit', mock.auditLog),
}

export type { OverviewRow, RisingRow, ReplyNode, CrawlTaskRow, CrawlTargetRow, ConcertPotentialRow } from '@/pages/Music/mock'
