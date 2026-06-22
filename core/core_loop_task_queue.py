"""
LoveFlow Loop 2.0 — 子任务队列
管理子任务优先级、依赖关系、状态。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    BLOCKED = "blocked"


@dataclass
class SubTask:
    """子任务"""
    task_id: str
    description: str
    acceptance_tests: str = ""
    status: TaskStatus = TaskStatus.PENDING
    dependencies: list[str] = field(default_factory=list)
    priority: int = 5  # 1-10, 1=最高优先级
    estimated_complexity: int = 1  # 1-5
    files_to_modify: list[str] = field(default_factory=list)
    retry_count: int = 0


class TaskQueue:
    """子任务队列"""

    def __init__(self, max_size: int = 20):
        self._tasks: dict[str, SubTask] = {}
        self._order: list[str] = []
        self.max_size = max_size

    def add_task(self, task: SubTask):
        """添加子任务"""
        if len(self._tasks) >= self.max_size:
            raise ValueError(f"Task queue full (max: {self.max_size})")
        self._tasks[task.task_id] = task
        self._order.append(task.task_id)

    def get_next_task(self) -> Optional[SubTask]:
        """获取下一个可执行的任务（考虑依赖和优先级）"""
        available = [
            tid for tid in self._order
            if self._tasks[tid].status == TaskStatus.PENDING
            and self._are_dependencies_met(self._tasks[tid])
        ]
        if not available:
            return None

        # 按优先级排序（低数字=高优先级），然后按顺序
        available.sort(key=lambda tid: (self._tasks[tid].priority, self._order.index(tid)))
        return self._tasks[available[0]]

    def update_status(self, task_id: str, status: TaskStatus):
        """更新任务状态"""
        if task_id in self._tasks:
            self._tasks[task_id].status = status

    def has_pending(self) -> bool:
        """是否有待处理的任务"""
        return any(
            t.status == TaskStatus.PENDING
            for t in self._tasks.values()
        )

    def _are_dependencies_met(self, task: SubTask) -> bool:
        """检查任务的所有依赖是否已完成"""
        for dep_id in task.dependencies:
            dep = self._tasks.get(dep_id)
            if dep is None or dep.status != TaskStatus.COMPLETED:
                return False
        return True

    def to_dict(self) -> dict:
        """序列化"""
        return {
            "tasks": {tid: t.__dict__ for tid, t in self._tasks.items()},
            "order": self._order,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "TaskQueue":
        """反序列化"""
        tq = cls()
        for tid, task_data in data.get("tasks", {}).items():
            task = SubTask(**task_data)
            tq._tasks[tid] = task
        tq._order = data.get("order", [])
        return tq
