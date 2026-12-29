# 网易云音乐评论分析与热度洞察平台 —— 本地部署包

数据库课程设计 · MySQL 8.0 + Flask + Vue3(light-blue-vue 克隆) + ECharts

```
music-comment-platform/
├── README.md            ← 本文件（部署总指南）
├── backend/             ← Flask 后端 + 数据库脚本 + 采集端
│   ├── schema.sql       建库脚本（13 表 + 4 视图 + 触发器 + 存储过程 + 事件）
│   ├── seed.py          种子数据填充（1500 条评论/楼中楼/拉链历史/物化统计）
│   ├── app.py           Flask 服务（业务接口 + SQL 运行日志接口，端口 5000）
│   ├── db_trace.py      SQL 实时追踪（环形缓冲 + SSE 推送，前端运行日志控制台的数据源）
│   ├── start.sh         一键启动脚本（Linux/Mac）
│   ├── crawler/         真实采集模块（weapi 纯 Python 加密，需 MUSIC_U 环境变量）
│   └── requirements.txt Python 依赖清单
└── frontend/            ← Vue3 前端（light-blue-vue 克隆 + 业务页面）
    ├── package.json
    ├── vite.config.ts   已配置 /api → http://localhost:5000 代理
    └── src/...
```

## 一、环境要求

| 组件 | 版本要求 | 说明 |
|---|---|---|
| MySQL | 8.0+ | 需要 CTE / 窗口函数 / 生成列 / 事件调度器 |
| Python | 3.10+（推荐 3.11） | 后端与采集端 |
| Node.js | 18+（推荐 20/22） | 前端 dev 与构建 |
| npm | 8+ | 前端依赖安装 |

## 二、部署步骤

### 1. 数据库

```bash
# ① 配置数据库连接：复制 backend/.env.example 为 backend/.env，填入你的密码
cp backend/.env.example backend/.env

# ② Linux 本机 root 可直接执行；若用 Navicat/DBeaver，先建库再导入 schema.sql
mysql -uroot < backend/schema.sql

# ③ 创建应用账号（密码取自 backend/.env 的 DB_PASSWORD）
mysql -uroot -e "CREATE USER IF NOT EXISTS 'music'@'localhost' IDENTIFIED BY '<你的DB_PASSWORD>';
CREATE USER IF NOT EXISTS 'music'@'127.0.0.1' IDENTIFIED BY '<你的DB_PASSWORD>';
GRANT ALL PRIVILEGES ON music_comment_db.* TO 'music'@'localhost';
GRANT ALL PRIVILEGES ON music_comment_db.* TO 'music'@'127.0.0.1'; FLUSH PRIVILEGES;"

# ④ 填充种子数据（演示语料，可重复执行）
python3 backend/seed.py
```

> schema.sql 使用了 DELIMITER，图形工具导入没问题；脚本含 `SET GLOBAL event_scheduler = ON`
> （需要 SUPER 权限，若被拒绝可在 MySQL 配置文件中设置 `event_scheduler=ON` 后重启）。

### 2. 后端

```bash
cd backend
pip install -r requirements.txt
python3 app.py          # 监听 http://localhost:5000
```

验证：`curl http://localhost:5000/api/overview` 返回 JSON 即成功。

### 3. 前端

```bash
cd frontend
npm install             # 国内可加 --registry=https://registry.npmmirror.com
npm run dev             # 监听 http://localhost:3000，自动代理 /api → :5000
```

浏览器打开 **http://localhost:3000**，侧边栏分两组：
「数据洞察」（分析总览/蹿升热评榜/回复树/IP 属地分布）、
「用户与采集」（采集任务管理）。

### 一键启动（Linux/Mac，可选）

```bash
bash backend/start.sh   # 自动判断 MySQL/后端/前端状态并拉起
```

## 三、数据流向与答辩招牌

| 招牌 | 数据链路 |
|---|---|
| 拉链表蹿升热评榜 | `comment_snapshot`(SCD2) → `v_rising_comments`(LAG 窗口函数) → `/api/rising` |
| 递归 CTE 回复树 | `comment.reply_to_id` 自引用 → `WITH RECURSIVE` → `/api/reply-tree/<id>` |
| 演唱会选址潜力榜 | `comment` 按省份 GROUP BY → 潜力指数（与热度指数同口径）→ `/api/concert-potential` |
| SQL 运行日志控制台 | `q/q1/exe` 统一执行层 → `db_trace` 环形缓冲 → `/api/db-logs`（分页/统计/SSE）→ 前端终端窗口 |

> 后端另预留三个接口（可用但暂未配前端页面）：口碑四象限 `/api/quadrant`
> （`v_resource_overview` + 动态均值/中位数阈值）、EXPLAIN 索引优化实验 `/api/explain`
> （`IGNORE INDEX` vs `idx_thread_time` 真实执行计划对比）、用户画像分层 `/api/user-profile`。

## 四、真实采集（可选）

```bash
export MUSIC_U=<你的网易云音乐登录 Cookie 值>   # 严禁硬编码入库
python3 backend/crawler/netease.py A_PL_0_2933222749 --pages 3
```

无凭证时前端「采集任务」页的 `POST /api/crawl` 走模拟状态机（pending→running→success，
写日志、更新 TTL 缓存），不影响演示完整性。

## 五、常见问题

1. **前端页面有数据但没走数据库**：检查 Flask 是否启动；前端在后端不可用时会自动回退 mock。
2. **端口冲突**：后端改 `app.py` 末尾 `port=5000`；前端代理同步改 `frontend/vite.config.ts`。
3. **数据库密码修改**：改 `backend/.env` 的 `DB_PASSWORD`（不要把真实密码提交到仓库）
   中的 `DB` 字典。
4. **Windows 部署**：上述 mysql 命令改在 cmd/PowerShell 或图形工具中执行即可，其余步骤相同。
5. **安全提醒**：真实采集务必用环境变量传 `MUSIC_U`，材料中出现的旧凭证请改密下线。

## 六、版本历程

### v1.3.0 桌面级玻璃主题与 SQL 运行日志（当前版本）

- **玻璃拟态 + 壁纸相册**：整页背景为可切换壁纸（设置面板内选图），侧栏/顶栏不做玻璃、卡片底色随"透明度进度条"（0 = 全透文字直接压壁纸，1 = 主题原色）；字体颜色可选（白/米白/深墨/纯黑/自定义），壁纸偏亮时不再白字融背景；主题设置面板为液态玻璃浮层，点齿轮展开、点空白收起。
- **SQL 运行日志控制台**：后端 `db_trace` 记录每条真实下发的 SQL（环形缓冲），`/api/db-logs*` 提供 分页/统计/清空/SSE 实时推送；前端侧边栏底部入口 + 可拖动/缩放/最大化的终端窗口（`Ctrl+\`` 开关），各业务页内置 SQL 摘要（带 SELECT/INSERT/DELETE/VIEW/递归 CTE 操作徽标，展开即后端真实语句）。
- **蹿升热评榜分页**：图表与榜单联动翻页（每页 20 条，页数按后端 COUNT 计算），标题动态显示 Top 区间，翻页后自动回到顶部。
- **趋势图天/小时双粒度**：右上角切换按钮；小时粒度按小时桶聚合 `comment` 表最近 48h（x 轴为"日期 + 小时"），同一天内多次采集各自可见。
- **全局体验**：顶栏全局资源筛选（v1.1.0）、楼中楼完整回复链（v1.2.0）、评论内容列限高滚动、侧边栏品牌 logo 与紧凑导航。

### v1.2.0 楼中楼完整回复链采集与全站交互优化

### v1.1.0 全局资源筛选与演唱会选址潜力榜

### v1.0.0 初版：网易云音乐评论分析与热度洞察平台
