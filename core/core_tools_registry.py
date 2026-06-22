"""
LoveFlow Loop 2.0 — 工具注册表（Claude Code风格）
统一管理所有可用工具的定义、执行和权限控制。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from .core_llm_protocol_adapter import ToolDefinition


class ToolCategory:
    FILESYSTEM = "filesystem"
    SHELL = "shell"
    TEST = "test"
    GIT = "git"
    SEARCH = "search"
    CODE_INDEX = "code_index"


@dataclass
class ToolExecutionResult:
    """工具执行结果"""
    success: bool
    content: str
    error: Optional[str] = None
    metadata: dict[str, Any] = field(default_factory=dict)


class RegisteredTool:
    """注册的工具"""

    def __init__(
        self,
        name: str,
        description: str,
        parameters: dict[str, Any],
        handler: Callable[..., Any],
        category: str,
        requires_sandbox: bool = False,
        is_read_only: bool = False,
        is_destructive: bool = False,
    ):
        self.name = name
        self.description = description
        self.parameters = parameters
        self.handler = handler
        self.category = category
        self.requires_sandbox = requires_sandbox
        self.is_read_only = is_read_only
        self.is_destructive = is_destructive

    def to_tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name=self.name,
            description=self.description,
            parameters=self.parameters,
        )

    async def execute(self, arguments: dict[str, Any]) -> ToolExecutionResult:
        """执行工具"""
        try:
            result = await self.handler(**arguments) if hasattr(self.handler, '__call__') else self.handler(**arguments)
            if isinstance(result, ToolExecutionResult):
                return result
            if isinstance(result, str):
                return ToolExecutionResult(success=True, content=result)
            return ToolExecutionResult(success=True, content=str(result))
        except Exception as e:
            return ToolExecutionResult(
                success=False,
                content="",
                error=f"{type(e).__name__}: {str(e)}",
            )


class ToolRegistry:
    """工具注册表

    管理所有工具的生命周期，提供：
    - 工具注册/注销
    - 按类别查询
    - 权限检查
    - LLM Tool Definition格式导出
    """

    def __init__(self):
        self._tools: dict[str, RegisteredTool] = {}
        self._categories: dict[str, list[str]] = {}

    def register(self, tool: RegisteredTool):
        """注册一个工具"""
        self._tools[tool.name] = tool
        if tool.category not in self._categories:
            self._categories[tool.category] = []
        if tool.name not in self._categories[tool.category]:
            self._categories[tool.category].append(tool.name)

    def unregister(self, tool_name: str):
        """注销一个工具"""
        if tool_name in self._tools:
            tool = self._tools.pop(tool_name)
            if tool.category in self._categories:
                self._categories[tool.category].remove(tool_name)

    def get_tool(self, name: str) -> Optional[RegisteredTool]:
        """获取工具"""
        return self._tools.get(name)

    def get_tools_by_category(self, category: str) -> list[RegisteredTool]:
        """按类别获取工具列表"""
        names = self._categories.get(category, [])
        return [self._tools[n] for n in names if n in self._tools]

    def get_all_tool_definitions(self) -> list[ToolDefinition]:
        """获取所有工具的LLM Tool Definition格式"""
        return [tool.to_tool_definition() for tool in self._tools.values()]

    def get_read_only_tools(self) -> list[RegisteredTool]:
        """获取所有只读工具"""
        return [t for t in self._tools.values() if t.is_read_only]

    async def execute_tool(
        self, name: str, arguments: dict[str, Any]
    ) -> ToolExecutionResult:
        """执行指定工具"""
        tool = self._tools.get(name)
        if tool is None:
            return ToolExecutionResult(
                success=False,
                content="",
                error=f"Unknown tool: {name}",
            )
        return await tool.execute(arguments)

    @property
    def tool_count(self) -> int:
        return len(self._tools)

    @property
    def tool_names(self) -> list[str]:
        return list(self._tools.keys())


# ============================================================================
# 全局工具注册表实例
# ============================================================================

_global_registry: Optional[ToolRegistry] = None


def get_tool_registry() -> ToolRegistry:
    """获取全局工具注册表（懒初始化）"""
    global _global_registry
    if _global_registry is None:
        _global_registry = ToolRegistry()
    return _global_registry
