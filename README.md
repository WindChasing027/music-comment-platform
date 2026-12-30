# 网易云音乐评论分析与热度洞察平台

数据库课程设计 · MySQL 8.0 + Flask + Vue 3（light-blue-vue）+ ECharts

以网易云音乐真实评论为语料，围绕「采集 → 入库 → 分析 → 洞察」全链路展示数据库课程设计核心能力：
拉链表（SCD2）、递归 CTE、窗口函数、物化统计（存储过程 + Event）、审计触发器、实时 SQL 追踪。

![version](https://img.shields.io/badge/version-v1.4.0-blue) ![vue](https://img.shields.io/badge/Vue-3-42b883) ![flask](https://img.shields.io/badge/Flask-3-000) ![mysql](https://img.shields.io/badge/MySQL-8.0-4479a1)

---

## ✨ 功能特性

### 数据洞察
- **分析总览**：平台统计卡 + 热度趋势折线（**天 / 小时双粒度**，小时粒度按小时桶聚合最近 48h，同日多次采集各自可见）+ 点赞构成环图 + 资源热度榜（含 SQL 摘要）
- **蹿升热评榜**：拉链表 SCD2 + `LAG` 窗口函数计算点赞增速；图表与榜单**联动分页**（每页 20 条，页数按 COUNT 计算，翻页回顶）；数据来源可按 自动/手动 采集批次过滤
- **回复树**：`WITH RECURSIVE` 递归 CTE 展开楼中楼完整回复链（v1.2.0 修正时间线通道父指针），树图可缩放拖拽
- **IP 属地分布**：省份地图（amCharts）+ Top 15 省份榜 + **演唱会选址潜力榜**（与热度指数同口径，Top 15）

### 用户与采集
- **采集任务管理**：目标白名单增删（级联清除）、定时采集配置（60 秒内生效）、手动一键批量采集、任务状态机 + 逐页日志下钻

### 桌面级主题（v1.3.0）
- **玻璃拟态 + 壁纸相册**：透明度 0–100% 实时可调（0 = 卡片全透、文字直接压壁纸），字体颜色可选（白/米白/深墨/纯黑/自定义），侧栏与顶栏不做玻璃
- **SQL 运行日志控制台**：`db_trace` 记录每条真实下发的 SQL，SSE 实时推送；可拖动/缩放/最大化的终端窗口（`Ctrl+\`` 开关）
- **SQL 摘要**：各业务页内置带操作徽标（SELECT / VIEW / WITH RECURSIVE / INSERT / DELETE）的可展开 SQL，与后端执行语句逐字一致

---

## 🧬 数据链路与答辩招牌

| 招牌 | 数据链路 |
|---|---|
| 拉链表蹿升热评榜 | `comment_snapshot`(SCD2) → `v_rising_comments`(LAG 窗口函数) → `/api/rising` |
| 递归 CTE 回复树 | `comment.reply_to_id` 自引用 → `WITH RECURSIVE` → `/api/reply-tree/<id>` |
| 演唱会选址潜力榜 | `comment` 按省份 GROUP BY → 潜力指数（与热度指数同口径）→ `/api/concert-potential` |
| SQL 运行日志控制台 | `q/q1/exe` 统一执行层 → `db_trace` 环形缓冲 → `/api/db-logs`（分页/统计/SSE）→ 前端终端窗口 |

热度指数口径（日/小时粒度一致）：
`0.4·LN(1+评论量) + 0.3·LN(1+点赞总量) + 0.3·正面占比`

---

## 🗂 项目结构

```
music-comment-platform/
├── backend/
│   ├── schema.sql       建库脚本（13 表 + 4 视图 + 触发器 + 存储过程 + 事件）
│   ├── seed.py          种子数据填充（1500 条评论/楼中楼/拉链历史/物化统计）
│   ├── app.py           Flask 服务（19 个路由，端口 5000）
│   ├── db_trace.py      SQL 实时追踪（环形缓冲 + SSE 推送）
│   ├── db_config.py     数据库连接配置（读 .env）
│   ├── crawler/         真实采集模块（weapi 纯 Python 加密，需 MUSIC_U 环境变量）
│   └── requirements.txt
└── frontend/            Vue 3 前端
    ├── vite.config.ts   /api → http://localhost:5000 代理
    └── src/
        ├── pages/Music/      分析总览 / 蹿升热评榜 / 回复树 / IP 属地分布 / 采集任务
        ├── components/       SqlConsole（SQL 终端）/ SqlSnippet / 玻璃主题样式
        └── composables/      useAppearance（壁纸/透明度/字色）/ useSqlConsole
```

## 🔌 API 一览（19 个路由，全部有前端调用方）

| 分组 | 路由 |
|---|---|
| 数据洞察 | `GET /api/overview` · `GET /api/trend/<id>`（day/hour）· `GET /api/rising`（分页）· `GET /api/reply-tree/<id>` · `GET /api/reply-hot` · `GET /api/ip-dist` · `GET /api/concert-potential` |
| 采集管理 | `GET /api/crawl/tasks` · `GET /api/crawl/logs` · `GET/POST /api/crawl/targets` · `DELETE /api/crawl/targets/<id>` · `POST /api/crawl/batch` · `GET/POST /api/crawl/schedule` |
| SQL 日志 | `GET /api/db-logs` · `GET /api/db-logs/stats` · `DELETE /api/db-logs` · `GET /api/db-logs/stream`(SSE) |

---

## 🚀 快速开始

### 环境要求

| 组件 | 版本 |
|---|---|
| MySQL | 8.0+（CTE / 窗口函数 / 事件调度器） |
| Python | 3.10+（推荐 3.11） |
| Node.js | 18+（推荐 20/22） |

### 1. 数据库

```bash
cp backend/.env.example backend/.env          # 填入你的 DB_PASSWORD
mysql -uroot < backend/schema.sql             # 建库建表（含 event_scheduler = ON）
mysql -uroot -e "CREATE USER IF NOT EXISTS 'music'@'localhost' IDENTIFIED BY '<你的DB_PASSWORD>';
CREATE USER IF NOT EXISTS 'music'@'127.0.0.1' IDENTIFIED BY '<你的DB_PASSWORD>';
GRANT ALL PRIVILEGES ON music_comment_db.* TO 'music'@'localhost';
GRANT ALL PRIVILEGES ON music_comment_db.* TO 'music'@'127.0.0.1'; FLUSH PRIVILEGES;"
python3 backend/seed.py                       # 种子数据（可重复执行）
```

### 2. 后端

```bash
cd backend && pip install -r requirements.txt
python3 app.py                                # http://localhost:5000
```

### 3. 前端

```bash
cd frontend && npm install                    # 国内可加 --registry=https://registry.npmmirror.com
npm run dev                                   # http://localhost:3000
```

### 一键启动（Linux/Mac，可选）

```bash
bash backend/start.sh
```

### 真实采集（可选）

```bash
export MUSIC_U=<你的网易云音乐登录 Cookie 值>   # 严禁硬编码入库
python3 backend/crawler/netease.py A_PL_0_2933222749 --pages 3
```

无凭证时后端接口会因缺少 Cookie 失败，前端自动回退 mock 演示数据，页面照常可演示；
真实采集通过「采集任务管理」页添加白名单目标后手动/定时触发。

---

## ❓ 常见问题

1. **前端页面有数据但没走数据库**：检查 Flask 是否启动；前端在后端不可用时会自动回退 mock。
2. **端口冲突**：后端改 `app.py` 末尾 `port=5000`；前端代理同步改 `frontend/vite.config.ts`。
3. **数据库密码修改**：改 `backend/.env` 的 `DB_PASSWORD`（不要把真实密码提交到仓库）。
4. **Windows 部署**：mysql 命令在 cmd/PowerShell 或图形工具中执行即可，其余步骤相同。
5. **安全提醒**：真实采集务必用环境变量传 `MUSIC_U`。

---

## 📦 版本历程

| 版本 | 说明 |
|---|---|
| **v1.4.0** | 轻量化清理（删除 11 条无调用路由与关联死代码，移除模板遗留 Profile 页）、图表文字白色统一、潜力榜 Top 15、README 对齐 |
| v1.3.0 | 桌面级玻璃主题 + 壁纸相册 + 字色/透明度可调、SQL 运行日志控制台（db_trace + SSE）、蹿升榜联动分页、趋势图天/小时双粒度 |
| v1.2.0 | 楼中楼完整回复链采集与全站交互优化 |
| v1.1.0 | 全局资源筛选与演唱会选址潜力榜 |
| v1.0.0 | 初版：网易云音乐评论分析与热度洞察平台 |
