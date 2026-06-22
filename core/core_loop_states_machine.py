"""
LoveFlow Loop 2.0 — 固定Loop状态机（V1.0核心）
Plan → Code → Test → Reflect → Integrate → Summary
熔断保护：单任务重试≤3、连续失败5次强制终止、最大步数限制
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Optional


class LoopState(Enum):
    """Loop状态枚举"""
    IDLE = auto()
    PLANNING = auto()
    CODING = auto()
    TESTING = auto()
    REFLECTING = auto()
    MUTATION_TESTING = auto()
    INTEGRATING = auto()
    REVIEWING = auto()
    SUMMARIZING = auto()
    COMPLETED = auto()
    FAILED = auto()


class TransitionReason(Enum):
    """状态转换原因"""
    PLAN_COMPLETE = auto()
    CODE_COMPLETE = auto()
    TESTS_PASSED = auto()
    TESTS_FAILED = auto()
    REFLECTION_COMPLETE = auto()
    REFLECTION_FAILED_REPEATEDLY = auto()
    MUTATION_PASSED = auto()
    MUTATION_FAILED = auto()
    INTEGRATION_COMPLETE = auto()
    ALL_TASKS_DONE = auto()
    REVIEW_PASSED = auto()
    REVIEW_FAILED = auto()
    SUMMARY_COMPLETE = auto()
    MAX_RETRIES_EXCEEDED = auto()
    CONSECUTIVE_FAILURES = auto()
    FATAL_ERROR = auto()
    USER_ABORT = auto()


@dataclass
class LoopContext:
    """Loop执行上下文"""
    task_id: str
    user_requirement: str
    project_root: str
    current_state: LoopState = LoopState.IDLE
    previous_state: Optional[LoopState] = None
    step_count: int = 0
    retry_count: int = 0
    consecutive_failures: int = 0
    decision_log: list[dict] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


class LoopStateMachine:
    """固定Loop状态机

    管理整个自主编码流程的状态转换，包含：
    - 状态转换验证
    - 熔断检查（重试次数、连续失败、最大步数）
    - 决策轨迹记录
    """

    # 合法的状态转换映射
    VALID_TRANSITIONS: dict[LoopState, set[LoopState]] = {
        LoopState.IDLE: {LoopState.PLANNING, LoopState.FAILED},
        LoopState.PLANNING: {LoopState.CODING, LoopState.FAILED},
        LoopState.CODING: {LoopState.TESTING, LoopState.FAILED},
        LoopState.TESTING: {
            LoopState.INTEGRATING,
            LoopState.MUTATION_TESTING,
            LoopState.REFLECTING,
            LoopState.FAILED,
        },
        LoopState.MUTATION_TESTING: {
            LoopState.INTEGRATING,
            LoopState.REFLECTING,
            LoopState.FAILED,
        },
        LoopState.REFLECTING: {
            LoopState.CODING,
            LoopState.FAILED,
        },
        LoopState.INTEGRATING: {
            LoopState.PLANNING,
            LoopState.REVIEWING,
            LoopState.FAILED,
        },
        LoopState.REVIEWING: {
            LoopState.SUMMARIZING,
            LoopState.PLANNING,
            LoopState.FAILED,
        },
        LoopState.SUMMARIZING: {
            LoopState.COMPLETED,
            LoopState.FAILED,
        },
        LoopState.FAILED: set(),
        LoopState.COMPLETED: set(),
    }

    def __init__(
        self,
        context: LoopContext,
        max_retries: int = 3,
        max_consecutive_failures: int = 5,
        max_steps: int = 50,
    ):
        self.context = context
        self.max_retries = max_retries
        self.max_consecutive_failures = max_consecutive_failures
        self.max_steps = max_steps

    @property
    def current_state(self) -> LoopState:
        return self.context.current_state

    def can_transition(self, target: LoopState) -> bool:
        """检查是否可以从当前状态转换到目标状态"""
        valid_targets = self.VALID_TRANSITIONS.get(self.context.current_state, set())
        return target in valid_targets

    def transition(
        self,
        target: LoopState,
        reason: TransitionReason,
        metadata: Optional[dict] = None,
    ) -> bool:
        """执行状态转换"""
        if not self.can_transition(target):
            self._log_decision(
                f"Invalid transition: {self.context.current_state} → {target}",
                "error",
            )
            return False

        self.context.previous_state = self.context.current_state
        self.context.current_state = target
        self.context.step_count += 1

        self._log_decision(
            f"{self.context.previous_state} → {target} ({reason.name})",
            "transition",
            metadata,
        )

        self._check_circuit_breakers()
        return True

    def _check_circuit_breakers(self):
        """熔断检查"""
        # 熔断1：单任务重试次数
        if self.context.retry_count > self.max_retries:
            self.context.current_state = LoopState.FAILED
            self._log_decision(
                f"Circuit breaker: max retries ({self.max_retries}) exceeded",
                "circuit_break",
            )

        # 熔断2：连续测试失败
        if self.context.consecutive_failures >= self.max_consecutive_failures:
            self.context.current_state = LoopState.FAILED
            self._log_decision(
                f"Circuit breaker: {self.context.consecutive_failures} "
                f"consecutive failures (max: {self.max_consecutive_failures})",
                "circuit_break",
            )

        # 熔断3：最大步数
        if self.context.step_count >= self.max_steps:
            self.context.current_state = LoopState.FAILED
            self._log_decision(
                f"Circuit breaker: max steps ({self.max_steps}) exceeded",
                "circuit_break",
            )

    def record_retry(self):
        """记录一次重试"""
        self.context.retry_count += 1

    def record_test_failure(self):
        """记录一次测试失败"""
        self.context.consecutive_failures += 1

    def record_test_success(self):
        """重置连续失败计数"""
        self.context.consecutive_failures = 0

    def _log_decision(
        self,
        message: str,
        event_type: str,
        metadata: Optional[dict] = None,
    ):
        """记录决策轨迹"""
        from datetime import datetime
        entry = {
            "timestamp": datetime.now().isoformat(),
            "event_type": event_type,
            "state": self.context.current_state.name,
            "step": self.context.step_count,
            "message": message,
            "metadata": metadata or {},
        }
        self.context.decision_log.append(entry)

        if event_type == "error":
            self.context.errors.append(message)

    def get_decision_trail(self) -> list[dict]:
        """获取完整决策轨迹"""
        return self.context.decision_log

    def is_terminal(self) -> bool:
        """检查是否处于终止状态"""
        return self.context.current_state in {
            LoopState.COMPLETED,
            LoopState.FAILED,
        }
