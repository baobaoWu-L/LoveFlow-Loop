"""
LoveFlow Loop 2.0 — 工作流执行管理器 (V1.1)
按 DAG 拓扑序执行节点，处理审批暂停、错误恢复、全局看门狗。
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Optional

from .core_workflow_graph_engine import (
    WorkflowDAG, WorkflowNode, NodeType, WorkflowToLoopConverter,
)


class ExecutionStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"        # 等待审批
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class NodeExecutionResult:
    """单个节点执行结果"""
    node_id: str
    node_type: str
    status: ExecutionStatus
    started_at: float = 0
    finished_at: float = 0
    error: Optional[str] = None
    output: dict[str, Any] = field(default_factory=dict)


@dataclass
class WorkflowExecutionResult:
    """工作流执行结果"""
    workflow_id: str
    status: ExecutionStatus
    node_results: list[NodeExecutionResult] = field(default_factory=list)
    total_duration: float = 0
    approval_required: bool = False
    approval_node_id: str = ""


class WorkflowExecutionManager:
    """工作流执行管理器

    - 按拓扑序执行 DAG 节点
    - 审批节点自动暂停，等待外部确认
    - 全局超时看门狗（默认 60 分钟）
    - 错误自动恢复（重试上游或回退）
    """

    def __init__(
        self,
        dag: WorkflowDAG,
        node_handlers: dict[str, Callable],
        watchdog_timeout_seconds: int = 3600,
    ):
        self.dag = dag
        self.node_handlers = node_handlers  # node_type → async handler
        self.watchdog_timeout = watchdog_timeout_seconds

        self._results: dict[str, NodeExecutionResult] = {}
        self._approval_event = asyncio.Event()
        self._approval_result: Optional[bool] = None
        self._cancelled = False
        self._emergency_stop = False

    # ========================================================================

    async def execute(self) -> WorkflowExecutionResult:
        """执行完整工作流"""
        start = time.monotonic()

        # 校验
        issues = self.dag.validate()
        if issues:
            return WorkflowExecutionResult(
                workflow_id=self.dag.id,
                status=ExecutionStatus.FAILED,
                node_results=[
                    NodeExecutionResult(
                        node_id="validate",
                        node_type="system",
                        status=ExecutionStatus.FAILED,
                        error="; ".join(issues),
                    )
                ],
            )

        order = self.dag.topological_order()

        # 看门狗
        async def watchdog():
            await asyncio.sleep(self.watchdog_timeout)
            self._cancelled = True

        watchdog_task = asyncio.create_task(watchdog())

        try:
            for node_id in order:
                if self._cancelled or self._emergency_stop:
                    break

                node = self.dag._get_node(node_id)
                if node is None:
                    continue

                result = await self._execute_node(node)

                if result.status == ExecutionStatus.PAUSED:
                    # 等待审批
                    await self._approval_event.wait()
                    self._approval_event.clear()

                    if self._approval_result:
                        result.status = ExecutionStatus.COMPLETED
                    else:
                        result.status = ExecutionStatus.CANCELLED
                        break

                if result.status == ExecutionStatus.FAILED:
                    # 尝试错误恢复：重试上游节点
                    recovered = await self._recover_from_error(node, result)
                    if not recovered:
                        break

            # 判断最终结果
            all_completed = all(
                r.status == ExecutionStatus.COMPLETED
                for r in self._results.values()
            )
            status = ExecutionStatus.COMPLETED if all_completed else ExecutionStatus.FAILED

            return WorkflowExecutionResult(
                workflow_id=self.dag.id,
                status=status,
                node_results=list(self._results.values()),
                total_duration=time.monotonic() - start,
            )

        finally:
            watchdog_task.cancel()

    async def _execute_node(self, node: WorkflowNode) -> NodeExecutionResult:
        """执行单个节点"""
        result = NodeExecutionResult(
            node_id=node.id,
            node_type=node.type.value,
            status=ExecutionStatus.RUNNING,
            started_at=time.monotonic(),
        )

        # 审批节点：暂停等待
        if node.type == NodeType.APPROVAL:
            result.status = ExecutionStatus.PAUSED
            self._results[node.id] = result
            return result

        # 执行节点处理器
        handler = self.node_handlers.get(node.type.value)
        if handler is None:
            result.status = ExecutionStatus.COMPLETED  # 跳过无处理器的节点
            result.finished_at = time.monotonic()
            self._results[node.id] = result
            return result

        try:
            output = await handler(node)
            result.output = output or {}
            result.status = ExecutionStatus.COMPLETED
        except Exception as e:
            result.status = ExecutionStatus.FAILED
            result.error = str(e)

        result.finished_at = time.monotonic()
        self._results[node.id] = result
        return result

    async def _recover_from_error(self, failed_node: WorkflowNode, result: NodeExecutionResult) -> bool:
        """错误恢复：重试上游节点（最多 1 次）"""
        # 找到上游节点
        upstream_edges = [e for e in self.dag.edges if e.target == failed_node.id]
        if not upstream_edges:
            return False  # 无上游，无法恢复

        for edge in upstream_edges:
            upstream_result = self._results.get(edge.source)
            if upstream_result and upstream_result.status == ExecutionStatus.COMPLETED:
                # 重新执行当前节点
                retry_result = await self._execute_node(failed_node)
                if retry_result.status == ExecutionStatus.COMPLETED:
                    return True

        return False

    # ========================================================================
    # 审批控制
    # ========================================================================

    def approve(self):
        """审批通过"""
        self._approval_result = True
        self._approval_event.set()

    def reject(self):
        """审批拒绝"""
        self._approval_result = False
        self._approval_event.set()

    # ========================================================================
    # 紧急控制
    # ========================================================================

    def emergency_stop(self):
        """紧急停止"""
        self._emergency_stop = True
        self._approval_result = False
        self._approval_event.set()

    def cancel(self):
        """取消执行"""
        self._cancelled = True

    # ========================================================================
    # 状态查询
    # ========================================================================

    def get_current_node(self) -> Optional[str]:
        """获取当前正在执行的节点"""
        for r in self._results.values():
            if r.status == ExecutionStatus.RUNNING:
                return r.node_id
        return None

    def get_progress(self) -> dict:
        """获取执行进度"""
        total = len(self.dag.nodes)
        completed = sum(
            1 for r in self._results.values()
            if r.status in (ExecutionStatus.COMPLETED,)
        )
        return {
            "total": total,
            "completed": completed,
            "running": self.get_current_node(),
            "percentage": completed / max(1, total) * 100,
        }
