# 网易云音乐评论分析与热度洞察平台

数据库课程设计 · 完整可运行的 Web 应用（MySQL 8.0 + Flask + Vue3/light-blue-vue + ECharts）

## 架构

```
浏览器 ── vite :3000 ── /api 代理 ── Flask :5000 ── MySQL 8.0 (music_comment_db)
                                          │
                                    crawler/（真实采集：weapi 纯 Python 加密）
```

- **数据库**：`schema.sql` 13 表 + 4 视图 + 2 触发器（定版：删插入触发器）+ 存储过程 + 每日物化事件
- **后端**：`app.py` 17 个路由，覆盖总览 / 趋势 / 蹿升榜 / 回复树 / 四象限 / 词云 / 河流图 / 属地地图 / 用户画像 / 采集任务 / 搜索历史 / 下钻字典 / EXPLAIN 实验 / 审计日志
- **前端**：7 个业务页面（数据洞察：总览热度榜 / 蹿升热评榜 / 回复树 / IP 属地分布；用户与采集：用户画像 / 采集任务 / 搜索历史）
  （四象限、词云河流图、下钻构建器、EXPLAIN 的后端接口与数据库对象仍保留，可随时恢复页面）

## 启动

```bash
bash backend/start.sh
# 浏览器打开 http://localhost:3000
```

首次运行会自动建库（`mysql -uroot < schema.sql`）并填充种子数据（`seed.py`，1500 条评论、
楼中楼回复树、点赞拉链历史、近 30 天物化统计）。

## 四大答辩招牌对应数据链路

| 招牌 | 数据链路 |
|---|---|
| 拉链表蹿升热评榜 | `comment_snapshot`(SCD2) → `v_rising_comments`(LAG 窗口) → `/api/rising` |
| 递归 CTE 回复树 | `comment.reply_to_id` 自引用 → `WITH RECURSIVE` → `/api/reply-tree/<id>` |
| 口碑四象限 | `v_resource_overview` → 动态均值/中位数阈值 → `/api/quadrant` |
| EXPLAIN 索引优化 | `IGNORE INDEX` vs 命中 `idx_thread_time` → `/api/explain`（真实执行计划+耗时） |

## 定版改动落位

1. ~~`trg_comment_after_insert`~~ 已删除（外键时序冲突），用户统计由 `refresh_user_stats` 差值 upsert 维护
2. `liked_received_total` 漂移 → 采集端按 `SUM(当前 liked_count)` 修正
3. `crawl_task` / `crawl_cursor` 增加 `parent_comment_id`（楼中楼楼层维度）
4. 四象限阈值动态计算（后端实时算均值/中位数）

## 真实采集（可选）

```bash
export MUSIC_U=<你的登录 Cookie 值>     # 严禁硬编码
python3.11 crawler/netease.py A_PL_0_2933222749 --pages 3
```

无凭证时 `POST /api/crawl` 走模拟状态机（pending→running→success，写日志、更新 TTL）。
**安全提醒**：定题材料里的真实 `MUSIC_U` 凭证请尽快改密下线。

## 数据库账号

`music / <在 backend/.env 的 DB_PASSWORD 中配置>`（仅授权 `music_comment_db`；root 走 socket 认证）
