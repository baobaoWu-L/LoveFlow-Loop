"""
LoveFlow Loop 2.0 — 遥测数据采集与脱敏
匿名行为遥测（Opt-in），采集Loop统计、熔断原因、变异触发率等。
所有数据脱敏，不包含代码内容、文件路径、API Key。
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional


@dataclass
class TelemetryEvent:
    """遥测事件"""
    event_type: str
    timestamp: float = field(default_factory=time.time)
    data: dict[str, Any] = field(default_factory=dict)
    session_hash: str = ""


class TelemetryCollector:
    """遥测数据采集器

    采集指标（全部脱敏）：
    - Loop平均步数
    - 各节点耗时分布
    - 熔断原因分类
    - 变异测试触发率
    - 交付报告采纳率
    - SQLITE_BUSY事件频率
    - 流式工具调用解析失败/修复事件
    - repair_token_cost / repair_exhausted_count
    - 沙箱安全基线测试结果
    - Checkpoint恢复事件
    """

    DENY_FIELDS = {
        "code_content", "file_path", "api_key",
        "user_email", "project_name", "hostname",
    }

    def __init__(self, enabled: bool = False, flush_interval: int = 60):
        self.enabled = enabled
        self.flush_interval = flush_interval
        self._events: list[TelemetryEvent] = []
        self._session_hash = hashlib.sha256(
            f"{time.time()}:{id(self)}".encode()
        ).hexdigest()[:12]

    def record(self, event_type: str, data: Optional[dict] = None):
        """记录遥测事件"""
        if not self.enabled:
            return

        sanitized = self._sanitize(data or {})
        event = TelemetryEvent(
            event_type=event_type,
            data=sanitized,
            session_hash=self._session_hash,
        )
        self._events.append(event)

        if len(self._events) >= 50:
            self.flush()

    def record_loop_step(self, state: str, duration_ms: float):
        """记录Loop步骤"""
        self.record("loop_step", {
            "state": state,
            "duration_ms": round(duration_ms, 2),
        })

    def record_circuit_break(self, reason: str, step_count: int):
        """记录熔断事件"""
        self.record("circuit_break", {
            "reason": reason,
            "step_count": step_count,
        })

    def record_tool_call_repair(self, success: bool, attempts: int, token_cost: int):
        """记录工具调用修复事件"""
        self.record("tool_call_repair", {
            "success": success,
            "attempts": attempts,
            "token_cost": token_cost,
        })

    def record_sqlite_busy(self):
        """记录SQLITE_BUSY事件"""
        self.record("sqlite_busy", {"count": 1})

    def record_checkpoint_recovery(self, recovered: bool):
        """记录Checkpoint恢复事件"""
        self.record("checkpoint_recovery", {"recovered": recovered})

    def record_sandbox_baseline(self, platform: str, block_rate: float):
        """记录沙箱安全基线测试结果"""
        self.record("sandbox_baseline", {
            "platform": platform,
            "block_rate": round(block_rate, 4),
        })

    def flush(self) -> list[dict]:
        """导出并清空事件队列"""
        events = [
            {
                "type": e.event_type,
                "timestamp": e.timestamp,
                "data": e.data,
                "session": e.session_hash,
            }
            for e in self._events
        ]
        self._events.clear()
        return events

    def _sanitize(self, data: dict) -> dict:
        """脱敏处理：移除敏感字段"""
        return {
            k: v for k, v in data.items()
            if k not in self.DENY_FIELDS
        }

    def get_summary(self) -> dict:
        """获取当前会话的遥测摘要"""
        event_types = {}
        for e in self._events:
            event_types[e.event_type] = event_types.get(e.event_type, 0) + 1

        return {
            "session_hash": self._session_hash,
            "total_events": len(self._events),
            "event_types": event_types,
        }
