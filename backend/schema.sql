-- ============================================================================
-- 网易云音乐评论分析与热度洞察平台 —— 数据库建表脚本 (schema.sql)
-- 数据库课程设计 · MySQL 8.0+ · utf8mb4
--
-- 执行方式：mysql -uroot < schema.sql
--           （脚本使用 DELIMITER，需在 mysql 客户端 / Navicat / DBeaver 中执行）
--
-- 定版增量改动（相对初版，依据真实 JSON 核查结论）：
--   ★ 删除 trg_comment_after_insert 触发器 —— 其内部 INSERT user 与
--     fk_comment_user 外键检查存在时序冲突；用户冗余统计改由采集端
--     upsert 维护（liked_received_total 按差值修正，避免只增不减漂移）
--   ★ crawl_task / crawl_cursor 增加 parent_comment_id 维度 ——
--     楼中楼楼层接口需单独建任务断点续采
--
-- 设计要点（答辩讲解顺序）：
--   1. comment 表 4 个生成列（resource_type / resource_id / ip_location / content_len）
--      —— MySQL 8 生成列 + 函数索引，采集端零解析成本
--   2. comment_snapshot 拉链表（SCD Type 2）—— 点赞增速 / 热评发酵分析的数据基础
--   3. comment.reply_to_id 自引用外键 —— 递归 CTE 回复树
--   4. FULLTEXT ngram 中文全文索引 —— 评论关键词检索
--   5. 采集侧三张表（task 状态机 / cursor 断点续采 / log 逐页留痕）
--   6. 触发器：user 冗余统计自动维护 + 评论变更审计
--   7. 存储过程 + 事件：每日自动物化 stats_daily（热度指数落库）
--   8. 视图：资源总览 / 蹿升热评榜（窗口函数）/ 用户画像
-- ============================================================================

DROP DATABASE IF EXISTS music_comment_db;
CREATE DATABASE music_comment_db DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE music_comment_db;

-- 每日物化事件依赖事件调度器
SET GLOBAL event_scheduler = ON;

-- ============================================================================
-- 一、内容层：歌单 / 歌曲 / 关联 / 用户
-- ============================================================================

-- 1. 歌单表（内容快照，TTL 缓存依据 last_crawled_at）
CREATE TABLE playlist (
    playlist_id       BIGINT UNSIGNED NOT NULL COMMENT '网易云歌单ID（URL 中 id=）',
    name              VARCHAR(255)    NOT NULL COMMENT '歌单名',
    cover_url         VARCHAR(512)    NULL     COMMENT '封面图 URL',
    creator_nickname  VARCHAR(128)    NULL     COMMENT '创建者昵称（公开信息）',
    track_count       INT UNSIGNED    NULL     COMMENT '歌曲数',
    play_count        BIGINT UNSIGNED NULL     COMMENT '播放量',
    bookmark_count    BIGINT UNSIGNED NULL     COMMENT '收藏量',
    description       TEXT            NULL     COMMENT '歌单简介',
    last_crawled_at   DATETIME(3)     NULL     COMMENT '最近一次评论采集时间（TTL 缓存判断）',
    crawl_status      ENUM('none','fresh','stale','running','failed')
                      NOT NULL DEFAULT 'none' COMMENT '采集状态',
    created_at        DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    updated_at        DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3)
                                               ON UPDATE CURRENT_TIMESTAMP(3),
    PRIMARY KEY (playlist_id)
) ENGINE=InnoDB COMMENT='歌单内容快照表';

-- 2. 歌曲表（结构同歌单，threadId 前缀 R_SO_4_）
CREATE TABLE song (
    song_id           BIGINT UNSIGNED NOT NULL COMMENT '网易云歌曲ID',
    name              VARCHAR(255)    NOT NULL COMMENT '歌曲名',
    artists           VARCHAR(255)    NULL     COMMENT '歌手（逗号分隔，来源歌曲详情接口）',
    album_name        VARCHAR(255)    NULL     COMMENT '专辑名',
    duration_ms       INT UNSIGNED    NULL     COMMENT '时长(毫秒)',
    last_crawled_at   DATETIME(3)     NULL     COMMENT '最近一次评论采集时间',
    crawl_status      ENUM('none','fresh','stale','running','failed')
                      NOT NULL DEFAULT 'none',
    created_at        DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    updated_at        DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3)
                                               ON UPDATE CURRENT_TIMESTAMP(3),
    PRIMARY KEY (song_id)
) ENGINE=InnoDB COMMENT='歌曲内容快照表';

-- 3. 歌单-歌曲关联表（M:N，来源歌单详情接口；允许空缺，课设重点在评论）
CREATE TABLE playlist_song (
    playlist_id  BIGINT UNSIGNED NOT NULL,
    song_id      BIGINT UNSIGNED NOT NULL,
    position     INT UNSIGNED    NULL COMMENT '在歌单中的曲目序号',
    PRIMARY KEY (playlist_id, song_id),
    KEY idx_song_playlist (song_id),
    CONSTRAINT fk_ps_playlist FOREIGN KEY (playlist_id) REFERENCES playlist (playlist_id),
    CONSTRAINT fk_ps_song     FOREIGN KEY (song_id)     REFERENCES song (song_id)
) ENGINE=InnoDB COMMENT='歌单-歌曲关联表';

-- 4. 用户表（仅存公开昵称与数字UID，答辩时说明合规口径）
CREATE TABLE user (
    user_id              BIGINT UNSIGNED NOT NULL COMMENT '网易云用户ID',
    nickname             VARCHAR(128)    NULL     COMMENT '公开昵称',
    avatar_url           VARCHAR(512)    NULL     COMMENT '头像URL（公开数据，供前端展示）',
    comment_count        INT UNSIGNED    NOT NULL DEFAULT 0 COMMENT '入库评论数（触发器维护）',
    liked_received_total BIGINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '获赞总量（触发器维护）',
    first_seen_at        DATETIME(3)     NULL     COMMENT '首次出现在语料中的时间',
    last_seen_at         DATETIME(3)     NULL     COMMENT '最近一次出现时间',
    PRIMARY KEY (user_id)
) ENGINE=InnoDB COMMENT='评论用户表（脱敏：仅公开字段）';

-- ============================================================================
-- 二、评论层：评论当前态 + 点赞拉链表
-- ============================================================================

-- 5. 评论表（当前态）—— 核心事实表
CREATE TABLE comment (
    comment_id     BIGINT UNSIGNED NOT NULL COMMENT '网易云评论ID（幂等入库唯一键）',
    thread_id      VARCHAR(64)     NOT NULL COMMENT '资源线程ID：A_PL_0_歌单id / R_SO_4_歌曲id',
    user_id        BIGINT UNSIGNED NOT NULL COMMENT '评论用户ID',
    user_nickname  VARCHAR(128)    NULL     COMMENT '昵称冗余列（读多写少，适度反范式免 JOIN）',
    content        TEXT            NOT NULL COMMENT '评论文本',
    liked_count    INT UNSIGNED    NOT NULL DEFAULT 0 COMMENT '点赞数（当前值，历史见拉链表）',
    reply_count    INT UNSIGNED    NOT NULL DEFAULT 0 COMMENT '回复数',
    reply_to_id    BIGINT UNSIGNED NULL     COMMENT '被回复的评论ID（自引用，来源 beReplied/parentCommentId）',
    comment_time   DATETIME(3)     NOT NULL COMMENT '评论时间（来源 time 毫秒时间戳）',
    is_hot         TINYINT(1)      NOT NULL DEFAULT 0 COMMENT '是否官方热评（来源 hotComments）',
    sentiment_score DECIMAL(4,3)   NULL     COMMENT '情感得分[-1,1]，词典+规则打标，NULL=未打标',
    sentiment_confidence DECIMAL(4,3) NULL   COMMENT '打标置信度[0,1]',
    raw_json       JSON            NOT NULL COMMENT 'API 原始响应兜底（生成列数据源）',
    resource_type  VARCHAR(16)     GENERATED ALWAYS AS (
                       CASE WHEN LEFT(thread_id, 4) = 'A_PL' THEN 'playlist'
                            WHEN LEFT(thread_id, 4) = 'R_SO' THEN 'song'
                            ELSE LEFT(thread_id, 4) END
                   ) STORED COMMENT '资源类型（生成列）',
    resource_id    BIGINT UNSIGNED GENERATED ALWAYS AS (
                       CAST(SUBSTRING_INDEX(thread_id, '_', -1) AS UNSIGNED)
                   ) STORED COMMENT '资源ID（生成列，从 threadId 尾段解析）',
    ip_location    VARCHAR(64)     GENERATED ALWAYS AS (
                       JSON_UNQUOTE(JSON_EXTRACT(raw_json, '$.ipLocation.location'))
                   ) STORED COMMENT 'IP 属地省份（生成列，从 raw_json 提取）',
    content_len    INT UNSIGNED    GENERATED ALWAYS AS (
                       CHAR_LENGTH(content)
                   ) STORED COMMENT '评论长度（生成列，供长度分布分析）',
    created_at     DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    updated_at     DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3)
                                            ON UPDATE CURRENT_TIMESTAMP(3),
    PRIMARY KEY (comment_id),
    KEY idx_thread_time (thread_id, comment_time)          COMMENT '资源维度时间序列聚合',
    KEY idx_user_time (user_id, comment_time)              COMMENT '用户维度画像查询',
    KEY idx_thread_liked (thread_id, liked_count DESC)     COMMENT '资源内热评排序（降序索引）',
    KEY idx_reply (reply_to_id)                            COMMENT '回复链反查',
    KEY idx_ip_location (ip_location)                      COMMENT '属地分布（生成列索引）',
    KEY idx_hot (is_hot, thread_id),
    FULLTEXT KEY ft_content (content) WITH PARSER ngram    COMMENT '中文全文检索（ngram）',
    CONSTRAINT fk_comment_user FOREIGN KEY (user_id) REFERENCES user (user_id),
    CONSTRAINT fk_comment_reply FOREIGN KEY (reply_to_id) REFERENCES comment (comment_id)
) ENGINE=InnoDB COMMENT='评论当前态表（核心事实表）';

-- 6. 评论点赞拉链表（SCD Type 2）—— 招牌设计
--    采集规则：新采集值 != 当前快照值 时，
--      UPDATE 旧快照 SET valid_to = 采集时间, is_current = 0
--      INSERT  新快照 (valid_from = 采集时间, is_current = 1)
CREATE TABLE comment_snapshot (
    snapshot_id  BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    comment_id   BIGINT UNSIGNED NOT NULL COMMENT '评论ID',
    liked_count  INT UNSIGNED    NOT NULL COMMENT '该时点的点赞数',
    valid_from   DATETIME(3)     NOT NULL COMMENT '生效起（=采集时间）',
    valid_to     DATETIME(3)     NULL     COMMENT '失效止（NULL=当前态）',
    is_current   TINYINT(1)      NOT NULL DEFAULT 1 COMMENT '是否当前态',
    crawled_at   DATETIME(3)     NOT NULL COMMENT '采集时间',
    source       ENUM('auto','manual') NOT NULL DEFAULT 'manual' COMMENT '采集批次来源：auto=定时 manual=手动',
    UNIQUE KEY uk_comment_validfrom (comment_id, valid_from),
    KEY idx_snapshot_current (comment_id, is_current),
    CONSTRAINT fk_snapshot_comment FOREIGN KEY (comment_id) REFERENCES comment (comment_id)
) ENGINE=InnoDB COMMENT='评论点赞数拉链表（SCD Type 2，支持点赞增速/发酵分析）';

-- ============================================================================
-- 三、采集层：任务状态机 / 断点续采 / 逐页日志
-- ============================================================================

-- 7. 采集任务表（状态机）
CREATE TABLE crawl_task (
    task_id        BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    thread_id      VARCHAR(64)  NOT NULL COMMENT '目标资源线程ID',
    parent_comment_id BIGINT UNSIGNED NULL COMMENT '楼中楼根评论ID（楼层采集维度，主评论采集为 NULL）',
    task_type      ENUM('full','incremental') NOT NULL DEFAULT 'full' COMMENT '全量/增量',
    status         ENUM('pending','running','success','failed') NOT NULL DEFAULT 'pending',
    trigger_source ENUM('auto','manual') NOT NULL DEFAULT 'manual' COMMENT '触发来源：auto=定时 manual=手动',
    total_pages    INT UNSIGNED    NULL COMMENT '计划页数',
    done_pages     INT UNSIGNED    NOT NULL DEFAULT 0 COMMENT '已完成页数',
    comment_count  INT UNSIGNED    NOT NULL DEFAULT 0 COMMENT '本次采集入库评论数',
    error_msg      VARCHAR(500)    NULL COMMENT '失败原因（留痕）',
    started_at     DATETIME(3)     NULL,
    finished_at    DATETIME(3)     NULL,
    created_at     DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    KEY idx_task_status (status, created_at),
    KEY idx_task_thread (thread_id, created_at)
) ENGINE=InnoDB COMMENT='采集任务表（pending→running→success/failed）';

-- 8. 游标表（断点续采：进程中断后按 last_cursor 接着翻页）
CREATE TABLE crawl_cursor (
    thread_id    VARCHAR(64) NOT NULL COMMENT '资源线程ID',
    parent_comment_id BIGINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '楼中楼根评论ID（0=主评论）',
    last_cursor  VARCHAR(64) NULL     COMMENT '最后返回的翻页游标',
    last_page    INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '已翻到的页码',
    status       ENUM('incomplete','complete') NOT NULL DEFAULT 'incomplete',
    updated_at   DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
    PRIMARY KEY (thread_id, parent_comment_id)
) ENGINE=InnoDB COMMENT='翻页游标表（断点续采，含楼中楼楼层维度）';

-- 8.5 采集目标白名单（课设定版：管理页面可直接增删，采集端只采白名单内资源）
CREATE TABLE crawl_target (
    target_id     BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    thread_id     VARCHAR(64) NOT NULL UNIQUE COMMENT 'A_PL_0_x / R_SO_4_x',
    resource_type ENUM('playlist','song') NOT NULL,
    name          VARCHAR(255) NULL COMMENT '真实资源名（添加时经接口解析）',
    is_active     TINYINT(1)  NOT NULL DEFAULT 1,
    added_at      DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3)
) ENGINE=InnoDB COMMENT='采集目标白名单（页面可增删）';

-- 9. 采集日志表（逐页留痕，可复盘采集速率与失败页）
CREATE TABLE crawl_log (
    log_id      BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    task_id     BIGINT UNSIGNED NOT NULL,
    page_no     INT UNSIGNED    NOT NULL,
    got_count   INT UNSIGNED    NOT NULL DEFAULT 0 COMMENT '本页获取评论数',
    status      ENUM('ok','empty','failed') NOT NULL DEFAULT 'ok',
    message     VARCHAR(500)    NULL,
    elapsed_ms  INT UNSIGNED    NULL COMMENT '本页请求耗时(毫秒)',
    created_at  DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    KEY idx_log_task (task_id, page_no),
    CONSTRAINT fk_log_task FOREIGN KEY (task_id) REFERENCES crawl_task (task_id)
) ENGINE=InnoDB COMMENT='采集逐页日志表';

-- 10.5 定时采集配置（单行表：开关 + 每日时刻，管理页面可改）
CREATE TABLE crawl_schedule (
    id              TINYINT UNSIGNED PRIMARY KEY,
    enabled         TINYINT(1)   NOT NULL DEFAULT 0 COMMENT '定时采集开关',
    schedule_time   TIME         NOT NULL DEFAULT '02:00:00' COMMENT '每日采集时刻',
    pages_per_target INT UNSIGNED NOT NULL DEFAULT 3 COMMENT '每目标每批次页数',
    last_run_at     DATETIME(3)  NULL COMMENT '最近一次自动采集时间',
    updated_at      DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3)
                                 ON UPDATE CURRENT_TIMESTAMP(3)
) ENGINE=InnoDB COMMENT='定时采集配置（单行表，页面可改）';

-- ============================================================================
-- 四、分析层：物化统计表（前端只查这里，不现算大聚合）
-- ============================================================================

-- 10. 每日物化统计表（存储过程 + 事件自动刷新）
--     热度指数 heat_score = 0.4*LN(1+评论量) + 0.3*LN(1+点赞总量) + 0.3*正面占比
--     （累计口径：截至 stat_date 当日 24:00；权重可调，答辩可讲模型）
CREATE TABLE stats_daily (
    stat_id       BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    thread_id     VARCHAR(64)  NOT NULL COMMENT '资源线程ID',
    stat_date     DATE         NOT NULL,
    comment_count INT UNSIGNED    NOT NULL DEFAULT 0 COMMENT '累计评论数',
    liked_total   BIGINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '累计点赞总量',
    avg_sentiment DECIMAL(5,4) NULL COMMENT '平均情感分',
    pos_ratio     DECIMAL(5,4) NULL COMMENT '正面评论占比（score>=0.2 且已打标）',
    heat_score    DECIMAL(10,4) NOT NULL DEFAULT 0 COMMENT '热度指数',
    refreshed_at  DATETIME(3)  NOT NULL COMMENT '本次刷新时间',
    UNIQUE KEY uk_thread_date (thread_id, stat_date),
    KEY idx_heat (stat_date, heat_score DESC)
) ENGINE=InnoDB COMMENT='每日物化统计表（热度指数）';

-- 11. 关键词词频物化表（jieba 分词后落库，词云/热搜词直接查此表）
CREATE TABLE keyword_count (
    id        BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    thread_id VARCHAR(64) NOT NULL,
    stat_date DATE        NOT NULL,
    keyword   VARCHAR(64) NOT NULL,
    freq      INT UNSIGNED NOT NULL DEFAULT 0,
    UNIQUE KEY uk_thread_date_kw (thread_id, stat_date, keyword),
    KEY idx_kw (keyword)
) ENGINE=InnoDB COMMENT='关键词词频物化表';

-- ============================================================================
-- 五、交互与审计：搜索历史 / 审计日志
-- ============================================================================

-- 12. 搜索历史表（只存"谁在何时搜了什么"，外键指向内容表，不冗余内容——保持范式）
--     查询流程：命中历史 → 查本地库 → last_crawled_at 距今<24h 直接返回（不调API）
--     → 过期/不存在才触发采集任务
CREATE TABLE search_history (
    id          BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id     BIGINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '平台用户ID（课设单用户=1）',
    target_type ENUM('playlist','song','keyword') NOT NULL,
    target_id   BIGINT UNSIGNED NULL COMMENT '指向 playlist/song（keyword 类型为 NULL，多态不设外键）',
    keyword     VARCHAR(255)    NULL COMMENT '搜索关键词（keyword 类型时使用）',
    searched_at DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    KEY idx_hist_user (user_id, searched_at DESC),
    KEY idx_hist_target (target_type, target_id)
) ENGINE=InnoDB COMMENT='搜索历史表（TTL 缓存命中入口）';

-- 13. 审计日志表（触发器自动写入，演示 comment 点赞变化轨迹）
CREATE TABLE audit_log (
    audit_id   BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    table_name VARCHAR(64)  NOT NULL,
    op_type    ENUM('INSERT','UPDATE','DELETE') NOT NULL,
    row_pk     BIGINT UNSIGNED NOT NULL COMMENT '变更行主键',
    old_data   JSON         NULL,
    new_data   JSON         NULL,
    changed_at DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    KEY idx_audit_row (table_name, row_pk, changed_at)
) ENGINE=InnoDB COMMENT='审计日志表（触发器写入）';

-- ============================================================================
-- 六、视图层
-- ============================================================================

-- 6.1 资源总览视图（歌单/歌曲对比页的数据源）
CREATE VIEW v_resource_overview AS
SELECT thread_id,
       MAX(resource_type)                                          AS resource_type,
       MAX(resource_id)                                            AS resource_id,
       COUNT(*)                                                    AS comment_count,
       COALESCE(SUM(liked_count), 0)                               AS liked_total,
       ROUND(AVG(sentiment_score), 4)                              AS avg_sentiment,
       ROUND(COALESCE(SUM(sentiment_score >= 0.2)
             / NULLIF(SUM(sentiment_score IS NOT NULL), 0), 0), 4) AS pos_ratio,
       ROUND(0.4 * LN(1 + COUNT(*))
             + 0.3 * LN(1 + COALESCE(SUM(liked_count), 0))
             + 0.3 * COALESCE(SUM(sentiment_score >= 0.2)
                   / NULLIF(SUM(sentiment_score IS NOT NULL), 0), 0.5), 4) AS heat_score,
       MIN(comment_time)                                           AS first_comment_at,
       MAX(comment_time)                                           AS last_comment_at
FROM comment
GROUP BY thread_id;

-- 6.2 蹿升热评视图（拉链表 + LAG 窗口函数：24h 点赞增速）
-- 注意：liked_count 为 BIGINT UNSIGNED，必须 CAST 成 SIGNED 再相减，
--       否则"掉赞"（cur < prev）时无符号减法下溢直接报错 1690
CREATE OR REPLACE VIEW v_rising_comments AS
WITH pairs AS (
    SELECT comment_id,
           liked_count,
           valid_from,
           LAG(liked_count) OVER w AS prev_liked,
           LAG(valid_from)  OVER w AS prev_from,
           is_current
    FROM comment_snapshot
    WINDOW w AS (PARTITION BY comment_id ORDER BY valid_from)
)
SELECT p.comment_id,
       c.thread_id,
       c.user_nickname,
       c.content,
       p.prev_liked,
       p.liked_count                                       AS cur_liked,
       CAST(p.liked_count AS SIGNED) - CAST(p.prev_liked AS SIGNED)
                                                           AS likes_gained,
       TIMESTAMPDIFF(HOUR, p.prev_from, p.valid_from)      AS hours_span,
       ROUND((CAST(p.liked_count AS SIGNED) - CAST(p.prev_liked AS SIGNED))
             / GREATEST(TIMESTAMPDIFF(HOUR, p.prev_from, p.valid_from), 1), 2)
                                                           AS likes_per_hour,
       p.valid_from                                        AS snap_time
FROM pairs p
JOIN comment c ON c.comment_id = p.comment_id
WHERE p.is_current = 1
  AND p.prev_liked IS NOT NULL
  AND CAST(p.liked_count AS SIGNED) > CAST(p.prev_liked AS SIGNED);

-- 6.3 用户画像视图（分层：铁粉/水军特征一目了然）
CREATE VIEW v_user_profile AS
SELECT u.user_id,
       u.nickname,
       u.comment_count,
       u.liked_received_total,
       COUNT(DISTINCT c.thread_id)                                AS resource_count,
       ROUND(AVG(c.content_len), 1)                               AS avg_content_len,
       ROUND(SUM(HOUR(c.comment_time) BETWEEN 0 AND 5) / COUNT(*), 4) AS late_night_ratio,
       ROUND(AVG(c.sentiment_score), 4)                           AS avg_sentiment
FROM user u
JOIN comment c ON c.user_id = u.user_id
GROUP BY u.user_id, u.nickname, u.comment_count, u.liked_received_total;

-- 6.4 属地分布视图（省份 GROUP BY，前端画地图）
CREATE VIEW v_ip_distribution AS
SELECT thread_id, ip_location, COUNT(*) AS comment_count
FROM comment
WHERE ip_location IS NOT NULL AND ip_location <> ''
GROUP BY thread_id, ip_location;

-- ============================================================================
-- 七、存储过程 + 事件（每日自动物化）
-- ============================================================================

DELIMITER $$

-- 存储过程：刷新 stats_daily（可手动 CALL proc_refresh_stats_daily('2026-01-01');）
CREATE PROCEDURE proc_refresh_stats_daily(IN p_date DATE)
BEGIN
    DELETE FROM stats_daily WHERE stat_date = p_date;
    INSERT INTO stats_daily
        (thread_id, stat_date, comment_count, liked_total,
         avg_sentiment, pos_ratio, heat_score, refreshed_at)
    SELECT thread_id,
           p_date,
           COUNT(*),
           COALESCE(SUM(liked_count), 0),
           ROUND(AVG(sentiment_score), 4),
           ROUND(COALESCE(SUM(sentiment_score >= 0.2)
                 / NULLIF(SUM(sentiment_score IS NOT NULL), 0), 0), 4),
           ROUND(0.4 * LN(1 + COUNT(*))
                 + 0.3 * LN(1 + COALESCE(SUM(liked_count), 0))
                 + 0.3 * COALESCE(SUM(sentiment_score >= 0.2)
                       / NULLIF(SUM(sentiment_score IS NOT NULL), 0), 0.5), 4),
           NOW(3)
    FROM comment
    WHERE comment_time < p_date + INTERVAL 1 DAY   -- 累计口径：截至当日 24:00
    GROUP BY thread_id;
END$$

-- 事件：每天 01:00 自动刷新（需要 event_scheduler = ON，脚本开头已设置）
CREATE EVENT evt_refresh_stats_daily
ON SCHEDULE EVERY 1 DAY
STARTS (TIMESTAMP(CURRENT_DATE + INTERVAL 1 DAY) + INTERVAL 1 HOUR)
DO CALL proc_refresh_stats_daily(CURRENT_DATE)$$

-- 触发器（定版改动：删除原 trg_comment_after_insert —— 与 fk_comment_user
-- 外键检查时序冲突，用户冗余统计由采集端 upsert 维护，见 crawler/upsert 逻辑）

-- 触发器：评论点赞数变化 → 审计留痕（与拉链表互为印证，可做数据一致性讲解）
CREATE TRIGGER trg_comment_after_update
AFTER UPDATE ON comment FOR EACH ROW
BEGIN
    IF OLD.liked_count <> NEW.liked_count THEN
        INSERT INTO audit_log (table_name, op_type, row_pk, old_data, new_data, changed_at)
        VALUES ('comment', 'UPDATE', NEW.comment_id,
                JSON_OBJECT('liked_count', OLD.liked_count),
                JSON_OBJECT('liked_count', NEW.liked_count),
                NOW(3));
    END IF;
END$$

DELIMITER ;

-- ============================================================================
-- 完成提示
--   SHOW TABLES;              -- 13 张表
--   SHOW FULL TABLES;         -- 含 4 个视图
--   SHOW EVENTS;              -- 每日物化事件
--   示例分析查询见 demo_queries.sql
-- ============================================================================
