# -*- coding: utf-8 -*-
"""
app.py —— 网易云音乐评论分析与热度洞察平台 · Flask 后端
对齐详细设计的 12 组接口（17 个路由），前端 vite 代理 /api → http://localhost:5000。

启动：python3.11 app.py   （依赖：MySQL 8.0 已导入 schema.sql 并执行 seed.py）
"""
import json
import queue
import re
import threading
import time
import datetime as dt
from decimal import Decimal

from flask import Flask, jsonify, request, Response, stream_with_context, has_request_context
from flask_cors import CORS
import pymysql

from db_config import DB_HOST, DB_USER, DB_PASSWORD, DB_NAME
from db_trace import tracer

app = Flask(__name__)
CORS(app)

DB = dict(host=DB_HOST, user=DB_USER, password=DB_PASSWORD,
          database=DB_NAME, charset="utf8mb4",
          cursorclass=pymysql.cursors.DictCursor, autocommit=True)
tracer.database = DB_NAME


def _source() -> dict:
    """SQL 的来源：HTTP 接口（含方法/客户端）或后台线程名。"""
    if has_request_context():
        return {"api": request.path, "method": request.method, "client": request.remote_addr or "-"}
    return {"api": f"thread:{threading.current_thread().name}", "method": "JOB",
            "client": "backend"}


def _execute(sql: str, args=None, write: bool = False):
    """统一的 SQL 执行入口：一次连接、一次执行、一条流水账。

    返回值：(rows, affected, lastrowid)
    所有经 q / q1 / exe 下发的语句都会在这里被 db_trace 记录，
    因此前端"SQL 运行日志"面板看到的顺序 = 后端真实执行顺序。
    """
    started = time.perf_counter()
    rows, affected, last_id = [], 0, None
    ok, err, conn_id = True, None, None
    conn = None
    try:
        conn = pymysql.connect(**DB)
        conn_id = conn.thread_id()
        with conn.cursor() as cur:
            cur.execute(sql, args)
            if write:
                conn.commit()
                affected = cur.rowcount if cur.rowcount is not None else 0
                last_id = cur.lastrowid
            else:
                rows = cur.fetchall()
        return rows, affected, last_id
    except Exception as exc:                     # noqa: BLE001
        ok = False
        err = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        if conn is not None:
            conn.close()
        tracer.record(sql, args, (time.perf_counter() - started) * 1000,
                      affected if write else len(rows), ok, err, _source(), conn_id)


def q(sql: str, args=None):
    return _execute(sql, args)[0]


def q1(sql: str, args=None):
    rows = q(sql, args)
    return rows[0] if rows else None


def exe(sql: str, args=None):
    return _execute(sql, args, write=True)[2]


def jf(v):
    """JSON 安全转换：datetime/Decimal → str/float"""
    if isinstance(v, (dt.datetime, dt.date)):
        return v.strftime("%Y-%m-%d %H:%M:%S") if isinstance(v, dt.datetime) else v.isoformat()
    if isinstance(v, Decimal):
        return float(v)
    return v


def clean(row: dict | None):
    if row is None:
        return None
    return {k: jf(v) for k, v in row.items()}


def rows_clean(rows):
    return [clean(r) for r in rows]


def parse_json_fields(row, *fields):
    for f in fields:
        if isinstance(row.get(f), str):
            try:
                row[f] = json.loads(row[f])
            except (ValueError, TypeError):
                pass
    return row


# ====================== 1. 总览 ======================
@app.get("/api/overview")
def overview():
    rows = q("""
        SELECT v.thread_id, v.resource_type, v.resource_id,
               COALESCE(p.name, s.name, v.thread_id) AS name,
               v.comment_count, v.liked_total, v.avg_sentiment, v.pos_ratio,
               v.heat_score, v.first_comment_at, v.last_comment_at
        FROM v_resource_overview v
        LEFT JOIN playlist p ON p.playlist_id = v.resource_id AND v.resource_type = 'playlist'
        LEFT JOIN song s     ON s.song_id     = v.resource_id AND v.resource_type = 'song'
        ORDER BY v.heat_score DESC
    """)
    s = q1("""
        SELECT (SELECT COUNT(*) FROM comment)                             AS total_comments,
               (SELECT COALESCE(SUM(liked_count),0) FROM comment)         AS total_likes,
               (SELECT COUNT(*) FROM user)                                AS total_users,
               (SELECT COUNT(*) FROM (
                    SELECT playlist_id FROM playlist
                    UNION ALL SELECT song_id FROM song) t)                AS total_resources,
               (SELECT ROUND(AVG(sentiment_score),4) FROM comment
                 WHERE sentiment_score IS NOT NULL)                       AS avg_sentiment,
               (SELECT COUNT(*) FROM (
                    SELECT last_crawled_at FROM playlist
                    UNION ALL SELECT last_crawled_at FROM song) t
                 WHERE last_crawled_at >= NOW() - INTERVAL 24 HOUR)       AS fresh_resources,
               (SELECT COUNT(*) FROM (
                    SELECT last_crawled_at FROM playlist
                    UNION ALL SELECT last_crawled_at FROM song) t
                 WHERE last_crawled_at <  NOW() - INTERVAL 24 HOUR)       AS stale_resources
    """)
    return jsonify({"rows": rows_clean(rows), "summary": clean(s)})


# ====================== 2. 每日趋势 ======================
@app.get("/api/trend/<thread_id>")
def trend(thread_id):
    days = int(request.args.get("days", 30))
    gran = request.args.get("granularity", "day")   # day=stats_daily 按天 / hour=comment 按小时
    if gran == "hour":
        # 小时粒度：最近 48 小时按小时桶聚合，热度公式与日粒度同口径
        rows = q("""
            SELECT DATE_FORMAT(comment_time, '%%m/%%d %%H:00') AS bucket,
                   COUNT(*)                                    AS comment_count,
                   ROUND(COALESCE(SUM(sentiment_score >= 0.2)
                         / NULLIF(SUM(sentiment_score IS NOT NULL), 0), 0), 4) AS pos_ratio,
                   ROUND(0.4 * LN(1 + COUNT(*))
                         + 0.3 * LN(1 + COALESCE(SUM(liked_count), 0))
                         + 0.3 * COALESCE(SUM(sentiment_score >= 0.2)
                               / NULLIF(SUM(sentiment_score IS NOT NULL), 0), 0.5), 4) AS heat_score
            FROM comment
            WHERE thread_id = %s AND comment_time >= NOW() - INTERVAL 48 HOUR
            GROUP BY bucket ORDER BY bucket
        """, (thread_id,))
        return jsonify({"thread_id": thread_id, "granularity": "hour",
                        "dates": [r["bucket"] for r in rows],
                        "comments": [int(r["comment_count"]) for r in rows],
                        "heat": [float(r["heat_score"]) for r in rows]})
    rows = q("""
        SELECT stat_date, comment_count, heat_score
        FROM stats_daily WHERE thread_id = %s
        ORDER BY stat_date DESC LIMIT %s
    """, (thread_id, days))
    rows = rows[::-1]  # 升序
    dates, comments, heat = [], [], []
    prev = 0
    for r in rows:
        d = r["stat_date"]
        dates.append(f"{d.month}/{d.day}")
        comments.append(max(0, int(r["comment_count"]) - prev))
        prev = int(r["comment_count"])
        heat.append(float(r["heat_score"]))
    return jsonify({"thread_id": thread_id, "dates": dates, "comments": comments, "heat": heat})


# ====================== 3. 蹿升热评榜（拉链表 + LAG） ======================
@app.get("/api/rising")
def rising():
    # source: all=统一查看 / auto=定时采集 / manual=手动采集；支持分页（page/per_page）
    source = request.args.get("source", "all")
    tids = [t for t in request.args.get("thread_ids", "").split(",") if t]
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(50, max(1, request.args.get("per_page", 20, type=int)))
    tid_filter = ""
    tid_params: tuple = ()
    if tids:
        placeholders = ",".join(["%s"] * len(tids))
        tid_filter = f" WHERE v.thread_id IN ({placeholders})"
        tid_params = tuple(tids)

    # 总数与行集同口径：source=all 直接数视图；auto/manual 需 JOIN 快照按来源过滤
    if source in ("auto", "manual"):
        count_row = q1(f"SELECT COUNT(*) AS n FROM v_rising_comments v "
                       f"JOIN comment_snapshot cs ON cs.comment_id = v.comment_id "
                       f"AND cs.valid_from = v.snap_time AND cs.is_current = 1 AND cs.source = %s"
                       f"{tid_filter}", (source,) + tid_params)
        rows = q("""
            SELECT v.*, COALESCE(p.name, s.name) AS resource_name
            FROM v_rising_comments v
            JOIN comment_snapshot cs ON cs.comment_id = v.comment_id
                 AND cs.valid_from = v.snap_time AND cs.is_current = 1 AND cs.source = %s
            LEFT JOIN playlist p ON v.thread_id LIKE 'A_PL%%'
                 AND p.playlist_id = CAST(SUBSTRING_INDEX(v.thread_id,'_',-1) AS UNSIGNED)
            LEFT JOIN song s     ON v.thread_id LIKE 'R_SO%%'
                 AND s.song_id = CAST(SUBSTRING_INDEX(v.thread_id,'_',-1) AS UNSIGNED){tid_filter}
            ORDER BY v.likes_per_hour DESC LIMIT %s OFFSET %s
        """.format(tid_filter=tid_filter), (source,) + tid_params + (per_page, (page - 1) * per_page))
    else:
        count_row = q1(f"SELECT COUNT(*) AS n FROM v_rising_comments v{tid_filter}", tid_params)
        rows = q("""
            SELECT v.*, COALESCE(p.name, s.name) AS resource_name
            FROM v_rising_comments v
            LEFT JOIN playlist p ON v.thread_id LIKE 'A_PL%%'
                 AND p.playlist_id = CAST(SUBSTRING_INDEX(v.thread_id,'_',-1) AS UNSIGNED)
            LEFT JOIN song s     ON v.thread_id LIKE 'R_SO%%'
                 AND s.song_id = CAST(SUBSTRING_INDEX(v.thread_id,'_',-1) AS UNSIGNED){tid_filter}
            ORDER BY v.likes_per_hour DESC LIMIT %s OFFSET %s
        """.format(tid_filter=tid_filter), tid_params + (per_page, (page - 1) * per_page))
    return jsonify({"rows": rows_clean(rows), "total": int(count_row["n"] if count_row else 0),
                    "page": page, "per_page": per_page})


# ====================== 4. 回复树（递归 CTE） ======================
@app.get("/api/reply-tree/<int:comment_id>")
def reply_tree(comment_id):
    rows = q("""
        WITH RECURSIVE reply_cte AS (
            SELECT comment_id, user_nickname, content, liked_count,
                   0 AS depth, comment_id AS root_id
            FROM comment WHERE comment_id = %s
            UNION ALL
            SELECT c.comment_id, c.user_nickname, c.content, c.liked_count,
                   r.depth + 1, r.root_id
            FROM comment c JOIN reply_cte r ON c.reply_to_id = r.comment_id
        )
        SELECT * FROM reply_cte ORDER BY depth, liked_count DESC
    """, (comment_id,))
    nodes = {r["comment_id"]: {"comment_id": r["comment_id"],
                               "user_nickname": r["user_nickname"],
                               "content": r["content"],
                               "liked_count": int(r["liked_count"]),
                               "depth": r["depth"],
                               "children": []}
             for r in rows}
    root = None
    order = [r["comment_id"] for r in rows]
    # 按行序挂树：父节点一定先于子节点出现
    raw = {r["comment_id"]: r for r in rows}
    # 需要父指针，重新查一遍带 reply_to_id 的结果
    rows2 = q("""
        WITH RECURSIVE reply_cte AS (
            SELECT comment_id, reply_to_id, 0 AS depth FROM comment WHERE comment_id = %s
            UNION ALL
            SELECT c.comment_id, c.reply_to_id, r.depth + 1
            FROM comment c JOIN reply_cte r ON c.reply_to_id = r.comment_id
        )
        SELECT comment_id, reply_to_id, depth FROM reply_cte
    """, (comment_id,))
    parent_of = {r["comment_id"]: r["reply_to_id"] for r in rows2}
    for cid in order:
        node = nodes[cid]
        if cid == comment_id:
            root = node
        else:
            p = parent_of.get(cid)
            if p in nodes:
                nodes[p]["children"].append(node)
    return jsonify(root or {"comment_id": comment_id, "children": []})


@app.get("/api/reply-hot")
def reply_hot():
    tids = [t for t in request.args.get("thread_ids", "").split(",") if t]
    conds, params = [], []
    if tids:
        placeholders = ",".join(["%s"] * len(tids))
        conds.append(f"c.thread_id IN ({placeholders})")
        params.extend(tids)
    kw = (request.args.get("q") or "").strip()
    if kw:
        conds.append("c.user_nickname LIKE %s")
        params.append(f"%{kw}%")
    where = (" WHERE " + " AND ".join(conds)) if conds else ""
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(50, max(1, request.args.get("per_page", 10, type=int)))
    total = q(f"SELECT COUNT(*) AS n FROM comment c{where}", tuple(params))[0]["n"]
    rows = q(f"""
        SELECT c.comment_id, c.user_nickname, c.thread_id,
               LEFT(c.content, 24) AS content_preview,
               LEFT(REPLACE(REPLACE(c.content, '\r', ''), '\n', ' '), 120) AS content_full,
               c.reply_count AS reply_total,
               c.liked_count,
               COALESCE(p.name, s.name) AS resource_name
        FROM comment c
        LEFT JOIN playlist p ON c.thread_id LIKE 'A_PL%%'
             AND p.playlist_id = CAST(SUBSTRING_INDEX(c.thread_id,'_',-1) AS UNSIGNED)
        LEFT JOIN song s     ON c.thread_id LIKE 'R_SO%%'
             AND s.song_id = CAST(SUBSTRING_INDEX(c.thread_id,'_',-1) AS UNSIGNED){where}
        ORDER BY c.reply_count DESC, c.liked_count DESC
        LIMIT %s OFFSET %s
    """, tuple(params + [per_page, (page - 1) * per_page]))
    return jsonify({"total": int(total), "page": page,
                    "per_page": per_page, "rows": rows_clean(rows)})


# ====================== 5. 口碑四象限（动态阈值） ======================
@app.get("/api/quadrant")
def quadrant():
    rows = q("""
        SELECT v.thread_id,
               COALESCE(p.name, s.name, v.thread_id) AS name,
               v.avg_sentiment AS x, v.comment_count AS y,
               v.heat_score AS heat, v.liked_total AS liked_total
        FROM v_resource_overview v
        LEFT JOIN playlist p ON p.playlist_id = v.resource_id AND v.resource_type = 'playlist'
        LEFT JOIN song s     ON s.song_id     = v.resource_id AND v.resource_type = 'song'
    """)
    rows = rows_clean(rows)
    xs = [r["x"] for r in rows if r["x"] is not None]
    ys = sorted(r["y"] for r in rows)
    sent_th = round(sum(xs) / len(xs), 4) if xs else 0.5
    n = len(ys)
    vol_th = ys[n // 2] if n else 0
    return jsonify({"sentiment_threshold": sent_th, "volume_threshold": vol_th, "points": rows})


# ====================== 6. 词云 ======================
@app.get("/api/wordcloud/<thread_id>")
def wordcloud(thread_id):
    if thread_id == "_":
        rows = q("SELECT keyword AS name, SUM(freq) AS value FROM keyword_count "
                 "GROUP BY keyword ORDER BY value DESC LIMIT 60")
    else:
        rows = q("SELECT keyword AS name, SUM(freq) AS value FROM keyword_count "
                 "WHERE thread_id = %s GROUP BY keyword ORDER BY value DESC LIMIT 60", (thread_id,))
    for r in rows:
        r["value"] = int(r["value"])
    return jsonify(rows)


# ====================== 7. 情绪河流图 ======================
@app.get("/api/river/<thread_id>")
def river(thread_id):
    if thread_id != "_":
        where = "WHERE thread_id = %s AND sentiment_score IS NOT NULL"
        args = (thread_id,)
    else:
        where = "WHERE sentiment_score IS NOT NULL"
        args = ()  # 空元组仍会触发 pymysql 的 %% → % 还原
    rows = q(f"""
        SELECT DATE_FORMAT(comment_time, '%%Y-%%m') AS month,
               CASE WHEN sentiment_score >= 0.2 THEN '正面'
                    WHEN sentiment_score <= -0.2 THEN '负面'
                    ELSE '中性' END AS bucket,
               COUNT(*) AS value
        FROM comment
        {where}
          AND comment_time >= NOW() - INTERVAL 24 MONTH
        GROUP BY month, bucket ORDER BY month
    """, args)
    return jsonify(rows_clean(rows))


# ====================== 8. 属地分布 ======================
@app.get("/api/ip-dist")
def ip_dist():
    tid = request.args.get("thread_id", "")
    tids = [t for t in tid.split(",") if t]
    if tids:
        placeholders = ",".join(["%s"] * len(tids))
        rows = q(f"SELECT thread_id, ip_location, comment_count FROM v_ip_distribution "
                 f"WHERE thread_id IN ({placeholders}) AND ip_location <> '海外'", tuple(tids))
    else:
        rows = q("SELECT thread_id, ip_location, comment_count FROM v_ip_distribution "
                 "WHERE ip_location <> '海外'")
    return jsonify(rows_clean(rows))


# ====================== 演唱会选址潜力（省份级聚合） ======================
@app.get("/api/concert-potential")
def concert_potential():
    tids = [t for t in request.args.get("thread_ids", "").split(",") if t]
    where = ""
    params = ()
    if tids:
        placeholders = ",".join(["%s"] * len(tids))
        where = f" AND thread_id IN ({placeholders})"
        params = tuple(tids)
    rows = q(f"""
        SELECT ip_location,
               COUNT(*)                      AS comment_count,
               COALESCE(SUM(liked_count), 0) AS liked_total,
               ROUND(AVG(sentiment_score), 4) AS avg_sentiment,
               ROUND(COALESCE(SUM(sentiment_score >= 0.2)
                     / NULLIF(SUM(sentiment_score IS NOT NULL), 0), 0), 4) AS pos_ratio
        FROM comment
        WHERE ip_location IS NOT NULL AND ip_location <> '' AND ip_location <> '海外'{where}
        GROUP BY ip_location
    """, params)
    return jsonify(rows_clean(rows))


# ====================== 9. 用户画像分层 ======================
@app.get("/api/user-profile")
def user_profile():
    rows = q("""
        SELECT * FROM v_user_profile
        ORDER BY liked_received_total DESC LIMIT 60
    """)
    out = []
    for r in rows:
        r = clean(r)
        # 分层规则（MiniMax 建议的类 RFM 口径）
        if (r["avg_content_len"] or 99) < 10 and (r["liked_received_total"] or 0) < 10 \
                and (r["avg_sentiment"] or 0) < 0.15:
            tier = "疑似水军"
        elif (r["liked_received_total"] or 0) > 1000 or \
                ((r["comment_count"] or 0) > 20 and (r["avg_sentiment"] or 0) > 0.35):
            tier = "铁粉"
        elif (r["comment_count"] or 0) >= 10:
            tier = "活跃用户"
        else:
            tier = "普通用户"
        r["tier"] = tier
        out.append(r)
    return jsonify(out)


# ====================== 10. 采集任务 / 游标 / 日志 ======================
@app.get("/api/crawl/tasks")
def crawl_tasks():
    rows = q("SELECT task_id, thread_id, task_type, status, trigger_source, total_pages, done_pages, "
             "comment_count, started_at, finished_at, error_msg "
             "FROM crawl_task ORDER BY task_id DESC LIMIT 30")
    return jsonify(rows_clean(rows))


@app.get("/api/crawl/cursors")
def crawl_cursors():
    rows = q("SELECT thread_id, parent_comment_id, last_cursor, last_page, status, updated_at "
             "FROM crawl_cursor ORDER BY thread_id")
    return jsonify(rows_clean(rows))


@app.get("/api/crawl/logs")
def crawl_logs():
    task_id = request.args.get("task_id", type=int)
    if task_id:
        rows = q("SELECT log_id, task_id, page_no, got_count, status, message, elapsed_ms, created_at "
                 "FROM crawl_log WHERE task_id=%s ORDER BY page_no", (task_id,))
    else:
        rows = q("SELECT log_id, task_id, page_no, got_count, status, message, elapsed_ms, created_at "
                 "FROM crawl_log ORDER BY log_id DESC LIMIT 30")
    return jsonify(rows_clean(rows))


@app.post("/api/crawl/batch")
def crawl_batch():
    """手动批量采集：勾选的多个目标串行执行（避免并发触发反爬），来源标记 manual"""
    body = request.get_json(silent=True) or {}
    ids = body.get("thread_ids") or []
    valid = [t for t in ids
             if t and q1("SELECT 1 FROM crawl_target WHERE thread_id=%s AND is_active=1", (t,))]
    if not valid:
        return jsonify({"ok": False, "message": "无有效的采集目标"}), 400
    task_ids = []
    for t in valid:
        ttype = "playlist" if t.startswith("A_PL") else "song"
        exe("INSERT INTO search_history (target_type, target_id) VALUES (%s,%s)",
            (ttype, int(t.rsplit("_", 1)[-1])))
        task_ids.append(exe(
            "INSERT INTO crawl_task (thread_id, task_type, status, trigger_source) "
            "VALUES (%s,'incremental','pending','manual')", (t,)))

    def worker():
        from crawler import netease
        for tid, task_id in zip(valid, task_ids):
            try:
                netease.run(tid, pages=_schedule_cfg["pages"], source="manual", task_id=task_id)
            except Exception as e:
                exe("UPDATE crawl_task SET status='failed', error_msg=%s, finished_at=NOW(3) "
                    "WHERE task_id=%s", (str(e)[:500], task_id))

    threading.Thread(target=worker, daemon=True).start()
    return jsonify({"ok": True, "task_ids": task_ids})


# ====================== 10.5 采集目标白名单 ======================
@app.get("/api/crawl/targets")
def crawl_targets_list():
    rows = q("SELECT target_id, thread_id, resource_type, name, is_active, added_at "
             "FROM crawl_target ORDER BY target_id")
    return jsonify(rows_clean(rows))


@app.post("/api/crawl/targets")
def crawl_target_add():
    body = request.get_json(silent=True) or {}
    raw_id = str(body.get("resource_id") or "").strip()
    rtype = body.get("resource_type")
    if not raw_id or rtype not in ("playlist", "song"):
        return jsonify({"ok": False, "message": "resource_type/resource_id 非法"}), 400
    if not raw_id.isdigit():
        return jsonify({"ok": False, "message": "ID 必须是纯数字（网易云歌单/歌曲 ID）"}), 400
    rid = int(raw_id)
    thread_id = ("A_PL_0_%d" if rtype == "playlist" else "R_SO_4_%d") % rid
    # 实时解析真实资源名（名称解析失败不阻塞添加，下次采集时自动补齐）
    name = None
    try:
        from crawler.netease import fetch_resource_meta
        _, _, meta = fetch_resource_meta(thread_id)
        name = meta.get("name") or None
    except Exception:
        pass
    exe("INSERT INTO crawl_target (thread_id, resource_type, name) VALUES (%s,%s,%s) "
        "ON DUPLICATE KEY UPDATE is_active=1, name=COALESCE(VALUES(name), name)",
        (thread_id, rtype, name))
    return jsonify({"ok": True, "thread_id": thread_id, "name": name})


def _purge_target_data(thread_id: str, rtype: str, rid: int):
    """移除目标时级联清除该资源已采集的全部数据（评论/拉链/统计/任务/日志/游标/元信息）"""
    conn = pymysql.connect(**{**DB, "autocommit": False})
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE cs FROM comment_snapshot cs "
                        "JOIN comment c ON c.comment_id = cs.comment_id WHERE c.thread_id=%s",
                        (thread_id,))
            # 自引用外键（fk_comment_reply）：先切断所有指向本线程评论的
            # reply_to_id（含跨线程引用），再整体删除——否则多层"回复-回复"
            # 链中父行先于子行被删会触发 1451 外键错误
            cur.execute("UPDATE comment SET reply_to_id = NULL "
                        "WHERE reply_to_id IN (SELECT comment_id FROM "
                        "(SELECT comment_id FROM comment WHERE thread_id=%s) x)",
                        (thread_id,))
            cur.execute("DELETE FROM comment WHERE thread_id=%s", (thread_id,))
            cur.execute("DELETE FROM keyword_count WHERE thread_id=%s", (thread_id,))
            cur.execute("DELETE FROM stats_daily WHERE thread_id=%s", (thread_id,))
            cur.execute("DELETE FROM crawl_cursor WHERE thread_id=%s", (thread_id,))
            cur.execute("DELETE cl FROM crawl_log cl JOIN crawl_task t ON t.task_id = cl.task_id "
                        "WHERE t.thread_id=%s", (thread_id,))
            cur.execute("DELETE FROM crawl_task WHERE thread_id=%s", (thread_id,))
            cur.execute("DELETE FROM search_history WHERE target_type=%s AND target_id=%s",
                        (rtype, rid))
            if rtype == "playlist":
                cur.execute("DELETE FROM playlist_song WHERE playlist_id=%s", (rid,))
                cur.execute("DELETE FROM playlist WHERE playlist_id=%s", (rid,))
            else:
                cur.execute("DELETE FROM playlist_song WHERE song_id=%s", (rid,))
                cur.execute("DELETE FROM song WHERE song_id=%s", (rid,))
            # 用户冗余统计全量重算 + 清理已无评论的用户
            cur.execute("""
                UPDATE user u
                LEFT JOIN (SELECT user_id, COUNT(*) n, SUM(liked_count) s,
                                  MIN(comment_time) f, MAX(comment_time) l
                           FROM comment GROUP BY user_id) a ON a.user_id = u.user_id
                SET u.comment_count = COALESCE(a.n, 0),
                    u.liked_received_total = COALESCE(a.s, 0),
                    u.first_seen_at = a.f,
                    u.last_seen_at = a.l
            """)
            cur.execute("DELETE FROM user WHERE comment_count = 0 AND liked_received_total = 0")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@app.delete("/api/crawl/targets/<int:target_id>")
def crawl_target_remove(target_id):
    row = q1("SELECT thread_id, resource_type FROM crawl_target WHERE target_id=%s", (target_id,))
    if not row:
        return jsonify({"ok": True, "message": "目标不存在或已移除"})
    thread_id, rtype = row["thread_id"], row["resource_type"]
    rid = int(thread_id.rsplit("_", 1)[-1])
    _purge_target_data(thread_id, rtype, rid)
    exe("DELETE FROM crawl_target WHERE target_id=%s", (target_id,))
    return jsonify({"ok": True, "purged": thread_id})


def _run_real_crawl(task_id: int, thread_id: str, source: str = "manual", pages: int = 3):
    """真实采集：后台线程执行 netease.run（状态机/逐页日志/拉链维护均在采集端完成）"""
    from crawler import netease
    try:
        netease.run(thread_id, pages=pages, source=source, task_id=task_id)
    except Exception as e:
        exe("UPDATE crawl_task SET status='failed', error_msg=%s, finished_at=NOW(3) "
            "WHERE task_id=%s", (str(e)[:500], task_id))


def _auto_crawl_tick():
    """定时采集：扫描全部白名单目标，source=auto"""
    from crawler import netease
    for t in q("SELECT thread_id FROM crawl_target WHERE is_active=1 ORDER BY target_id"):
        try:
            netease.run(t["thread_id"], pages=_schedule_cfg["pages"], source="auto")
        except Exception as e:
            print(f"[auto-crawl] {t['thread_id']} 失败: {e}", flush=True)


_schedule_cfg = {"pages": 3}


def _auto_crawl_loop():
    """每 60 秒检查 crawl_schedule 配置：enabled=1 且当前时刻已过 schedule_time
    且今天尚未跑过 → 触发一批自动采集（配置修改 60 秒内生效）"""
    while True:
        try:
            cfg = q1("SELECT * FROM crawl_schedule WHERE id=1")
            if cfg and cfg["enabled"]:
                _schedule_cfg["pages"] = cfg["pages_per_target"]
                now = dt.datetime.now()
                # pymysql 将 TIME 返回为 timedelta → 转 time
                t_raw = cfg["schedule_time"]
                t = (dt.datetime.min + t_raw).time() if isinstance(t_raw, dt.timedelta) else t_raw
                if cfg["last_run_at"] is None and now.time() >= t:
                    # 首次启用且今日时刻已过 → 只标记不补跑，明天到点再执行
                    exe("UPDATE crawl_schedule SET last_run_at=NOW(3) WHERE id=1")
                elif now.time() >= t:
                    # 与「上一调度时刻」比较：last 早于它 → 该批次未执行
                    moment = dt.datetime.combine(now.date(), t)
                    last = cfg["last_run_at"]
                    if last is None or last < moment:
                        exe("UPDATE crawl_schedule SET last_run_at=NOW(3) WHERE id=1")
                        threading.Thread(target=_auto_crawl_tick, daemon=True).start()
        except Exception as e:
            print(f"[auto-crawl] 调度器异常: {e}", flush=True)
        time.sleep(60)


@app.get("/api/crawl/schedule")
def crawl_schedule_get():
    cfg = q1("SELECT enabled, CAST(schedule_time AS CHAR) AS schedule_time, "
             "pages_per_target, last_run_at FROM crawl_schedule WHERE id=1")
    return jsonify(clean(cfg))


@app.post("/api/crawl/schedule")
def crawl_schedule_set():
    body = request.get_json(silent=True) or {}
    enabled = 1 if body.get("enabled") else 0
    stime = str(body.get("schedule_time") or "02:00:00")
    try:
        dt.datetime.strptime(stime, "%H:%M:%S")
    except ValueError:
        return jsonify({"ok": False, "message": "schedule_time 需为 HH:MM:SS"}), 400
    pages = max(1, min(20, int(body.get("pages_per_target") or 3)))
    exe("UPDATE crawl_schedule SET enabled=%s, schedule_time=%s, pages_per_target=%s WHERE id=1",
        (enabled, stime, pages))
    return jsonify({"ok": True, "enabled": enabled, "schedule_time": stime, "pages_per_target": pages})


@app.post("/api/crawl")
def create_task():
    body = request.get_json(silent=True) or {}
    thread_id = body.get("thread_id", "")
    if not thread_id:
        return jsonify({"ok": False, "message": "thread_id 非法"}), 400
    # 只采白名单内的资源（采集目标管理页维护）
    if not q1("SELECT 1 FROM crawl_target WHERE thread_id=%s AND is_active=1", (thread_id,)):
        return jsonify({"ok": False, "message": "该资源不在采集目标白名单，请先在「采集目标管理」中添加"}), 400
    # 手动真实采集前先写入搜索历史（TTL 缓存入口）
    ttype = "playlist" if thread_id.startswith("A_PL") else "song"
    rid = thread_id.rsplit("_", 1)[-1]
    exe("INSERT INTO search_history (target_type, target_id) VALUES (%s,%s)", (ttype, int(rid)))
    task_id = exe(
        "INSERT INTO crawl_task (thread_id, task_type, status, trigger_source) "
        "VALUES (%s,'incremental','pending','manual')", (thread_id,))
    threading.Thread(target=_run_real_crawl, args=(task_id, thread_id), daemon=True).start()
    return jsonify({"ok": True, "task_id": task_id})


# ====================== 11. 搜索历史（TTL 缓存） ======================
@app.get("/api/history")
def history():
    rows = q("""
        SELECT h.id, h.target_type, h.target_id, h.keyword,
               COALESCE(p.name, s.name, h.keyword) AS name,
               COALESCE(p.last_crawled_at, s.last_crawled_at) AS last_crawled_at,
               h.searched_at,
               (COALESCE(p.last_crawled_at, s.last_crawled_at) >= NOW() - INTERVAL 24 HOUR) AS is_fresh
        FROM search_history h
        LEFT JOIN playlist p ON h.target_type='playlist' AND p.playlist_id = h.target_id
        LEFT JOIN song s     ON h.target_type='song'     AND s.song_id     = h.target_id
        ORDER BY h.searched_at DESC LIMIT 20
    """)
    return jsonify(rows_clean(rows))


# ====================== 12. 指标/维度字典（下钻构建器） ======================
METRIC_DICT = [
    {"key": "comment_count", "name": "评论量", "source": "comment 表 GROUP BY thread_id",
     "dims": ["thread_id", "date", "hour", "province"]},
    {"key": "liked_total", "name": "点赞总量", "source": "comment 表 SUM(liked_count)",
     "dims": ["thread_id", "date"]},
    {"key": "avg_sentiment", "name": "平均情感分",
     "source": "comment 表 AVG(sentiment_score)（词典+规则打标）",
     "dims": ["thread_id", "date", "bucket"]},
    {"key": "pos_ratio", "name": "正面占比", "source": "SUM(score>=0.2)/COUNT(已打标)",
     "dims": ["thread_id", "date"]},
    {"key": "heat_score", "name": "热度指数",
     "source": "stats_daily 物化表 0.4·LN(1+评论量)+0.3·LN(1+点赞)+0.3·正面占比",
     "dims": ["thread_id", "date"]},
    {"key": "likes_per_hour", "name": "点赞增速", "source": "v_rising_comments 拉链表 LAG 窗口函数",
     "dims": ["thread_id"]},
    {"key": "reply_total", "name": "被回复数", "source": "comment 自引用 JOIN（idx_reply 索引）",
     "dims": ["thread_id"]},
    {"key": "late_night_ratio", "name": "深夜评论占比", "source": "v_user_profile 0-5 点占比",
     "dims": ["user_id"]},
]
DIMENSION_DICT = [
    {"key": "thread_id", "name": "资源（歌单/歌曲）"},
    {"key": "date", "name": "按天"},
    {"key": "month", "name": "按月"},
    {"key": "hour", "name": "时段（0-23 点）"},
    {"key": "province", "name": "IP 属地省份"},
    {"key": "bucket", "name": "情感桶（正面/中性/负面）"},
    {"key": "user_tier", "name": "用户分层"},
]


@app.get("/api/query/metrics")
def query_metrics():
    return jsonify(METRIC_DICT)


@app.get("/api/query/dimensions")
def query_dimensions():
    return jsonify(DIMENSION_DICT)


# ====================== 13. EXPLAIN 索引优化实验 ======================
DEMO_SQL = ("SELECT DATE(comment_time) d, COUNT(*) cnt FROM comment "
            "WHERE thread_id='R_SO_4_1851652156' AND comment_time BETWEEN '2026-01-01' AND '2026-12-31' "
            "GROUP BY DATE(comment_time)")


def _extract_cost(plan_json: dict) -> float:
    """兼容 MySQL 8.0（query_block.cost_info）与 9.x（query_plan 树 estimated_total_cost）"""
    qb = plan_json.get("query_block")
    if qb and "cost_info" in qb:
        return float(qb["cost_info"]["query_cost"])

    costs: list[float] = []

    def walk(node):
        if isinstance(node, dict):
            if node.get("estimated_total_cost") is not None:
                costs.append(float(node["estimated_total_cost"]))
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(plan_json.get("query_plan"))
    return max(costs) if costs else 0.0


def _explain(sql: str) -> dict:
    plan = q("EXPLAIN " + sql)[0]
    cost_row = q("EXPLAIN FORMAT=JSON " + sql)[0]
    plan_json = json.loads(cost_row["EXPLAIN"])
    cost = _extract_cost(plan_json)
    t0 = time.perf_counter()
    q(sql)
    elapsed = round((time.perf_counter() - t0) * 1000, 2)
    if plan.get("key") is None and plan.get("type") is None and "EXPLAIN" in plan:
        # MySQL 9.x：traditional EXPLAIN 输出树形文本（单列 EXPLAIN）
        tree = plan["EXPLAIN"]
        m_key = re.search(r"using (idx_\w+)", tree)
        m_rows = re.search(r"rows=([\d.]+)", tree)
        return {"key": m_key.group(1) if m_key else None,
                "type": "index" if m_key else "ALL",
                "rows": int(float(m_rows.group(1))) if m_rows else 0,
                "filtered": 100.0, "extra": tree.splitlines()[-1].strip()[:160],
                "cost": cost, "elapsed_ms": elapsed}
    # MySQL 8.0：tabular EXPLAIN
    return {"key": plan.get("key"), "type": plan.get("type"), "rows": int(plan.get("rows") or 0),
            "filtered": float(plan.get("filtered") or 0), "extra": plan.get("Extra"),
            "cost": cost, "elapsed_ms": elapsed}


@app.get("/api/explain")
def explain_lab():
    before_sql = DEMO_SQL.replace(
        "FROM comment", "FROM comment IGNORE INDEX (idx_thread_time, idx_thread_liked, idx_hot)", 1)
    return jsonify({
        "query": DEMO_SQL,
        "before": _explain(before_sql),
        "after": _explain(DEMO_SQL),
    })


# ====================== 14. 审计日志 ======================
@app.get("/api/audit")
def audit():
    rows = q("SELECT audit_id, table_name, op_type, row_pk, old_data, new_data, changed_at "
             "FROM audit_log ORDER BY changed_at DESC LIMIT 50")
    rows = rows_clean(rows)
    for r in rows:
        parse_json_fields(r, "old_data", "new_data")
    return jsonify(rows)


# ====================== 15. 数据库运行日志（SQL 控制台） ======================
@app.get("/api/db-logs")
def db_logs_page():
    limit = min(int(request.args.get("limit", 150)), 600)
    after_id = int(request.args.get("after_id", 0) or 0)
    return jsonify({"entries": tracer.snapshot(limit, after_id),
                    "stats": tracer.stats(), "subscribers": tracer.subscriber_count()})


@app.get("/api/db-logs/stats")
def db_logs_stats():
    return jsonify(tracer.stats())


@app.delete("/api/db-logs")
def db_logs_clear():
    tracer.clear()
    return jsonify({"ok": True})


@app.get("/api/db-logs/stream")
def db_logs_stream():
    """SSE 实时推送：每连接一个队列，慢客户端丢帧不阻塞业务线程。"""
    sub = tracer.subscribe()

    def generate():
        try:
            while True:
                try:
                    entry = sub.get(timeout=15)
                    yield f"data: {json.dumps(entry, ensure_ascii=False)}\n\n"
                except queue.Empty:
                    yield ": keepalive\n\n"
        finally:
            tracer.unsubscribe(sub)

    resp = Response(stream_with_context(generate()), mimetype="text/event-stream")
    resp.headers["Cache-Control"] = "no-cache"
    resp.headers["X-Accel-Buffering"] = "no"
    return resp


if __name__ == "__main__":
    # 定时采集调度线程（60 秒轮询 crawl_schedule 配置，页面改开关/时刻即刻生效）
    threading.Thread(target=_auto_crawl_loop, daemon=True).start()
    app.run(host="0.0.0.0", port=5000, debug=False)
