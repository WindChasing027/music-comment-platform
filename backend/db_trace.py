# -*- coding: utf-8 -*-
"""
db_trace.py —— 数据库操作实时追踪（课程设计：让每一次增删改查“看得见”）

职责：
  1. 记录应用层每一条真正下发到 MySQL 的 SQL（原文 + 参数 + 耗时 + 影响行数 + 触发接口）；
  2. 维护一个环形缓冲区，供前端拉取最近日志；
  3. 通过订阅队列向 SSE 连接实时推送，前端“运行日志”面板即写即显。

设计取舍：
  - 只读内存、不落库：日志本身不产生额外 SQL，避免“记录日志又写日志”的递归放大；
  - 记录发生在 q()/q1()/exe() 这一层，天然覆盖所有业务接口，无需逐接口埋点；
  - 推送使用每连接一个 queue.Queue，慢客户端丢消息不阻塞业务线程。
"""
from __future__ import annotations

import datetime as dt
import queue
import re
import threading
import time
from collections import deque

MAX_ENTRIES = 600          # 环形缓冲区容量
SUB_QUEUE_SIZE = 400       # 单个订阅者积压上限
SLOW_MS = 300.0            # 慢查询阈值（WARN）

_WRITE_OPS = {"INSERT", "UPDATE", "DELETE", "REPLACE", "ALTER", "CREATE", "DROP", "TRUNCATE"}


def _render_arg(value) -> str:
    """把参数渲染成 SQL 字面量，便于前端直接阅读（仅用于展示，不参与执行）。"""
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, dt.datetime):
        return "'" + value.strftime("%Y-%m-%d %H:%M:%S") + "'"
    if isinstance(value, dt.date):
        return "'" + value.isoformat() + "'"
    if isinstance(value, (bytes, bytearray)):
        return "0x" + bytes(value).hex()[:32]
    text = str(value)
    if len(text) > 120:
        text = text[:117] + "..."
    return "'" + text.replace("\\", "\\\\").replace("'", "''") + "'"


def inline_params(sql: str, args) -> str:
    """把 %s / %(name)s 占位符替换成真实参数，输出一段可读的完整 SQL。"""
    if not args:
        return sql
    try:
        if isinstance(args, dict):
            for key, value in args.items():
                sql = sql.replace("%(" + str(key) + ")s", _render_arg(value))
            return sql
        seq = list(args)
        guard = sql.replace("%%", "\x00")
        parts = guard.split("%s")
        if len(parts) - 1 != len(seq):
            return sql  # 占位符与参数数量不一致，保留原样，前端仍能看到 args
        out = [parts[0]]
        for value, tail in zip(seq, parts[1:]):
            out.append(_render_arg(value))
            out.append(tail)
        return "".join(out).replace("\x00", "%")
    except Exception:  # 展示层永不抛错
        return sql


def _classify(sql: str) -> str:
    body = sql.lstrip()
    # 跳过前置注释
    while body.startswith("/*") or body.startswith("--") or body.startswith("#"):
        if body.startswith("/*"):
            end = body.find("*/")
            body = body[end + 2:].lstrip() if end >= 0 else body
        else:
            nl = body.find("\n")
            body = body[nl + 1:].lstrip() if nl >= 0 else body
    match = re.match(r"([A-Za-z]+)", body)
    keyword = (match.group(1) if match else "").upper()
    if keyword in ("WITH", "SELECT"):
        return "SELECT"
    if keyword in ("EXPLAIN", "DESC", "DESCRIBE"):
        return "EXPLAIN"
    if keyword in ("INSERT", "REPLACE"):
        return "INSERT"
    if keyword == "UPDATE":
        return "UPDATE"
    if keyword == "DELETE":
        return "DELETE"
    if keyword in ("ALTER", "CREATE", "DROP", "TRUNCATE", "RENAME"):
        return "DDL"
    return keyword or "SQL"


_TABLE_PATTERNS = (
    re.compile(r"\bINSERT\s+(?:IGNORE\s+)?INTO\s+`?(\w+)`?", re.I),
    re.compile(r"\bREPLACE\s+INTO\s+`?(\w+)`?", re.I),
    re.compile(r"\bUPDATE\s+`?(\w+)`?", re.I),
    re.compile(r"\bDELETE\s+FROM\s+`?(\w+)`?", re.I),
    re.compile(r"\bFROM\s+`?(\w+)`?", re.I),
    re.compile(r"\bJOIN\s+`?(\w+)`?", re.I),
)


def _main_table(sql: str) -> str:
    for pattern in _TABLE_PATTERNS:
        match = pattern.search(sql)
        if match:
            return match.group(1)
    return "-"


def _normalize(sql: str) -> str:
    return re.sub(r"\s+", " ", sql).strip()


class SqlTrace:
    def __init__(self, database: str = ""):
        self.database = database
        self._lock = threading.RLock()
        self._seq = 0
        self._entries: deque[dict] = deque(maxlen=MAX_ENTRIES)
        self._subscribers: set[queue.Queue] = set()
        self._started_at = time.time()
        self._total = 0
        self._errors = 0
        self._slow = 0
        self._sum_ms = 0.0
        self._by_op: dict[str, int] = {}

    # ---------------- 记录 ----------------
    def record(self, sql: str, args, elapsed_ms: float, rows: int,
               ok: bool = True, error: str | None = None, source: dict | None = None,
               conn_id: int | None = None) -> None:
        source = source or {}
        op = _classify(sql)
        table = _main_table(sql)
        level = "INFO"
        if not ok:
            level = "ERROR"
        elif elapsed_ms >= SLOW_MS:
            level = "WARN"

        now = time.time()
        with self._lock:
            self._seq += 1
            entry = {
                "id": self._seq,
                "ts": round(now * 1000),
                "time": dt.datetime.fromtimestamp(now).strftime("%H:%M:%S.") + f"{int(now * 1000) % 1000:03d}",
                "level": level,
                "op": op,
                "table": table,
                "sql": _normalize(inline_params(sql, args)),
                "rows": int(rows or 0),
                "elapsed": round(float(elapsed_ms), 2),
                "api": source.get("api") or "-",
                "method": source.get("method") or "-",
                "client": source.get("client") or "-",
                "conn": conn_id,
                "error": error,
                "db": self.database,
            }
            self._entries.append(entry)
            self._total += 1
            self._sum_ms += float(elapsed_ms)
            self._by_op[op] = self._by_op.get(op, 0) + 1
            if not ok:
                self._errors += 1
            if level == "WARN":
                self._slow += 1
            subscribers = list(self._subscribers)

        payload = entry
        for sub in subscribers:
            try:
                sub.put_nowait(payload)
            except queue.Full:
                pass

    # ---------------- 查询 ----------------
    def snapshot(self, limit: int = 120, after_id: int = 0) -> list[dict]:
        with self._lock:
            data = list(self._entries)
        if after_id:
            data = [item for item in data if item["id"] > after_id]
        return data[-limit:]

    def stats(self) -> dict:
        now = time.time()
        with self._lock:
            recent = [item for item in self._entries if item["ts"] >= (now - 10) * 1000]
            total = self._total
            avg = round(self._sum_ms / total, 2) if total else 0.0
            return {
                "total": total,
                "qps": round(len(recent) / 10.0, 1),
                "avg_ms": avg,
                "errors": self._errors,
                "slow": self._slow,
                "by_op": dict(self._by_op),
                "uptime": int(now - self._started_at),
                "buffer": len(self._entries),
                "database": self.database,
            }

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()

    # ---------------- 订阅（SSE） ----------------
    def subscribe(self) -> queue.Queue:
        sub: queue.Queue = queue.Queue(maxsize=SUB_QUEUE_SIZE)
        with self._lock:
            self._subscribers.add(sub)
        return sub

    def unsubscribe(self, sub: queue.Queue) -> None:
        with self._lock:
            self._subscribers.discard(sub)

    def subscriber_count(self) -> int:
        with self._lock:
            return len(self._subscribers)


tracer = SqlTrace()