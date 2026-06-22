"""
LoveFlow Loop 2.0 — SQLite持久化管理器
单例写入队列（asyncio.Queue + 专属Writer Task）+ run_in_executor线程卸载。
busy_timeout=3000ms作为最后防线。按{user_id}_{project_hash}路由。
"""

from __future__ import annotations

import asyncio
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional


class WriteQueueFullError(Exception):
    """写入队列已满（背压触发）"""
    pass


@dataclass
class WriteOperation:
    """一次写操作"""
    sql: str
    params: tuple = ()
    callback: Optional[asyncio.Future] = None
    timestamp: float = field(default_factory=time.time)


class SQLiteManager:
    """SQLite持久化管理器

    核心设计：
    - 单例异步写入队列（asyncio.Queue(maxsize=100)）
    - 专属Writer Task：从队列取操作 → run_in_executor → 线程池执行
    - 读操作直连WAL，不受写入队列影响
    - busy_timeout=3000ms最后防线
    - 按{user_id}_{project_hash}物理隔离
    """

    def __init__(
        self,
        project_root: str | Path,
        user_id: str,
        project_hash: str,
        queue_max_size: int = 100,
        busy_timeout_ms: int = 3000,
    ):
        self.project_root = Path(project_root)
        self.user_id = user_id
        self.project_hash = project_hash

        db_dir = self.project_root / ".loveflow" / "projects" / f"{user_id}_{project_hash}"
        db_dir.mkdir(parents=True, exist_ok=True)
        self._db_path = db_dir / "state.db"

        # 写入队列
        self._write_queue: asyncio.Queue[WriteOperation] = asyncio.Queue(maxsize=queue_max_size)
        self._writer_task: Optional[asyncio.Task] = None
        self._queue_max_size = queue_max_size
        self._busy_timeout_ms = busy_timeout_ms

        # 遥测
        self._busy_event_count = 0
        self._busy_event_last_hour = 0

    async def start(self):
        """启动写入队列消费者"""
        self._writer_task = asyncio.create_task(self._writer_loop())
        await self._init_db()

    async def stop(self):
        """停止写入队列"""
        if self._writer_task:
            self._writer_task.cancel()
            try:
                await self._writer_task
            except asyncio.CancelledError:
                pass

    async def execute_write(self, sql: str, params: tuple = ()):
        """执行写操作（通过队列序列化）"""
        if self._write_queue.qsize() >= self._queue_max_size:
            raise WriteQueueFullError(
                f"Write queue full ({self._queue_max_size}). Backpressure triggered."
            )

        future: asyncio.Future = asyncio.get_event_loop().create_future()
        operation = WriteOperation(sql=sql, params=params, callback=future)
        await self._write_queue.put(operation)

        return await future

    async def execute_read(self, sql: str, params: tuple = ()) -> list[tuple]:
        """执行读操作（直接访问WAL，不经过队列）"""
        loop = asyncio.get_event_loop()

        def _read():
            conn = sqlite3.connect(str(self._db_path))
            conn.row_factory = sqlite3.Row
            conn.execute(f"PRAGMA busy_timeout={self._busy_timeout_ms}")
            try:
                cursor = conn.execute(sql, params)
                rows = cursor.fetchall()
                return [tuple(r) for r in rows]
            except sqlite3.OperationalError as e:
                if "database is locked" in str(e).lower():
                    self._busy_event_count += 1
                raise
            finally:
                conn.close()

        return await loop.run_in_executor(None, _read)

    async def execute_read_one(self, sql: str, params: tuple = ()) -> Optional[tuple]:
        """执行读操作，返回单行"""
        rows = await self.execute_read(sql, params)
        return rows[0] if rows else None

    # ========================================================================
    # 内部
    # ========================================================================

    async def _writer_loop(self):
        """写入队列消费者（专属Writer Task）"""
        loop = asyncio.get_event_loop()

        while True:
            try:
                operation = await self._write_queue.get()

                try:
                    result = await loop.run_in_executor(
                        None,
                        self._sync_write,
                        operation.sql,
                        operation.params,
                    )
                    if operation.callback:
                        operation.callback.set_result(result)
                except Exception as e:
                    if operation.callback:
                        operation.callback.set_exception(e)
                finally:
                    self._write_queue.task_done()

            except asyncio.CancelledError:
                break

    def _sync_write(self, sql: str, params: tuple):
        """同步写操作（在线程池中执行）"""
        conn = sqlite3.connect(str(self._db_path))
        conn.execute(f"PRAGMA journal_mode=WAL")
        conn.execute(f"PRAGMA synchronous=FULL")
        conn.execute(f"PRAGMA busy_timeout={self._busy_timeout_ms}")

        try:
            conn.execute("BEGIN IMMEDIATE")
            cursor = conn.execute(sql, params)
            conn.commit()
            return cursor.rowcount if cursor else 0
        except sqlite3.OperationalError as e:
            conn.rollback()
            if "database is locked" in str(e).lower():
                self._busy_event_count += 1
            raise
        finally:
            conn.close()

    async def _init_db(self):
        """初始化数据库表结构"""
        await self.execute_write("""
            CREATE TABLE IF NOT EXISTS loop_sessions (
                id TEXT PRIMARY KEY,
                user_requirement TEXT,
                status TEXT DEFAULT 'running',
                started_at REAL,
                completed_at REAL,
                steps_completed INTEGER DEFAULT 0,
                test_pass_rate REAL DEFAULT 0.0,
                error_message TEXT
            )
        """)

        await self.execute_write("""
            CREATE TABLE IF NOT EXISTS undo_patches (
                patch_id TEXT PRIMARY KEY,
                session_id TEXT,
                file_path TEXT NOT NULL,
                operation TEXT NOT NULL,
                original_content TEXT,
                new_content TEXT,
                original_sha256 TEXT,
                new_sha256 TEXT,
                created_at REAL,
                task_id TEXT
            )
        """)

        await self.execute_write("""
            CREATE TABLE IF NOT EXISTS decision_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT,
                timestamp TEXT,
                event_type TEXT,
                state TEXT,
                step INTEGER,
                message TEXT,
                metadata TEXT
            )
        """)

        await self.execute_write("""
            CREATE TABLE IF NOT EXISTS semantic_cache (
                cache_key TEXT PRIMARY KEY,
                response_data TEXT NOT NULL,
                created_at REAL NOT NULL,
                ttl_seconds INTEGER DEFAULT 3600
            )
        """)

        await self.execute_write("""
            CREATE INDEX IF NOT EXISTS idx_undo_patches_session
            ON undo_patches(session_id)
        """)

        await self.execute_write("""
            CREATE INDEX IF NOT EXISTS idx_undo_patches_file
            ON undo_patches(file_path)
        """)

    def get_busy_stats(self) -> dict:
        """获取SQLITE_BUSY统计（用于遥测）"""
        return {
            "busy_event_count": self._busy_event_count,
            "queue_size": self._write_queue.qsize(),
            "queue_max_size": self._queue_max_size,
        }
