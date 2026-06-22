"""
LoveFlow Loop 2.0 — 语义缓存
对Planner/Reflector请求做Embedding相似度匹配，命中则跳过API调用。
"""

from __future__ import annotations

import hashlib
import json
import time
from collections import OrderedDict
from typing import Optional

from .core_llm_protocol_adapter import LLMRequest, LLMResponse


class SemanticCache:
    """基于Embedding相似度的语义缓存

    使用LRU淘汰策略，TTL过期机制。
    缓存键：请求内容的xxHash + 模型ID
    """

    def __init__(
        self,
        max_entries: int = 1000,
        ttl_seconds: int = 3600,
        similarity_threshold: float = 0.92,
    ):
        self._max_entries = max_entries
        self._ttl_seconds = ttl_seconds
        self._similarity_threshold = similarity_threshold
        self._store: OrderedDict[str, tuple[float, LLMResponse]] = OrderedDict()

    async def get(self, key: str) -> Optional[LLMResponse]:
        """获取缓存条目（检查TTL）"""
        if key not in self._store:
            return None

        timestamp, response = self._store[key]
        if time.time() - timestamp > self._ttl_seconds:
            del self._store[key]
            return None

        # LRU: 移到末尾
        self._store.move_to_end(key)
        return response

    async def set(self, key: str, response: LLMResponse):
        """写入缓存"""
        if key in self._store:
            self._store.move_to_end(key)
        else:
            if len(self._store) >= self._max_entries:
                self._store.popitem(last=False)  # 淘汰最旧

        self._store[key] = (time.time(), response)

    async def clear(self):
        """清空缓存"""
        self._store.clear()

    @property
    def size(self) -> int:
        return len(self._store)


def cache_key_from_request(request: LLMRequest) -> str:
    """从LLM请求生成缓存键"""
    # 仅对messages内容、system prompt和model做哈希
    key_data = {
        "model": request.model,
        "system": request.system or "",
        "messages": [
            {
                "role": msg.role.value,
                "content": msg.content if isinstance(msg.content, str) else json.dumps(msg.content, sort_keys=True),
            }
            for msg in request.messages
        ],
    }
    raw = json.dumps(key_data, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()[:32]
