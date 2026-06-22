"""
LoveFlow Loop 2.0 — 增量JSON修复器
封装json_repair库，提供流式工具调用JSON的实时修补能力。
"""

from __future__ import annotations

import json
import re


class ToolCallRepairExhaustedError(Exception):
    """工具调用修正耗尽异常（2次修正均失败，显式抛出不静默）"""

    def __init__(self, tool_name: str, broken_json: str, attempts: int):
        self.tool_name = tool_name
        self.broken_json = broken_json
        self.attempts = attempts
        super().__init__(
            f"Tool call repair exhausted for '{tool_name}' after {attempts} attempts. "
            f"Broken JSON (truncated): {broken_json[:200]}"
        )


class StreamJSONRepair:
    """流式工具调用JSON修复器

    四层防御中的第一层：
    1. 增量JSON修复（json_repair）
    2. Pydantic Schema强校验（在Gateway层处理）
    3. 精简Schema修正Prompt（在Gateway层处理）
    4. ToolCallRepairExhaustedError显式抛错（在Gateway层处理）
    """

    def __init__(self):
        self._use_json_repair = self._check_json_repair_available()

    @staticmethod
    def _check_json_repair_available() -> bool:
        """检查json_repair库是否可用"""
        try:
            import json_repair  # noqa: F401
            return True
        except ImportError:
            return False

    def repair(self, broken_json: str) -> str:
        """尝试修复损坏的JSON字符串

        处理以下常见问题：
        - 截断的JSON（流式输出未完成）
        - 多余的逗号
        - 未闭合的引号
        - 单引号代替双引号
        - 缺少逗号
        """
        if self._use_json_repair:
            try:
                from json_repair import repair_json
                return repair_json(broken_json)
            except Exception:
                pass

        # 备用修复逻辑（不依赖json_repair）
        return self._fallback_repair(broken_json)

    def _fallback_repair(self, broken_json: str) -> str:
        """内置修复逻辑（当json_repair不可用时）"""
        text = broken_json.strip()

        # 1. 修复单引号
        # (简单情况：键值对中的单引号)
        # 这里做保守处理，避免破坏字符串内容中的引号

        # 2. 移除尾部多余逗号
        text = re.sub(r',\s*}', '}', text)
        text = re.sub(r',\s*]', ']', text)

        # 3. 闭合未完成的字符串
        # 统计引号数量，如果是奇数则补一个
        if text.count('"') % 2 != 0:
            text += '"'

        # 4. 闭合未完成的大括号/中括号
        open_braces = text.count('{') - text.count('}')
        open_brackets = text.count('[') - text.count(']')

        text += '}' * open_braces
        text += ']' * open_brackets

        return text

    def validate_and_repair(self, raw_json: str) -> tuple[str, bool]:
        """尝试修复并验证JSON

        Returns:
            (repaired_json, success): 修复后的JSON字符串和是否成功
        """
        try:
            repaired = self.repair(raw_json)
            json.loads(repaired)
            return repaired, True
        except (json.JSONDecodeError, ValueError):
            return raw_json, False
