"""
LoveFlow Loop 2.0 — LLM协议适配器
统一抽象 Anthropic Messages API 与 OpenAI Chat Completions API，
支持Tool Use格式自动转换。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional

import json


class Provider(str, Enum):
    ANTHROPIC = "anthropic"
    OPENAI = "openai"


class Role(str, Enum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


@dataclass
class ToolDefinition:
    """统一工具定义"""
    name: str
    description: str
    parameters: dict[str, Any]  # JSON Schema


@dataclass
class ToolCall:
    """统一工具调用"""
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class ToolResult:
    """统一工具结果"""
    tool_call_id: str
    content: str
    is_error: bool = False


@dataclass
class Message:
    """统一消息格式"""
    role: Role
    content: str | list[dict[str, Any]]
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_call_id: Optional[str] = None
    name: Optional[str] = None


@dataclass
class LLMRequest:
    """统一LLM请求"""
    model: str
    messages: list[Message]
    tools: list[ToolDefinition] = field(default_factory=list)
    max_tokens: int = 8192
    temperature: float = 0.0
    top_p: float = 1.0
    stream: bool = False
    system: Optional[str] = None

    def estimate_input_tokens(self) -> int:
        """粗略估算输入Token数（字符数/4）"""
        total_chars = 0
        if self.system:
            total_chars += len(self.system)
        for msg in self.messages:
            if isinstance(msg.content, str):
                total_chars += len(msg.content)
            else:
                total_chars += len(json.dumps(msg.content))
            for tc in msg.tool_calls:
                total_chars += len(json.dumps(tc.arguments))
        for tool in self.tools:
            total_chars += len(json.dumps(tool.parameters))
        return max(1, total_chars // 4)


@dataclass
class LLMResponse:
    """统一LLM响应"""
    model: str
    content: str
    reasoning_content: str = ""  # 推理模型的思考过程（DeepSeek-R1、o1等）
    tool_calls: list[ToolCall] = field(default_factory=list)
    stop_reason: str = "end_turn"
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    raw_response: Any = None


class ProtocolAdapter(ABC):
    """协议适配器抽象基类"""

    @abstractmethod
    def to_provider_request(self, request: LLMRequest) -> dict[str, Any]:
        """将统一请求转换为提供商格式"""
        ...

    @abstractmethod
    def from_provider_response(
        self, response: Any, request: LLMRequest
    ) -> LLMResponse:
        """将提供商响应转换为统一格式"""
        ...

    @abstractmethod
    def from_provider_stream_chunk(
        self, chunk: Any
    ) -> Optional[dict[str, Any]]:
        """解析流式响应块，返回增量delta或None"""
        ...

    @abstractmethod
    def get_provider(self) -> Provider:
        """返回提供商类型"""
        ...


class AnthropicAdapter(ProtocolAdapter):
    """Anthropic Messages API适配器"""

    def to_provider_request(self, request: LLMRequest) -> dict[str, Any]:
        system = None
        messages = []

        # 提取system消息
        if request.system:
            system = request.system
        else:
            for msg in request.messages:
                if msg.role == Role.SYSTEM:
                    system = msg.content if isinstance(msg.content, str) else ""
                    break

        # 转换消息
        for msg in request.messages:
            if msg.role == Role.SYSTEM:
                continue

            anthropic_msg: dict[str, Any] = {"role": msg.role.value}

            if msg.role == Role.ASSISTANT and msg.tool_calls:
                anthropic_msg["content"] = [
                    {
                        "type": "tool_use",
                        "id": tc.id,
                        "name": tc.name,
                        "input": tc.arguments,
                    }
                    for tc in msg.tool_calls
                ]
            elif msg.role == Role.TOOL and msg.tool_call_id:
                anthropic_msg["content"] = [
                    {
                        "type": "tool_result",
                        "tool_use_id": msg.tool_call_id,
                        "content": msg.content,
                        "is_error": msg.is_error if hasattr(msg, "is_error") else False,
                    }
                ]
            elif isinstance(msg.content, str):
                anthropic_msg["content"] = msg.content
            else:
                anthropic_msg["content"] = msg.content

            messages.append(anthropic_msg)

        # 转换工具定义
        tools = []
        for tool in request.tools:
            tools.append({
                "name": tool.name,
                "description": tool.description,
                "input_schema": tool.parameters,
            })

        provider_request: dict[str, Any] = {
            "model": request.model,
            "messages": messages,
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
        }

        if system:
            provider_request["system"] = system
        if tools:
            provider_request["tools"] = tools
        if request.top_p != 1.0:
            provider_request["top_p"] = request.top_p

        return provider_request

    def from_provider_response(
        self, response: Any, request: LLMRequest
    ) -> LLMResponse:
        content = ""
        tool_calls: list[ToolCall] = []

        for block in response.content:
            if block.type == "text":
                content += block.text
            elif block.type == "tool_use":
                tool_calls.append(ToolCall(
                    id=block.id,
                    name=block.name,
                    arguments=block.input if isinstance(block.input, dict) else {},
                ))

        return LLMResponse(
            model=response.model,
            content=content,
            tool_calls=tool_calls,
            stop_reason=response.stop_reason or "end_turn",
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            raw_response=response,
        )

    def from_provider_stream_chunk(
        self, chunk: Any
    ) -> Optional[dict[str, Any]]:
        if chunk.type == "content_block_delta":
            if chunk.delta.type == "text_delta":
                return {"type": "text", "text": chunk.delta.text}
            elif chunk.delta.type == "input_json_delta":
                return {
                    "type": "tool_input_json",
                    "partial_json": chunk.delta.partial_json,
                }
        elif chunk.type == "content_block_start":
            if chunk.content_block.type == "tool_use":
                return {
                    "type": "tool_start",
                    "id": chunk.content_block.id,
                    "name": chunk.content_block.name,
                }
        elif chunk.type == "message_delta":
            return {
                "type": "message_delta",
                "stop_reason": chunk.delta.stop_reason,
                "input_tokens": chunk.usage.input_tokens if hasattr(chunk, "usage") else 0,
                "output_tokens": chunk.usage.output_tokens if hasattr(chunk, "usage") else 0,
            }

        return None

    def get_provider(self) -> Provider:
        return Provider.ANTHROPIC


class OpenAIAdapter(ProtocolAdapter):
    """OpenAI Chat Completions API适配器"""

    def to_provider_request(self, request: LLMRequest) -> dict[str, Any]:
        messages: list[dict[str, Any]] = []

        if request.system:
            messages.append({"role": "system", "content": request.system})

        for msg in request.messages:
            if msg.role == Role.SYSTEM:
                if not request.system:
                    messages.append({
                        "role": "system",
                        "content": msg.content if isinstance(msg.content, str) else "",
                    })
                continue

            oai_msg: dict[str, Any] = {"role": msg.role.value}

            if msg.role == Role.ASSISTANT and msg.tool_calls:
                oai_msg["content"] = msg.content if isinstance(msg.content, str) else None
                oai_msg["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.name,
                            "arguments": json.dumps(tc.arguments),
                        },
                    }
                    for tc in msg.tool_calls
                ]
            elif msg.role == Role.TOOL:
                oai_msg["tool_call_id"] = msg.tool_call_id
                oai_msg["content"] = msg.content
            elif isinstance(msg.content, str):
                oai_msg["content"] = msg.content
            else:
                oai_msg["content"] = msg.content

            messages.append(oai_msg)

        # 转换工具定义
        tools = []
        for tool in request.tools:
            tools.append({
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters,
                },
            })

        provider_request: dict[str, Any] = {
            "model": request.model,
            "messages": messages,
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
        }

        if tools:
            provider_request["tools"] = tools
        if request.top_p != 1.0:
            provider_request["top_p"] = request.top_p

        return provider_request

    def from_provider_response(
        self, response: Any, request: LLMRequest
    ) -> LLMResponse:
        choice = response.choices[0]
        content = choice.message.content or ""
        tool_calls: list[ToolCall] = []

        # 推理模型的 reasoning_content 可能不在 SDK 的标准字段中
        reasoning = ""
        try:
            reasoning = getattr(choice.message, "reasoning_content", "") or ""
        except Exception:
            pass
        if not reasoning:
            # 尝试从 raw response dict 中提取
            try:
                raw = response.model_dump() if hasattr(response, "model_dump") else {}
                reasoning = raw.get("choices", [{}])[0].get("message", {}).get("reasoning_content", "")
            except Exception:
                pass

        if choice.message.tool_calls:
            for tc in choice.message.tool_calls:
                try:
                    args = json.loads(tc.function.arguments)
                except json.JSONDecodeError:
                    args = {}
                tool_calls.append(ToolCall(
                    id=tc.id,
                    name=tc.function.name,
                    arguments=args,
                ))

        return LLMResponse(
            model=response.model,
            content=content,
            reasoning_content=reasoning,
            tool_calls=tool_calls,
            stop_reason=choice.finish_reason or "stop",
            input_tokens=response.usage.prompt_tokens,
            output_tokens=response.usage.completion_tokens,
            raw_response=response,
        )

    def from_provider_stream_chunk(
        self, chunk: Any
    ) -> Optional[dict[str, Any]]:
        if not chunk.choices:
            return None

        delta = chunk.choices[0].delta

        if delta.content:
            return {"type": "text", "text": delta.content}

        if delta.tool_calls:
            tc = delta.tool_calls[0]
            result: dict[str, Any] = {"type": "tool_delta", "index": tc.index}

            if tc.id:
                result["id"] = tc.id
                result["name"] = tc.function.name if tc.function else ""
            if tc.function and tc.function.arguments:
                result["arguments"] = tc.function.arguments

            return result

        if chunk.choices[0].finish_reason:
            return {
                "type": "message_delta",
                "stop_reason": chunk.choices[0].finish_reason,
            }

        return None

    def get_provider(self) -> Provider:
        return Provider.OPENAI


# ============================================================================
# 适配器工厂
# ============================================================================

_ADAPTER_REGISTRY: dict[str, type[ProtocolAdapter]] = {
    "anthropic": AnthropicAdapter,
    "openai": OpenAIAdapter,
}


def create_adapter(provider: str) -> ProtocolAdapter:
    """根据提供商字符串创建对应的协议适配器"""
    adapter_cls = _ADAPTER_REGISTRY.get(provider.lower())
    if adapter_cls is None:
        raise ValueError(
            f"Unknown provider: {provider}. "
            f"Supported: {list(_ADAPTER_REGISTRY.keys())}"
        )
    return adapter_cls()


def detect_provider(model_id: str) -> str:
    """从模型ID自动推断提供商类型"""
    model_lower = model_id.lower()
    if any(x in model_lower for x in ("claude", "anthropic")):
        return "anthropic"
    if any(x in model_lower for x in ("gpt", "openai", "o1", "o3", "o4")):
        return "openai"
    if any(x in model_lower for x in ("deepseek", "gemini", "qwen", "glm")):
        return "openai"
    return "openai"


