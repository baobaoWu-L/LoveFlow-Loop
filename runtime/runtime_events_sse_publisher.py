"""
SSE 事件发布器 — Desktop 前端通过 EventSource 接收实时状态更新
"""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any, Optional, Callable


class SSEPublisher:
    """SSE 事件发布器 — 向 Desktop 推送 Loop 状态变化"""



    def __init__(self):
        self._subscribers: list[asyncio.Queue] = []
        self._event_id = 0

    def subscribe(self) -> asyncio.Queue:
        """订阅事件流，返回一个 AsyncQueue"""
        q: asyncio.Queue = asyncio.Queue(maxsize=100)
        self._subscribers.append(q)
        return q

    def unsubscribe(self, q: asyncio.Queue):
        """取消订阅"""
        if q in self._subscribers:
            self._subscribers.remove(q)

    async def publish(self, event_type: str, data: dict):
        """发布事件给所有订阅者"""
        self._event_id += 1
        message = {
            "id": self._event_id,
            "event": event_type,
            "data": data,
            "timestamp": time.time(),
        }

        dead = []
        for q in self._subscribers:
            try:
                q.put_nowait(message)
            except asyncio.QueueFull:
                dead.append(q)

        for q in dead:
            self._subscribers.remove(q)

    # === 便捷方法 ===

    async def loop_state_change(self, state: str, step: int, message: str = ""):
        await self.publish("loop_state", {
            "status": "running",
            "current_step": state,
            "step_count": step,
            "message": message,
        })

    async def loop_completed(self, success: bool, steps: int, duration: float):
        await self.publish("loop_completed", {
            "status": "completed" if success else "failed",
            "step_count": steps,
            "duration_seconds": round(duration, 1),
        })

    async def file_changed(self, file_path: str, operation: str, patch_id: str):
        await self.publish("file_changed", {
            "patch_id": patch_id,
            "file_path": file_path,
            "operation": operation,
            "timestamp": time.time(),
        })

    async def test_results(self, report: dict):
        await self.publish("test_results", report)

    async def log(self, level: str, message: str):
        await self.publish("log", {
            "level": level,
            "message": message,
            "timestamp": time.time(),
        })

    async def stats_update(self, stats: dict):
        await self.publish("stats", stats)


# 全局发布器实例
_publisher: Optional[SSEPublisher] = None


def get_sse_publisher() -> SSEPublisher:
    global _publisher
    if _publisher is None:
        _publisher = SSEPublisher()
    return _publisher
