"""
LoveFlow Loop 2.0 — 统一LLM Gateway
用户配置 api_key + base_url + model 即可接入任意兼容模型。
支持 Anthropic 协议和 OpenAI 协议。
"""

from __future__ import annotations

import json
from typing import Any, Callable, Optional

from .core_llm_protocol_adapter import (
    ProtocolAdapter,
    LLMRequest,
    LLMResponse,
    Message,
    Role,
    ToolCall,
    ToolDefinition,
    create_adapter,
    detect_provider,
    Provider,
)
from .core_llm_semantic_cache import SemanticCache, cache_key_from_request
from .core_llm_stream_json_repair import StreamJSONRepair, ToolCallRepairExhaustedError
from .core_llm_prompt_templates import REPAIR_PROMPT_TEMPLATE

from configs.configs_default_values import (
    REPAIR_PROMPT_MAX_TOKENS,
    REPAIR_MAX_RETRIES,
)


class GatewayError(Exception):
    pass


class _DictObj:
    """让 dict 支持属性访问，兼容适配器的 response.xxx 写法"""
    def __init__(self, data: dict):
        self._data = data
    def __getattr__(self, name: str):
        if name == "_data":
            return self.__dict__["_data"]
        val = self._data.get(name)
        if isinstance(val, dict):
            return _DictObj(val)
        if isinstance(val, list):
            return [_DictObj(v) if isinstance(v, dict) else v for v in val]
        return val
    def __getitem__(self, key):
        return self._data[key]
    def __iter__(self):
        return iter(self._data)
    def __len__(self):
        return len(self._data)
    def __contains__(self, key):
        return key in self._data
    def get(self, key, default=None):
        return self._data.get(key, default)
    def keys(self):
        return self._data.keys()
    def model_dump(self):
        return self._data
    def __repr__(self):
        return repr(self._data)


class LLMGateway:
    """统一LLM Gateway — 像 Claude Code 一样简单配置即可接入

    config = {
        "api_key": "sk-...",
        "base_url": "https://api.anthropic.com",  # 可选，默认自动推断
        "model": "claude-sonnet-4-20250514",
    }
    gateway = LLMGateway(config)
    response = await gateway.chat(request)
    """

    def __init__(
        self,
        api_key: str,
        model: str = "claude-sonnet-4-20250514",
        base_url: Optional[str] = None,
        semantic_cache: Optional[SemanticCache] = None,
    ):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url  # 用户必须配置
        self.cache = semantic_cache or SemanticCache()
        self._json_repair = StreamJSONRepair()
        self._adapter_cache: dict[str, ProtocolAdapter] = {}

        # 统计
        self.total_api_calls = 0
        self.total_cache_hits = 0
        self.repair_attempts = 0
        self.repair_successes = 0
        self.repair_exhausted_count = 0

    @classmethod
    def from_config(cls, config: dict) -> "LLMGateway":
        """从配置字典创建（兼容 Claude Code 风格）"""
        return cls(
            api_key=config["api_key"],
            model=config.get("model", "claude-sonnet-4-20250514"),
            base_url=config.get("base_url"),
        )

    # ========================================================================
    # 公共API
    # ========================================================================

    async def chat(
        self,
        request: LLMRequest,
        enable_cache: bool = True,
    ) -> LLMResponse:
        if enable_cache:
            cache_key = cache_key_from_request(request)
            cached = await self.cache.get(cache_key)
            if cached is not None:
                self.total_cache_hits += 1
                return cached

        request.model = self.model
        provider = detect_provider(self.model)
        adapter = self._get_adapter(self.model)
        provider_request = adapter.to_provider_request(request)
        provider_response = await self._execute_request(provider_request, provider)
        response = adapter.from_provider_response(provider_response, request)

        self.total_api_calls += 1

        if enable_cache:
            await self.cache.set(cache_key_from_request(request), response)

        return response

    async def chat_stream(
        self,
        request: LLMRequest,
        on_text: Optional[Callable[[str], None]] = None,
        on_tool_call: Optional[Callable[[ToolCall], None]] = None,
    ) -> LLMResponse:
        request.model = self.model
        adapter = self._get_adapter(self.model)

        accumulated_text = ""
        accumulated_tool_input: dict[str, str] = {}
        tool_defs: dict[str, dict] = {}
        final_tool_calls: list[ToolCall] = []
        stop_reason = "end_turn"
        input_tokens = 0
        output_tokens = 0

        async for chunk in self._stream_raw(request, adapter):
            parsed = adapter.from_provider_stream_chunk(chunk)
            if parsed is None:
                continue

            if parsed["type"] == "text":
                accumulated_text += parsed["text"]
                if on_text:
                    on_text(parsed["text"])

            elif parsed["type"] == "tool_start":
                tool_defs[parsed["id"]] = {"name": parsed["name"], "id": parsed["id"]}
                accumulated_tool_input[parsed["id"]] = ""

            elif parsed["type"] == "tool_input_json":
                tid = list(tool_defs.keys())[-1] if tool_defs else "unknown"
                accumulated_tool_input[tid] += parsed.get("partial_json", "")

            elif parsed["type"] == "tool_delta":
                idx = parsed.get("index", 0)
                tid = parsed.get("id", f"call_{idx}")
                name = parsed.get("name", "")
                if name:
                    tool_defs[tid] = {"name": name, "id": tid}
                if tid not in accumulated_tool_input:
                    accumulated_tool_input[tid] = ""
                accumulated_tool_input[tid] += parsed.get("arguments", "")

            elif parsed["type"] == "message_delta":
                input_tokens = parsed.get("input_tokens", 0)
                output_tokens = parsed.get("output_tokens", 0)
                stop_reason = parsed.get("stop_reason", "end_turn")

        for tid, raw_json in accumulated_tool_input.items():
            if tid in tool_defs and raw_json.strip():
                try:
                    repaired = self._json_repair.repair(raw_json)
                    args = json.loads(repaired)
                except (json.JSONDecodeError, ValueError):
                    args = await self._repair_tool_call(
                        tool_defs[tid]["name"], raw_json, request.tools,
                    )
                tc = ToolCall(id=tid, name=tool_defs[tid]["name"], arguments=args)
                final_tool_calls.append(tc)
                if on_tool_call:
                    on_tool_call(tc)

        self.total_api_calls += 1

        return LLMResponse(
            model=self.model,
            content=accumulated_text,
            tool_calls=final_tool_calls,
            stop_reason=stop_reason,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )

    # ========================================================================
    # HTTP 请求 — 支持自定义 base_url
    # ========================================================================

    def _get_client_kwargs(self, provider: Provider) -> dict:
        """构建客户端参数，支持自定义 base_url"""
        kwargs = {"api_key": self.api_key}
        if self.base_url:
            kwargs["base_url"] = self.base_url
        return kwargs

    async def _execute_request(self, provider_request: dict, provider: Provider) -> Any:
        kwargs = self._get_client_kwargs(provider)

        if provider == Provider.ANTHROPIC:
            import anthropic
            client = anthropic.AsyncAnthropic(**kwargs)
            return await client.messages.create(**provider_request)
        else:
            # OpenAI 兼容：httpx 直连，保留所有字段（包括 reasoning_content）
            import httpx
            url = self.base_url.rstrip("/") + "/chat/completions"
            headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
            async with httpx.AsyncClient(timeout=300) as c:
                r = await c.post(url, json=provider_request, headers=headers)
                r.raise_for_status()
                return _DictObj(r.json())

    async def _stream_raw(self, request: LLMRequest, adapter: ProtocolAdapter) -> Any:
        provider = adapter.get_provider()
        provider_request = adapter.to_provider_request(request)
        provider_request["stream"] = True
        kwargs = self._get_client_kwargs(provider)

        if provider == Provider.ANTHROPIC:
            import anthropic
            client = anthropic.AsyncAnthropic(**kwargs)
            async with client.messages.stream(**provider_request) as stream:
                async for chunk in stream:
                    yield chunk
        else:
            # OpenAI 兼容 SSE 流式
            import httpx
            url = self.base_url.rstrip("/") + "/chat/completions"
            headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
            async with httpx.AsyncClient(timeout=300) as c:
                async with c.stream("POST", url, json=provider_request, headers=headers) as r:
                    r.raise_for_status()
                    async for line in r.aiter_lines():
                        if line.startswith("data: ") and line[6:].strip() != "[DONE]":
                            try:
                                yield _DictObj(json.loads(line[6:]))
                            except json.JSONDecodeError:
                                pass

    # ========================================================================
    # 工具调用修复
    # ========================================================================

    async def _repair_tool_call(
        self, tool_name: str, broken_json: str, tool_definitions: list[ToolDefinition],
    ) -> dict[str, Any]:
        target_tool = None
        for td in tool_definitions:
            if td.name == tool_name:
                target_tool = td
                break

        for _ in range(REPAIR_MAX_RETRIES):
            self.repair_attempts += 1
            try:
                repaired = self._json_repair.repair(broken_json)
                result = json.loads(repaired)
                if target_tool and self._validate_schema(result, target_tool.parameters):
                    self.repair_successes += 1
                    return result
            except Exception:
                pass

            schema_summary = self._generate_schema_summary(target_tool)
            repair_prompt = REPAIR_PROMPT_TEMPLATE.format(
                tool_name=tool_name,
                broken_json=broken_json[:500],
                schema_summary=schema_summary,
            )
            repair_request = LLMRequest(
                model=self.model,
                messages=[Message(role=Role.USER, content=repair_prompt)],
                max_tokens=REPAIR_PROMPT_MAX_TOKENS,
                temperature=0.0,
            )
            try:
                repair_response = await self.chat(repair_request, enable_cache=False)
                result = json.loads(repair_response.content.strip())
                self.repair_successes += 1
                return result
            except Exception:
                continue

        self.repair_exhausted_count += 1
        raise ToolCallRepairExhaustedError(
            tool_name=tool_name, broken_json=broken_json, attempts=REPAIR_MAX_RETRIES,
        )

    def _validate_schema(self, data: dict, schema: dict) -> bool:
        try:
            for field in schema.get("required", []):
                if field not in data:
                    return False
            return True
        except Exception:
            return False

    def _generate_schema_summary(self, tool_def: Optional[ToolDefinition]) -> str:
        if tool_def is None:
            return "No schema information available."
        params = tool_def.parameters.get("properties", {})
        required = tool_def.parameters.get("required", [])
        lines = [f"Tool: {tool_def.name}", f"Required: {', '.join(required)}"]
        for name, prop in params.items():
            req = " (required)" if name in required else ""
            lines.append(f"  - {name}: {prop.get('type', 'any')}{req}")
        return "\n".join(lines)

    def _get_adapter(self, model_id: str) -> ProtocolAdapter:
        if model_id not in self._adapter_cache:
            self._adapter_cache[model_id] = create_adapter(detect_provider(model_id))
        return self._adapter_cache[model_id]

    @property
    def cache_hit_rate(self) -> float:
        total = self.total_api_calls + self.total_cache_hits
        return self.total_cache_hits / max(1, total)
