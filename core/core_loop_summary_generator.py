"""
LoveFlow Loop 2.0 — 交付说明书生成器
独立Token预算(≤2000) + 最小结构化兜底。
交付物永不为空。
"""

from __future__ import annotations

from typing import Any, Optional

from .core_llm_gateway import LLMGateway
from .core_llm_protocol_adapter import LLMRequest, Message, Role
from .core_llm_prompt_templates import SUMMARY_SYSTEM_PROMPT, MINIMAL_REPORT_TEMPLATE


class SummaryGenerator:
    """交付说明书生成器

    双层保障：
    1. 主模型生成完整报告（预算≤2000 tokens）
    2. 生成失败时输出最小结构化报告
    """

    def __init__(self, gateway: LLMGateway, token_budget: int = 2000):
        self.gateway = gateway
        self.token_budget = token_budget

    async def generate(self, execution_data: dict) -> Optional[str]:
        """生成交付说明书"""
        prompt = SUMMARY_SYSTEM_PROMPT.format(
            token_budget=self.token_budget,
            execution_data=self._format_execution_data(execution_data),
        )

        request = LLMRequest(
            model=self.gateway.model,
            messages=[Message(role=Role.USER, content=prompt)],
            system=SUMMARY_SYSTEM_PROMPT,
            max_tokens=min(self.token_budget, 2048),
            temperature=0.0,
        )

        try:
            response = await self.gateway.chat(request, enable_cache=False)
            if response.content and len(response.content) > 50:
                return response.content
        except Exception:
            pass

        return None

    def generate_minimal(self, execution_data: dict) -> str:
        """生成最小可用结构化报告（兜底）"""
        return MINIMAL_REPORT_TEMPLATE.format(
            task_id=execution_data.get("task_id", "N/A"),
            duration_seconds=execution_data.get("duration_seconds", 0),
            cost_usd="N/A",
            test_pass_rate=f"{execution_data.get('test_pass_rate', 0) * 100:.1f}",
            files_changed_count=execution_data.get("files_changed", 0),
            error_code=execution_data.get("error_code", "OK"),
        )

    def _format_execution_data(self, data: dict) -> str:
        """格式化执行数据为可读文本"""
        parts = []
        parts.append(f"Task ID: {data.get('task_id', 'N/A')}")
        parts.append(f"Test Pass Rate: {data.get('test_pass_rate', 0) * 100:.1f}%")

        decision_log = data.get("decision_log", [])
        if decision_log:
            parts.append("\nDecision Trail:")
            for entry in decision_log[-10:]:
                parts.append(
                    f"  [{entry.get('state', '?')}] {entry.get('message', '')}"
                )

        return "\n".join(parts)
