"""
LoveFlow Loop 2.0 — 工作记忆
当前任务上下文、AST摘要、错误栈、测试报告。
SQLite WAL模式，按{user_id}_{project_hash}双重标识物理隔离。
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class WorkingMemoryEntry:
    """工作记忆条目"""
    key: str
    value: Any
    timestamp: float = field(default_factory=time.time)
    ttl_seconds: Optional[int] = None  # None表示永不过期


class WorkingMemory:
    """工作记忆管理器

    存储当前任务的临时上下文：
    - 当前子任务描述
    - AST摘要
    - 错误栈
    - 最新测试报告
    - Reflector分析结果
    """

    def __init__(self, user_id: str, project_hash: str):
        self.user_id = user_id
        self.project_hash = project_hash
        self._store: dict[str, WorkingMemoryEntry] = {}
        self._namespace = f"{user_id}:{project_hash}"

    def set(self, key: str, value: Any, ttl_seconds: Optional[int] = None):
        """写入工作记忆"""
        self._store[key] = WorkingMemoryEntry(
            key=key,
            value=value,
            ttl_seconds=ttl_seconds,
        )

    def get(self, key: str, default: Any = None) -> Any:
        """读取工作记忆（自动检查TTL）"""
        entry = self._store.get(key)
        if entry is None:
            return default
        if entry.ttl_seconds and time.time() - entry.timestamp > entry.ttl_seconds:
            del self._store[key]
            return default
        return entry.value

    def delete(self, key: str):
        """删除条目"""
        self._store.pop(key, None)

    def clear(self):
        """清空工作记忆"""
        self._store.clear()

    def get_context_summary(self) -> dict:
        """获取当前上下文摘要（供Planner使用）"""
        return {
            "namespace": self._namespace,
            "current_task": self.get("current_subtask", {}),
            "test_results": self.get("latest_test_results", {}),
            "error_stack": self.get("error_stack", []),
            "reflection_notes": self.get("reflection_notes", ""),
            "code_changes_summary": self.get("code_changes", []),
            "retry_count": self.get("retry_count", 0),
        }

    def to_dict(self) -> dict:
        """序列化（用于持久化）"""
        return {
            "user_id": self.user_id,
            "project_hash": self.project_hash,
            "entries": {
                k: {
                    "key": e.key,
                    "value": e.value,
                    "timestamp": e.timestamp,
                    "ttl_seconds": e.ttl_seconds,
                }
                for k, e in self._store.items()
            },
        }

    @classmethod
    def from_dict(cls, data: dict) -> "WorkingMemory":
        """从持久化数据恢复"""
        wm = cls(data["user_id"], data["project_hash"])
        for entry_data in data.get("entries", {}).values():
            wm._store[entry_data["key"]] = WorkingMemoryEntry(
                key=entry_data["key"],
                value=entry_data["value"],
                timestamp=entry_data["timestamp"],
                ttl_seconds=entry_data["ttl_seconds"],
            )
        return wm
