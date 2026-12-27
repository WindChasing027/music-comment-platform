/**
 * 音乐评论分析平台 —— mock 数据
 * 数据形状严格对齐 schema.sql（13 表 / 4 视图）与 12 个 Flask 接口，
 * 后端不可用时前端回退到这些数据，保证演示不中断。
 */

// ---------- 资源（定版采集目标：3 歌单 + h3r3 的 3 首歌） ----------
export const threads = [
  { threadId: 'A_PL_0_7368188750', type: 'playlist', name: '【h3R3】这是我能给你最后的借口', meta: '歌单 · 播放 319 万' },
  { threadId: 'A_PL_0_783605057', type: 'playlist', name: '陈雪凝', meta: '歌单 · 单曲合集' },
  { threadId: 'A_PL_0_8181670003', type: 'playlist', name: '听薛之谦热门精选', meta: '歌单 · 薛之谦精选' },
  { threadId: 'R_SO_4_1851652156', type: 'song', name: '忘不掉的你 - h3R3', meta: '歌曲 · 专辑《忘不掉的你》' },
  { threadId: 'R_SO_4_1827600686', type: 'song', name: '还是会想你 - 林达浪 / h3R3', meta: '歌曲 · 单曲' },
  { threadId: 'R_SO_4_1927693793', type: 'song', name: '再等冬天(Memories) - h3R3', meta: '歌曲 · 单曲' },
]

// ---------- 总览（v_resource_overview / GET /api/overview） ----------
export interface OverviewRow {
  thread_id: string
  resource_type: 'playlist' | 'song'
  name: string
  comment_count: number
  liked_total: number
  avg_sentiment: number
  pos_ratio: number
  heat_score: number
  first_comment_at: string
  last_comment_at: string
}

export const overview: OverviewRow[] = [
  { thread_id: 'A_PL_0_2933222749', resource_type: 'playlist', name: '华语经典永流传', comment_count: 591, liked_total: 86420, avg_sentiment: 0.6134, pos_ratio: 0.7214, heat_score: 8.2361, first_comment_at: '2017-03-12 08:21:00', last_comment_at: '2026-01-04 23:47:00' },
  { thread_id: 'R_SO_4_186016', resource_type: 'song', name: '晴天 - 周杰伦', comment_count: 238, liked_total: 152380, avg_sentiment: 0.5821, pos_ratio: 0.6893, heat_score: 7.9412, first_comment_at: '2016-05-20 10:02:00', last_comment_at: '2026-01-05 01:12:00' },
  { thread_id: 'A_PL_0_7487805161', resource_type: 'playlist', name: '深夜EMO急救站', comment_count: 342, liked_total: 22890, avg_sentiment: 0.2283, pos_ratio: 0.3145, heat_score: 6.8054, first_comment_at: '2019-11-01 00:15:00', last_comment_at: '2026-01-04 22:30:00' },
  { thread_id: 'R_SO_4_25906124', resource_type: 'song', name: '起风了 - 买辣椒也用券', comment_count: 97, liked_total: 31260, avg_sentiment: 0.7042, pos_ratio: 0.8122, heat_score: 5.5731, first_comment_at: '2020-08-15 14:40:00', last_comment_at: '2026-01-03 19:05:00' },
]

// 平台级统计卡（GET /api/overview 的 summary 字段）
export const summary = {
  total_comments: 1268,
  total_likes: 292950,
  total_users: 987,
  avg_sentiment: 0.5312,
  fresh_resources: 2,
  stale_resources: 2,
}

// 每日热度趋势（stats_daily / GET /api/trend/<thread_id>）
export function trend(threadId: string, days = 30) {
  const base = overview.find((o) => o.thread_id === threadId)?.comment_count ?? 300
  const dates: string[] = []
  const comments: number[] = []
  const heat: number[] = []
  let cnt = Math.round(base * 0.55)
  for (let i = days - 1; i >= 0; i--) {
    const d = new Date(2026, 0, 6 - i)
    dates.push(`${d.getMonth() + 1}/${d.getDate()}`)
    const delta = Math.round((Math.sin(i / 3.5) + 1.2) * 8 + Math.random() * 6)
    cnt += delta
    comments.push(delta)
    heat.push(Number((Math.log(cnt) * 1.9 + Math.random() * 0.2).toFixed(3)))
  }
  return { thread_id: threadId, dates, comments, heat }
}

// ---------- 蹿升热评榜（v_rising_comments / GET /api/rising） ----------
export interface RisingRow {
  comment_id: number
  thread_id: string
  user_nickname: string
  content: string
  prev_liked: number
  cur_liked: number
  likes_gained: number
  hours_span: number
  likes_per_hour: number
  snap_time: string
  resource_name?: string
}

export const rising: RisingRow[] = [
  { comment_id: 26696669, thread_id: 'A_PL_0_2933222749', user_nickname: '云中有锦书', content: '前奏一响，教室后排的风扇还在转，那年夏天回来了', prev_liked: 4210, cur_liked: 5873, likes_gained: 1663, hours_span: 24, likes_per_hour: 69.29, snap_time: '2026-01-05 01:00:00' },
  { comment_id: 26696801, thread_id: 'R_SO_4_186016', user_nickname: '阿卡姆uces', content: '刮风这天我试过握着你手，但偏偏雨渐渐大到我看你不见', prev_liked: 88002, cur_liked: 91267, likes_gained: 3265, hours_span: 48, likes_per_hour: 68.02, snap_time: '2026-01-04 21:00:00' },
  { comment_id: 26697012, thread_id: 'A_PL_0_2933222749', user_nickname: '晚风商店', content: '高考完的第三年，还是会在深夜单循环这张歌单', prev_liked: 980, cur_liked: 1547, likes_gained: 567, hours_span: 12, likes_per_hour: 47.25, snap_time: '2026-01-05 09:00:00' },
  { comment_id: 26697145, thread_id: 'R_SO_4_25906124', user_nickname: '岛屿失眠者', content: '从前初识这世间，万般流连，看着天边似在眼前', prev_liked: 12210, cur_liked: 12980, likes_gained: 770, hours_span: 20, likes_per_hour: 38.5, snap_time: '2026-01-04 18:00:00' },
  { comment_id: 26697230, thread_id: 'A_PL_0_7487805161', user_nickname: '凌晨四点的洛杉矶', content: '又失眠了，第 37 次来到这个歌单报到', prev_liked: 654, cur_liked: 891, likes_gained: 237, hours_span: 8, likes_per_hour: 29.63, snap_time: '2026-01-05 04:00:00' },
  { comment_id: 26697388, thread_id: 'R_SO_4_186016', user_nickname: '蒲公英的约定丶', content: '操场、夕阳、她的马尾辫，青春有名字', prev_liked: 2103, cur_liked: 2318, likes_gained: 215, hours_span: 11, likes_per_hour: 19.55, snap_time: '2026-01-04 17:00:00' },
  { comment_id: 26697402, thread_id: 'A_PL_0_2933222749', user_nickname: '南方有雨', content: '热评第一说得对，有些歌单是时代的眼泪', prev_liked: 402, cur_liked: 511, likes_gained: 109, hours_span: 7, likes_per_hour: 15.57, snap_time: '2026-01-05 02:00:00' },
  { comment_id: 26697556, thread_id: 'A_PL_0_7487805161', user_nickname: '孤寡孤寡蛙', content: '睡前一条评论，希望明天面试顺利', prev_liked: 88, cur_liked: 129, likes_gained: 41, hours_span: 5, likes_per_hour: 8.2, snap_time: '2026-01-05 00:00:00' },
]

// ---------- 回复树（递归 CTE / GET /api/reply-tree/<comment_id>） ----------
export interface ReplyNode {
  comment_id: number
  user_nickname: string
  content: string
  liked_count: number
  depth: number
  children: ReplyNode[]
}

export const replyTree: ReplyNode = {
  comment_id: 26696669,
  user_nickname: '云中有锦书',
  content: '前奏一响，教室后排的风扇还在转，那年夏天回来了',
  liked_count: 5873,
  depth: 0,
  children: [
    {
      comment_id: 26698001, user_nickname: '后桌的铅笔屑', content: '别说了，眼泪已经到眼眶了', liked_count: 412, depth: 1,
      children: [
        { comment_id: 26698110, user_nickname: '云中有锦书', content: '抱抱，大家的青春都是同一首BGM', liked_count: 208, depth: 2, children: [
          { comment_id: 26698155, user_nickname: '数不清的星星', content: '+1，我也是那年中考', liked_count: 56, depth: 3, children: [] },
          { comment_id: 26698190, user_nickname: 'orange soda', content: '中考算什么，我现在研究生毕业了还听', liked_count: 133, depth: 3, children: [] },
        ] },
      ],
    },
    {
      comment_id: 26698204, user_nickname: '数据结构与算法', content: '这条热评我盯着看了五分钟，像在看自己', liked_count: 156, depth: 1, children: [
        { comment_id: 26698288, user_nickname: '晚风商店', content: '同款感受，拉链表都能记录它今天涨了多少赞', liked_count: 61, depth: 2, children: [] },
      ],
    },
    { comment_id: 26698320, user_nickname: '路过的耳朵', content: '歌单第 7 首更绝，强烈建议连着听', liked_count: 87, depth: 1, children: [] },
  ],
}

// 被回复 Top（demo_queries 2.2）
export const replyHot = [
  { comment_id: 26696669, user_nickname: '云中有锦书', content_preview: '前奏一响，教室后排的风扇还在转…', reply_total: 9 },
  { comment_id: 26696801, user_nickname: '阿卡姆uces', content_preview: '刮风这天我试过握着你手…', reply_total: 6 },
  { comment_id: 26697012, user_nickname: '晚风商店', content_preview: '高考完的第三年，还是会在深夜…', reply_total: 4 },
]

// ---------- 属地分布（v_ip_distribution / GET /api/ip-dist） ----------
export interface IpRow { thread_id: string; ip_location: string; comment_count: number }

export const ipDist: IpRow[] = [
  { thread_id: 'A_PL_0_2933222749', ip_location: '广东', comment_count: 87 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '江苏', comment_count: 63 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '浙江', comment_count: 55 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '四川', comment_count: 52 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '山东', comment_count: 44 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '河南', comment_count: 41 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '湖南', comment_count: 38 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '湖北', comment_count: 33 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '北京', comment_count: 31 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '上海', comment_count: 29 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '福建', comment_count: 26 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '陕西', comment_count: 22 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '安徽', comment_count: 21 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '河北', comment_count: 19 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '重庆', comment_count: 18 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '辽宁', comment_count: 15 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '江西', comment_count: 13 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '云南', comment_count: 12 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '广西', comment_count: 11 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '天津', comment_count: 9 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '贵州', comment_count: 8 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '山西', comment_count: 7 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '黑龙江', comment_count: 6 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '吉林', comment_count: 5 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '内蒙古', comment_count: 4 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '甘肃', comment_count: 3 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '新疆', comment_count: 3 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '海南', comment_count: 3 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '宁夏', comment_count: 2 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '青海', comment_count: 1 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '西藏', comment_count: 1 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '香港', comment_count: 2 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '台湾', comment_count: 2 },
  { thread_id: 'A_PL_0_2933222749', ip_location: '澳门', comment_count: 1 },
]

// ---------- 定时采集配置（crawl_schedule / GET·POST /api/crawl/schedule） ----------
export const crawlSchedule = {
  enabled: false,
  schedule_time: '02:00:00',
  pages_per_target: 3,
  last_run_at: null,
}

// ---------- 采集任务（crawl_task / crawl_cursor / crawl_log / POST /api/crawl） ----------
export interface CrawlTargetRow {
  target_id: number
  thread_id: string
  resource_type: 'playlist' | 'song'
  name: string | null
  is_active: number
  added_at: string
}

export const crawlTargets: CrawlTargetRow[] = threads.map((t, i) => ({
  target_id: i + 1,
  thread_id: t.threadId,
  resource_type: t.type as 'playlist' | 'song',
  name: t.name,
  is_active: 1,
  added_at: '2026-12-17 15:00:00',
}))

export interface CrawlTaskRow {
  task_id: number
  thread_id: string
  task_type: 'full' | 'incremental'
  status: 'pending' | 'running' | 'success' | 'failed'
  trigger_source?: 'auto' | 'manual'
  total_pages: number | null
  done_pages: number
  comment_count: number
  started_at: string | null
  finished_at: string | null
  error_msg: string | null
}

export const crawlTasks: CrawlTaskRow[] = [
  { task_id: 12, thread_id: 'A_PL_0_2933222749', task_type: 'incremental', status: 'success', total_pages: 5, done_pages: 5, comment_count: 96, started_at: '2026-01-05 01:00:12', finished_at: '2026-01-05 01:01:40', error_msg: null },
  { task_id: 11, thread_id: 'R_SO_4_186016', task_type: 'incremental', status: 'success', total_pages: 8, done_pages: 8, comment_count: 153, started_at: '2026-01-04 21:00:08', finished_at: '2026-01-04 21:02:11', error_msg: null },
  { task_id: 13, thread_id: 'A_PL_0_7487805161', task_type: 'full', status: 'running', total_pages: 18, done_pages: 7, comment_count: 134, started_at: '2026-01-05 10:20:00', finished_at: null, error_msg: null },
  { task_id: 14, thread_id: 'R_SO_4_186016', task_type: 'incremental', status: 'running', total_pages: 6, done_pages: 3, comment_count: 58, started_at: '2026-01-05 10:22:31', finished_at: null, error_msg: null },
  { task_id: 10, thread_id: 'R_SO_4_25906124', task_type: 'full', status: 'failed', total_pages: 4, done_pages: 2, comment_count: 39, started_at: '2026-01-04 15:00:00', finished_at: '2026-01-04 15:03:22', error_msg: '请求超时（限速保护触发，已按游标断点）' },
  { task_id: 9, thread_id: 'A_PL_0_2933222749', task_type: 'full', status: 'pending', total_pages: null, done_pages: 0, comment_count: 0, started_at: null, finished_at: null, error_msg: null },
]

export const crawlCursors = [
  { thread_id: 'A_PL_0_2933222749', last_cursor: 'eJxLUtJyrDI2yQAArv0Exw==', last_page: 30, status: 'incomplete' },
  { thread_id: 'R_SO_4_186016', last_cursor: 'eJxLUtKwNDIwMQAAq9gEyQ==', last_page: 12, status: 'incomplete' },
  { thread_id: 'A_PL_0_7487805161', last_cursor: '', last_page: 0, status: 'complete' },
  { thread_id: 'R_SO_4_25906124', last_cursor: 'eJxLK83MSM1T8AIAqyQF0g==', last_page: 5, status: 'incomplete' },
]

export const crawlLogs = [
  { log_id: 401, task_id: 13, page_no: 7, got_count: 20, status: 'ok', message: null, elapsed_ms: 812, created_at: '2026-01-05 10:21:52' },
  { log_id: 400, task_id: 13, page_no: 6, got_count: 20, status: 'ok', message: null, elapsed_ms: 744, created_at: '2026-01-05 10:21:40' },
  { log_id: 399, task_id: 13, page_no: 5, got_count: 20, status: 'ok', message: null, elapsed_ms: 693, created_at: '2026-01-05 10:21:28' },
  { log_id: 398, task_id: 13, page_no: 4, got_count: 14, status: 'ok', message: '含 hotComments 6 条一并入库', elapsed_ms: 701, created_at: '2026-01-05 10:21:15' },
  { log_id: 397, task_id: 13, page_no: 3, got_count: 0, status: 'empty', message: '限速等待 1.5s 后重试成功', elapsed_ms: 2311, created_at: '2026-01-05 10:20:58' },
  { log_id: 396, task_id: 13, page_no: 2, got_count: 20, status: 'ok', message: null, elapsed_ms: 688, created_at: '2026-01-05 10:20:44' },
]

// ---------- 搜索历史（search_history / GET /api/history） ----------
export interface SearchHistoryRow {
  id: number
  target_type: 'playlist' | 'song' | 'keyword'
  target_id: number | null
  keyword: string | null
  name: string | null
  searched_at: string
  last_crawled_at: string | null
  is_fresh: boolean
}

export const searchHistory: SearchHistoryRow[] = [
  { id: 21, target_type: 'playlist', target_id: 2933222749, keyword: null, name: '华语经典永流传', searched_at: '2026-01-05 10:15:02', last_crawled_at: '2026-01-05 01:01:40', is_fresh: true },
  { id: 20, target_type: 'song', target_id: 186016, keyword: null, name: '晴天 - 周杰伦', searched_at: '2026-01-05 09:48:33', last_crawled_at: '2026-01-04 21:02:11', is_fresh: true },
  { id: 19, target_type: 'playlist', target_id: 7487805161, keyword: null, name: '深夜EMO急救站', searched_at: '2026-01-05 09:30:11', last_crawled_at: '2026-01-04 02:00:00', is_fresh: false },
  { id: 18, target_type: 'song', target_id: 25906124, keyword: null, name: '起风了 - 买辣椒也用券', searched_at: '2026-01-04 22:10:47', last_crawled_at: '2026-01-04 15:03:22', is_fresh: false },
  { id: 17, target_type: 'keyword', target_id: null, keyword: '爷青回', name: null, searched_at: '2026-01-04 21:55:08', last_crawled_at: null, is_fresh: false },
]

// ---------- 指标字典（GET /api/query 的元数据） ----------
export const metricDict = [
  { key: 'comment_count', name: '评论量', source: 'comment 表 GROUP BY thread_id', dims: ['thread_id', 'date', 'hour', 'province'] },
  { key: 'liked_total', name: '点赞总量', source: 'comment 表 SUM(liked_count)', dims: ['thread_id', 'date'] },
  { key: 'avg_sentiment', name: '平均情感分', source: 'comment 表 AVG(sentiment_score)（词典+规则打标）', dims: ['thread_id', 'date', 'bucket'] },
  { key: 'pos_ratio', name: '正面占比', source: 'SUM(score>=0.2)/COUNT(已打标)', dims: ['thread_id', 'date'] },
  { key: 'heat_score', name: '热度指数', source: 'stats_daily 物化表 0.4·LN(1+评论量)+0.3·LN(1+点赞)+0.3·正面占比', dims: ['thread_id', 'date'] },
  { key: 'likes_per_hour', name: '点赞增速', source: 'v_rising_comments 拉链表 LAG 窗口函数', dims: ['thread_id'] },
  { key: 'reply_total', name: '被回复数', source: 'comment 自引用 JOIN（idx_reply 索引）', dims: ['thread_id'] },
  { key: 'late_night_ratio', name: '深夜评论占比', source: 'v_user_profile 0-5 点占比', dims: ['user_id'] },
]

export const dimensionDict = [
  { key: 'thread_id', name: '资源（歌单/歌曲）' },
  { key: 'date', name: '按天' },
  { key: 'month', name: '按月' },
  { key: 'hour', name: '时段（0-23 点）' },
  { key: 'province', name: 'IP 属地省份' },
  { key: 'bucket', name: '情感桶（正面/中性/负面）' },
  { key: 'user_tier', name: '用户分层' },
]

// ---------- EXPLAIN 实验（GET /api/explain） ----------
export const explainResult = {
  query: "SELECT DATE(comment_time) d, COUNT(*) cnt FROM comment WHERE thread_id='A_PL_0_2933222749' AND comment_time BETWEEN '2025-01-01' AND '2025-12-31' GROUP BY DATE(comment_time)",
  before: { key: null, type: 'ALL', rows: 1250341, filtered: 33.2, extra: 'Using where; Using temporary; Using filesort', cost: 253188.42, elapsed_ms: 1846 },
  after: { key: 'idx_thread_time', type: 'range', rows: 38214, filtered: 100, extra: 'Using index condition', cost: 9012.77, elapsed_ms: 73 },
}

// ---------- 审计日志（audit_log） ----------
export const auditLog = [
  { audit_id: 908, table_name: 'comment', op_type: 'UPDATE', row_pk: 26696801, old_data: { liked_count: 88002 }, new_data: { liked_count: 91267 }, changed_at: '2026-01-04 21:02:11' },
  { audit_id: 907, table_name: 'comment', op_type: 'UPDATE', row_pk: 26696669, old_data: { liked_count: 4210 }, new_data: { liked_count: 5873 }, changed_at: '2026-01-05 01:01:40' },
  { audit_id: 906, table_name: 'comment', op_type: 'UPDATE', row_pk: 26697012, old_data: { liked_count: 980 }, new_data: { liked_count: 1547 }, changed_at: '2026-01-05 09:01:02' },
]
