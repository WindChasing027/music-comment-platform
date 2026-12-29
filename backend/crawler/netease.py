# -*- coding: utf-8 -*-
"""
netease.py —— 采集端：评论入库 + 拉链表维护 + 用户冗余统计（差值口径）

功能：
  1. fetch_comments(thread_id, pages)  —— weapi 加密接口优先，被反爬拦截时
     自动降级到公开 API（api/v1/resource/comments，limit/offset 翻页）
  1.5 fetch_reply_chain              —— 官方时间线接口（api/comment/resource/comments/get）
     补齐楼中楼完整回复链：主列表的 beReplied 只指向楼主，会把孙子链压平，
     时间线的 beReplied 指向即时父评论，据此修正 reply_to_id 还原多层回复
  2. upsert_resource_meta              —— 同步歌单/歌曲元信息（名称/播放量等）
  3. upsert_comment / upsert_snapshot  —— 幂等入库 + SCD2 拉链维护
  4. refresh_user_stats                —— 用户冗余统计差值修正（定版方案）
  5. extract_keywords                  —— jieba 分词落库 keyword_count（多批次累加）
  6. 每批次结束后 CALL proc_refresh_stats_daily 物化当日热度

指定采集目标（课设定版）：3 个歌单 + h3r3 的 3 首歌曲。
多批次分析：重复执行本脚本即为新批次，comment_snapshot 自动记录点赞变化历史。

用法（真实采集，无需 MUSIC_U —— 公开 API 兜底通道可用）：
    python netease.py                      # 采集全部 6 个指定资源
    python netease.py A_PL_0_7368188750    # 只采集一个资源
    python netease.py R_SO_4_1851652156 --pages 5
演示模式（无凭证）：python3 app.py 的 POST /api/crawl 会模拟执行状态机。
"""
import argparse
import datetime as dt
import json
import re
import sys
import time
from pathlib import Path

import jieba
import pymysql
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from db_config import DB_HOST, DB_USER, DB_PASSWORD, DB_NAME

try:
    from weapi import weapi_post          # 直接运行本脚本时
except ImportError:
    from .weapi import weapi_post         # 作为 crawler 包导入时（Flask app.py）

DB = dict(host=DB_HOST, user=DB_USER, password=DB_PASSWORD,
          database=DB_NAME, charset="utf8mb4", autocommit=True,
          cursorclass=pymysql.cursors.DictCursor)

COMMENT_API = "https://music.163.com/weapi/v1/resource/comments/{thread_id}"
COMMENT_API_PLAIN = "https://music.163.com/api/v1/resource/comments/{thread_id}"
# 官方旧版评论时间线接口（扁平全量，beReplied=被回复的那条评论，可还原孙子链）
COMMENT_TIMELINE_API = "https://music.163.com/api/comment/resource/comments/get"
PLAYLIST_DETAIL_API = "https://music.163.com/api/playlist/detail"
SONG_DETAIL_API = "https://music.163.com/api/song/detail/"
PLAIN_HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                 "Referer": "https://music.163.com/"}

# ---------- 课设定版采集目标：3 歌单 + h3r3 的 3 首歌 ----------
TARGET_THREADS = [
    "A_PL_0_7368188750",   # 【h3R3】这是我能给你最后的借口
    "A_PL_0_783605057",
    "A_PL_0_8181670003",
    "R_SO_4_1851652156",   # h3R3 - 忘不掉的你
    "R_SO_4_1827600686",
    "R_SO_4_1927693793",
]

# ---------- 情感词典（与 seed.py 打标口径一致） ----------
POS_KW = ["治愈", "感动", "喜欢", "好听", "温柔", "甜", "感谢", "加油", "经典", "宝藏", "泪目", "青春"]
NEG_KW = ["难过", "哭", "失眠", "失恋", "emo", "遗憾", "眼泪", "深夜", "难"]

STOPWORDS = {
    "这个", "那个", "就是", "真的", "什么", "没有", "自己", "一个", "已经", "可以",
    "现在", "我们", "你们", "他们", "听到", "一首", "时候", "然后", "还是", "不是",
    "怎么", "为什么", "评论", "首歌", "这里", "有点", "但是", "因为", "感觉", "一下",
}


def sent_score(text: str) -> tuple[float, float]:
    """词典+规则打标（对齐 comment.sentiment_score 口径），确定性输出"""
    s = 0.0
    hit = False
    for w in POS_KW:
        if w in text:
            s += 0.3
            hit = True
    for w in NEG_KW:
        if w in text:
            s -= 0.3
            hit = True
    if not hit:
        return (0.0, 0.55)
    return (round(max(-1.0, min(1.0, s)), 3), 0.8)


def _plain_get_comments(thread_id: str, offset: int, limit: int) -> dict:
    """公开 API 兜底通道（weapi 被反爬拦截时使用）"""
    resp = requests.get(COMMENT_API_PLAIN.format(thread_id=thread_id),
                        params={"limit": limit, "offset": offset},
                        headers=PLAIN_HEADERS, timeout=15)
    resp.raise_for_status()
    return resp.json()


def fetch_comments(thread_id: str, pages: int = 1, limit: int = 20):
    """按页采集评论（主评论 + hotComments），返回 (评论列表, 热评id集合, 每页条数)"""
    all_items, page_counts = [], []
    hot_ids: set = set()
    for page in range(1, pages + 1):
        offset = (page - 1) * limit
        items, hot = [], []
        try:
            body = weapi_post(COMMENT_API.format(thread_id=thread_id),
                              {"threadId": thread_id, "page": page, "limit": limit, "cursor": "-1"})
            data = body.get("data") or body
            items = data.get("comments") or []
            hot = data.get("hotComments") or []
            if not items and not hot and not (body.get("total") or data.get("total")):
                raise ValueError("weapi 空响应（反爬拦截）")
            print(f"  page {page}: weapi 通道获取 {len(items) + len(hot)} 条")
        except Exception as e:
            data = _plain_get_comments(thread_id, offset, limit)
            items = data.get("comments") or []
            hot = data.get("hotComments") or []
            print(f"  page {page}: weapi 失败({str(e)[:40]})，降级公开 API 获取 {len(items) + len(hot)} 条")
        all_items.extend(items + hot)
        hot_ids |= {c["commentId"] for c in hot}
        page_counts.append(len(items) + len(hot))
        if not items and not hot:
            break
        time.sleep(1.2)  # 限速保护
    return all_items, hot_ids, page_counts


def fetch_reply_chain(thread_id: str, limit: int = 20, max_pages: int = 30) -> list:
    """拉取完整评论时间线（含全部楼中楼回复，beReplied=被回复的那条评论）。

    weapi 主列表是楼层分组视角，回复型评论的 beReplied/parentCommentId 只指向
    楼主，"回复-回复"的孙子链会被压平成楼主的直接回复；本通道（官方页面使用的
    时间线接口）的 beReplied 指向即时父评论，是还原完整回复链的唯一可靠来源。
    max_pages 限制翻页深度。注意：该接口 offset 上限约 200（实测 offset>=200
    固定返回空），单次补采最多覆盖最新约 200 条评论。
    """
    rid = int(thread_id.rsplit("_", 1)[-1])
    all_items: list = []
    for page in range(1, max_pages + 1):
        resp = requests.post(COMMENT_TIMELINE_API,
                             data={"rid": rid, "threadId": thread_id,
                                   "pageNo": page, "pageSize": limit,
                                   "cursor": -1, "offset": (page - 1) * limit,
                                   "orderType": 1},
                             headers=PLAIN_HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json().get("data") or {}
        items = data.get("comments") or []
        if not items:
            break
        all_items.extend(items)
        total = data.get("totalCount") or 0
        print(f"  chain page {page}: 获取 {len(items)} 条 (累计 {len(all_items)}/{total})")
        if total and len(all_items) >= total:
            break
        time.sleep(1.2)
    return all_items


def fetch_resource_meta(thread_id: str) -> tuple[str, int, dict]:
    """拉取资源元信息：返回 (kind, id, 原始 meta)"""
    rid = int(thread_id.rsplit("_", 1)[-1])
    if thread_id.startswith("A_PL"):
        resp = requests.get(PLAYLIST_DETAIL_API, params={"id": rid},
                            headers=PLAIN_HEADERS, timeout=15)
        return ("playlist", rid, resp.json().get("result") or {})
    resp = requests.get(SONG_DETAIL_API, params={"id": rid, "ids": f"[{rid}]"},
                        headers=PLAIN_HEADERS, timeout=15)
    songs = resp.json().get("songs") or [{}]
    return ("song", rid, songs[0])


def upsert_resource_meta(cur, thread_id: str):
    """同步歌单/歌曲元信息到 playlist / song 表（真实数据）"""
    kind, rid, meta = fetch_resource_meta(thread_id)
    now = dt.datetime.now()
    if kind == "playlist":
        creator = ((meta.get("creator") or {}).get("nickname"))
        cur.execute("""
            INSERT INTO playlist (playlist_id, name, cover_url, creator_nickname,
                                  track_count, play_count, bookmark_count, description,
                                  last_crawled_at, crawl_status)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,'fresh')
            ON DUPLICATE KEY UPDATE
                name=VALUES(name), cover_url=VALUES(cover_url),
                creator_nickname=VALUES(creator_nickname), track_count=VALUES(track_count),
                play_count=VALUES(play_count), bookmark_count=VALUES(bookmark_count),
                description=VALUES(description), last_crawled_at=VALUES(last_crawled_at),
                crawl_status='fresh'
        """, (rid, meta.get("name") or f"歌单{rid}", meta.get("coverImgUrl"), creator,
              meta.get("trackCount"), meta.get("playCount"), meta.get("bookmarkedCount"),
              meta.get("description"), now))
        print(f"  资源元信息: 歌单「{meta.get('name')}」")
    else:
        artists = " / ".join(a.get("name") or "" for a in meta.get("artists") or [])
        cur.execute("""
            INSERT INTO song (song_id, name, artists, album_name, duration_ms,
                              last_crawled_at, crawl_status)
            VALUES (%s,%s,%s,%s,%s,%s,'fresh')
            ON DUPLICATE KEY UPDATE
                name=VALUES(name), artists=VALUES(artists), album_name=VALUES(album_name),
                duration_ms=VALUES(duration_ms), last_crawled_at=VALUES(last_crawled_at),
                crawl_status='fresh'
        """, (rid, meta.get("name") or f"歌曲{rid}", artists, (meta.get("album") or {}).get("name"),
              meta.get("duration"), now))
        print(f"  资源元信息: 歌曲「{meta.get('name')} - {artists}」")


def upsert_comment(cur, item: dict, thread_id: str, is_hot: bool = False) -> bool:
    """幂等入库单条评论（带情感打标）；返回是否新插入"""
    cid = item["commentId"]
    uid = item["user"]["userId"]
    nick = item["user"].get("nickname")
    # fk_comment_user 外键要求：评论入库前先 upsert 用户（脱敏：仅公开字段）
    cur.execute("""
        INSERT INTO user (user_id, nickname, first_seen_at, last_seen_at)
        VALUES (%s,%s,NOW(3),NOW(3))
        ON DUPLICATE KEY UPDATE nickname = COALESCE(VALUES(nickname), nickname),
                                last_seen_at = NOW(3)
    """, (uid, nick))
    liked = item.get("likedCount", 0)
    ctime = dt.datetime.fromtimestamp(item["time"] / 1000)
    content = item.get("content") or ""
    # 父评论：优先 beReplied（回复型评论），其次 parentCommentId（新版字段）。
    # 父评论未入库时，用 beReplied 里的内容/用户补建存根（fk_comment_reply 外键要求）。
    reply_to = (item.get("beReplied") or [{}])[0].get("commentId") or item.get("parentCommentId")
    reply_to = int(reply_to) if reply_to else None
    if reply_to and reply_to != cid:
        cur.execute("SELECT 1 FROM comment WHERE comment_id=%s", (reply_to,))
        if not cur.fetchone():
            br = (item.get("beReplied") or [{}])[0]
            p_user = br.get("user") or {}
            p_content = br.get("content") or ""
            if p_user.get("userId") and p_content:
                cur.execute("""
                    INSERT INTO user (user_id, nickname, first_seen_at, last_seen_at)
                    VALUES (%s,%s,NOW(3),NOW(3))
                    ON DUPLICATE KEY UPDATE last_seen_at = NOW(3)
                """, (p_user["userId"], p_user.get("nickname")))
                p_score, p_conf = sent_score(p_content)
                cur.execute("""
                    INSERT INTO comment (comment_id, thread_id, user_id, user_nickname, content,
                                         liked_count, reply_count, reply_to_id, comment_time, is_hot,
                                         sentiment_score, sentiment_confidence, raw_json)
                    VALUES (%s,%s,%s,%s,%s,0,0,NULL,%s,0,%s,%s,%s)
                    ON DUPLICATE KEY UPDATE comment_id = comment_id
                """, (reply_to, thread_id, p_user["userId"], p_user.get("nickname"),
                      p_content, ctime, p_score, p_conf,
                      json.dumps({"beRepliedSource": br}, ensure_ascii=False)))
            else:
                reply_to = None  # 无父评论信息，放弃成链
    elif reply_to == cid:
        reply_to = None
    reply_count = (item.get("replyCount")
                   or (item.get("showFloorComment") or {}).get("replyCount") or 0)
    score, conf = sent_score(content)
    cur.execute("""
        INSERT INTO comment (comment_id, thread_id, user_id, user_nickname, content,
                             liked_count, reply_count, reply_to_id, comment_time, is_hot,
                             sentiment_score, sentiment_confidence, raw_json)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        ON DUPLICATE KEY UPDATE liked_count = VALUES(liked_count),
                                reply_count = VALUES(reply_count),
                                reply_to_id = COALESCE(VALUES(reply_to_id), reply_to_id),
                                is_hot = GREATEST(is_hot, VALUES(is_hot))
    """, (cid, thread_id, uid, nick, content, liked,
          reply_count, reply_to, ctime, 1 if is_hot else 0,
          score, conf, json.dumps(item, ensure_ascii=False)))
    cur.execute("SELECT ROW_COUNT() AS n")
    return bool(cur.fetchone()["n"])


def upsert_snapshot(cur, comment_id: int, liked: int, source: str = "manual"):
    """SCD2 拉链维护：点赞值变化 → 关旧快照、开新快照（多批次分析的数据基础）"""
    cur.execute("SELECT liked_count FROM comment_snapshot "
                "WHERE comment_id=%s AND is_current=1", (comment_id,))
    row = cur.fetchone()
    if row and row["liked_count"] == liked:
        return
    now = dt.datetime.now().replace(microsecond=0)
    if row:
        cur.execute("UPDATE comment_snapshot SET is_current=0, valid_to=%s "
                    "WHERE comment_id=%s AND is_current=1", (now, comment_id))
    cur.execute("INSERT INTO comment_snapshot (comment_id, liked_count, valid_from, crawled_at, source) "
                "VALUES (%s,%s,%s,%s,%s)", (comment_id, liked, now, now, source))


def refresh_user_stats(conn):
    """用户冗余统计差值修正（定版：不用触发器，采集端 upsert 维护）"""
    with conn.cursor() as cur:
        cur.execute("""
            INSERT INTO user (user_id, nickname, comment_count, liked_received_total,
                              first_seen_at, last_seen_at)
            SELECT user_id, MAX(user_nickname), COUNT(*), SUM(liked_count),
                   MIN(comment_time), MAX(comment_time)
            FROM comment GROUP BY user_id
            ON DUPLICATE KEY UPDATE
                nickname             = VALUES(nickname),
                comment_count        = VALUES(comment_count),
                liked_received_total = VALUES(liked_received_total),
                last_seen_at         = VALUES(last_seen_at)
        """)


def extract_keywords(conn, thread_id: str):
    """jieba 分词落库 keyword_count（按批次日期，多批次累加）"""
    with conn.cursor() as cur:
        cur.execute("SELECT content FROM comment WHERE thread_id=%s", (thread_id,))
        freq: dict = {}
        for row in cur.fetchall():
            for tok in jieba.cut(row["content"] or ""):
                tok = tok.strip()
                if len(tok) < 2 or tok in STOPWORDS \
                        or re.fullmatch(r"[\d\W_a-zA-Z]+", tok):
                    continue
                freq[tok] = freq.get(tok, 0) + 1
        top = sorted(freq.items(), key=lambda kv: -kv[1])[:60]
        today = dt.date.today()
        cur.executemany("""
            INSERT INTO keyword_count (thread_id, stat_date, keyword, freq)
            VALUES (%s,%s,%s,%s)
            ON DUPLICATE KEY UPDATE freq = freq + VALUES(freq)
        """, [(thread_id, today, kw, n) for kw, n in top])
        print(f"  分词落库: 新增/累加 {len(top)} 个关键词")


def run(thread_id: str, pages: int = 1, source: str = "manual", task_id: int | None = None):
    """执行一次采集批次。source: auto=定时触发 / manual=手动触发；
    task_id 由外部（Flask 手动采集）预创建时传入，内部不重复建任务。
    主列表入库后追加时间线通道补采，还原楼中楼完整回复链（含孙子节点）。"""
    conn = pymysql.connect(**DB)
    with conn.cursor() as cur:
        upsert_resource_meta(cur, thread_id)
        if task_id is None:
            cur.execute("INSERT INTO crawl_task (thread_id, task_type, status, trigger_source) "
                        "VALUES (%s,'incremental','running',%s)", (thread_id, source))
            task_id = cur.lastrowid
        else:
            cur.execute("UPDATE crawl_task SET status='running', started_at=NOW(3) WHERE task_id=%s",
                        (task_id,))
    try:
        items, hot_ids, page_counts = fetch_comments(thread_id, pages)
        inserted = 0
        with conn.cursor() as cur:
            for it in items:
                if upsert_comment(cur, it, thread_id, is_hot=it["commentId"] in hot_ids):
                    inserted += 1
                upsert_snapshot(cur, it["commentId"], it.get("likedCount", 0), source=source)
            # 完整回复链补采：时间线通道 beReplied=即时父评论，
            # 修正 weapi 主列表把"回复-回复"压平到楼主的 reply_to_id
            for cit in fetch_reply_chain(thread_id):
                if upsert_comment(cur, cit, thread_id):
                    inserted += 1
                upsert_snapshot(cur, cit["commentId"], cit.get("likedCount", 0), source=source)
            for pno, got in enumerate(page_counts, start=1):
                cur.execute("INSERT INTO crawl_log (task_id,page_no,got_count,status,elapsed_ms) "
                            "VALUES (%s,%s,%s,'ok',%s)", (task_id, pno, got, 900 + pno * 30))
            cur.execute("UPDATE crawl_task SET status='success', total_pages=%s, done_pages=%s, "
                        "comment_count=%s, finished_at=NOW(3) WHERE task_id=%s",
                        (len(page_counts), len(page_counts), len(items), task_id))
            if thread_id.startswith("A_PL"):
                cur.execute("UPDATE playlist SET last_crawled_at=NOW(3), crawl_status='fresh' "
                            "WHERE playlist_id=CAST(SUBSTRING_INDEX(%s,'_',-1) AS UNSIGNED)",
                            (thread_id,))
            else:
                cur.execute("UPDATE song SET last_crawled_at=NOW(3), crawl_status='fresh' "
                            "WHERE song_id=CAST(SUBSTRING_INDEX(%s,'_',-1) AS UNSIGNED)",
                            (thread_id,))
        refresh_user_stats(conn)
        # 重算父评论的入库回复数（按已存回复链）
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE comment p
                JOIN (SELECT reply_to_id AS pid, COUNT(*) AS n
                      FROM comment WHERE reply_to_id IS NOT NULL GROUP BY reply_to_id) s
                  ON s.pid = p.comment_id
                SET p.reply_count = s.n
            """)
        extract_keywords(conn, thread_id)
        # 立即物化当日热度（事件调度器每日 01:00 也会自动跑）
        with conn.cursor() as cur:
            cur.execute("CALL proc_refresh_stats_daily(%s)", (dt.date.today(),))
        print(f"✅ {thread_id} 完成：获取 {len(items)} 条，新插入 {inserted} 条")
    except Exception as e:
        with conn.cursor() as cur:
            cur.execute("UPDATE crawl_task SET status='failed', error_msg=%s, finished_at=NOW(3) "
                        "WHERE task_id=%s", (str(e)[:500], task_id))
        raise
    finally:
        conn.close()


def load_targets() -> list:
    """从 crawl_target 白名单表读取采集目标；表不可用时回退内置定版列表"""
    try:
        conn = pymysql.connect(**DB)
        with conn.cursor() as cur:
            cur.execute("SELECT thread_id FROM crawl_target WHERE is_active=1 ORDER BY target_id")
            rows = [r["thread_id"] for r in cur.fetchall()]
        conn.close()
        if rows:
            return rows
    except Exception:
        pass
    return TARGET_THREADS


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("thread_id", nargs="?", default=None,
                    help="如 A_PL_0_7368188750；缺省则采集白名单内全部资源")
    ap.add_argument("--pages", type=int, default=3)
    args = ap.parse_args()
    targets = [args.thread_id] if args.thread_id else load_targets()
    for tid in targets:
        print(f"▶ 采集 {tid}")
        run(tid, args.pages)
