"""
LoveFlow Loop 2.0 — 联网搜索工具
支持Tavily和Brave Search API。
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class SearchResult:
    """搜索结果"""
    title: str
    url: str
    snippet: str
    score: float = 0.0


class OnlineSearchClient:
    """联网搜索客户端

    支持Tavily API和Brave Search API。
    自动选择可用的搜索提供商。
    """

    def __init__(
        self,
        tavily_api_key: Optional[str] = None,
        brave_api_key: Optional[str] = None,
    ):
        self.tavily_key = tavily_api_key or os.getenv("TAVILY_API_KEY")
        self.brave_key = brave_api_key or os.getenv("BRAVE_SEARCH_API_KEY")

    async def search(
        self,
        query: str,
        max_results: int = 5,
        provider: str = "auto",
    ) -> list[SearchResult]:
        """执行搜索"""
        if provider == "auto":
            if self.tavily_key:
                return await self._search_tavily(query, max_results)
            elif self.brave_key:
                return await self._search_brave(query, max_results)
            else:
                return []
        elif provider == "tavily" and self.tavily_key:
            return await self._search_tavily(query, max_results)
        elif provider == "brave" and self.brave_key:
            return await self._search_brave(query, max_results)
        return []

    async def _search_tavily(self, query: str, max_results: int) -> list[SearchResult]:
        """使用Tavily搜索"""
        try:
            from tavily import TavilyClient
            client = TavilyClient(api_key=self.tavily_key)
            response = client.search(
                query=query,
                max_results=max_results,
                search_depth="basic",
            )
            return [
                SearchResult(
                    title=r.get("title", ""),
                    url=r.get("url", ""),
                    snippet=r.get("content", ""),
                    score=r.get("score", 0.0),
                )
                for r in response.get("results", [])
            ]
        except Exception:
            return []

    async def _search_brave(self, query: str, max_results: int) -> list[SearchResult]:
        """使用Brave搜索"""
        import httpx
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    "https://api.search.brave.com/res/v1/web/search",
                    params={"q": query, "count": max_results},
                    headers={
                        "Accept": "application/json",
                        "Accept-Encoding": "gzip",
                        "X-Subscription-Token": self.brave_key,
                    },
                    timeout=15,
                )
                data = response.json()
                return [
                    SearchResult(
                        title=r.get("title", ""),
                        url=r.get("url", ""),
                        snippet=r.get("description", ""),
                    )
                    for r in data.get("web", {}).get("results", [])
                ]
        except Exception:
            return []

    @property
    def is_available(self) -> bool:
        """是否有可用的搜索提供商"""
        return bool(self.tavily_key) or bool(self.brave_key)
