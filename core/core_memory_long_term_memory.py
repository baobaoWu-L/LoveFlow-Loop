"""
LoveFlow Loop 2.0 — 长期记忆 (P6 增强版)
项目规范、历史Bug模式、测试用例模板。
支持关键词排名检索 + JSONL 导出/导入 + LRU 淘汰。
"""

from __future__ import annotations

import json
import re
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional


@dataclass
class MemoryEntry:
    id: str
    category: str   # bug_pattern | project_convention | test_template | lesson_learned | doc_reference
    content: str
    keywords: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)
    access_count: int = 0
    last_accessed: float = 0.0
    relevance_score: float = 0.0


class LongTermMemory:
    """长期记忆管理器 — P6 增强版

    支持:
    - 多关键词排名检索（TF-IDF 风格）
    - LRU 淘汰（max 1000 条）
    - JSONL 导出/导入
    - 分类过滤
    """

    MAX_ENTRIES = 1000

    def __init__(self, user_id: str, project_id: str, storage_dir: Optional[str | Path] = None):
        self.user_id = user_id
        self.project_id = project_id
        self.collection_name = f"lf_{user_id}_{project_id}_mem"

        if storage_dir:
            self._storage_dir = Path(storage_dir)
        else:
            self._storage_dir = Path(f".loveflow/memory/{self.collection_name}")
        self._storage_dir.mkdir(parents=True, exist_ok=True)

        self._entries: OrderedDict[str, MemoryEntry] = OrderedDict()
        self._index_path = self._storage_dir / "index.jsonl"
        self._load()

    # ========================================================================

    def add(
        self,
        category: str,
        content: str,
        keywords: Optional[list[str]] = None,
        metadata: Optional[dict] = None,
        entry_id: Optional[str] = None,
    ) -> str:
        """添加记忆，自动提取关键词"""
        import hashlib
        eid = entry_id or hashlib.sha256(
            f"{category}:{content[:100]}:{time.time()}".encode()
        ).hexdigest()[:16]

        # 自动提取关键词
        if keywords is None:
            keywords = self._extract_keywords(content)

        entry = MemoryEntry(
            id=eid, category=category, content=content,
            keywords=keywords, metadata=metadata or {},
        )

        # LRU 淘汰
        if len(self._entries) >= self.MAX_ENTRIES:
            self._entries.popitem(last=False)

        self._entries[eid] = entry
        self._append_to_index(entry)
        return eid

    def query(
        self,
        category: Optional[str] = None,
        keyword: Optional[str] = None,
        keywords: Optional[list[str]] = None,
        limit: int = 10,
    ) -> list[MemoryEntry]:
        """多关键词排名检索

        评分:
        - 类别匹配: +0.1
        - 每个关键词命中（标题/内容）: +0.3
        - 关键词在标题中: +0.2
        - 历史访问次数加成: min(0.3, access_count * 0.05)
        """
        query_keywords = keywords or []
        if keyword:
            query_keywords.append(keyword)

        results = []
        for entry in self._entries.values():
            if category and entry.category != category:
                continue

            score = 0.0

            # 类别匹配
            if category and entry.category == category:
                score += 0.1

            # 关键词匹配
            content_lower = entry.content.lower()
            for kw in query_keywords:
                kw_lower = kw.lower()
                if kw_lower in content_lower:
                    score += 0.3
                # 精确词边界匹配额外加分
                if re.search(rf'\b{re.escape(kw_lower)}\b', content_lower):
                    score += 0.2

            # 如果没有查询关键词，所有条目参与排序
            if not query_keywords:
                score = float(entry.access_count * 0.05)

            if query_keywords and score == 0:
                continue  # 有关键词但完全没命中，跳过

            entry.relevance_score = min(1.0, score)
            results.append(entry)

        # 排序：相关性 + 新鲜度 + 访问次数
        results.sort(key=lambda e: (
            e.relevance_score,
            e.access_count,
            e.timestamp,
        ), reverse=True)

        # 记录访问
        for entry in results[:limit]:
            entry.access_count += 1
            entry.last_accessed = time.time()

        return results[:limit]

    def get_bug_patterns(self, error_message: str) -> list[MemoryEntry]:
        """检索相关历史 Bug 模式——从错误信息提取关键词"""
        kws = self._extract_keywords(error_message)
        return self.query(category="bug_pattern", keywords=kws, limit=5)

    def get_conventions(self) -> list[MemoryEntry]:
        return self.query(category="project_convention", limit=20)

    def get_lessons(self, context: str = "") -> list[MemoryEntry]:
        kws = self._extract_keywords(context) if context else []
        return self.query(category="lesson_learned", keywords=kws, limit=5)

    def search(self, text: str, limit: int = 10) -> list[MemoryEntry]:
        """全量搜索"""
        kws = self._extract_keywords(text)
        return self.query(keywords=kws, limit=limit)

    # ========================================================================

    def _extract_keywords(self, text: str) -> list[str]:
        """从文本提取关键词（简单版）"""
        # 去掉标点，分词，取长度 > 2 的非停用词
        stopwords = {
            "the", "a", "an", "is", "are", "was", "were", "be", "been",
            "has", "have", "had", "do", "does", "did", "will", "would",
            "can", "could", "may", "might", "shall", "should", "to", "of",
            "in", "for", "on", "with", "at", "by", "from", "as", "into",
            "this", "that", "it", "its", "and", "or", "not", "but", "if",
            "then", "else", "when", "where", "which", "who", "how", "all",
            "each", "both", "few", "more", "most", "other", "some", "such",
            "no", "only", "own", "same", "so", "than", "too", "very",
        }
        words = re.findall(r'[a-zA-Z_]\w{2,}|\w{2,}', text.lower())
        keywords = []
        for w in words:
            if w not in stopwords and len(w) > 2:
                keywords.append(w)
        # 去重，取前 10 个
        seen = set()
        unique = []
        for w in keywords:
            if w not in seen:
                seen.add(w)
                unique.append(w)
        return unique[:10]

    # ========================================================================
    # 持久化
    # ========================================================================

    def export_jsonl(self, output_path: Optional[str | Path] = None) -> Path:
        path = Path(output_path) if output_path else self._storage_dir / "export.jsonl"
        with open(path, "w", encoding="utf-8") as f:
            for entry in self._entries.values():
                f.write(json.dumps({
                    "id": entry.id,
                    "category": entry.category,
                    "content": entry.content,
                    "keywords": entry.keywords,
                    "metadata": entry.metadata,
                    "timestamp": entry.timestamp,
                    "access_count": entry.access_count,
                }, ensure_ascii=False) + "\n")
        return path

    def import_jsonl(self, input_path: str | Path):
        with open(input_path, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                data = json.loads(line)
                self.add(
                    category=data["category"],
                    content=data["content"],
                    keywords=data.get("keywords"),
                    metadata=data.get("metadata", {}),
                    entry_id=data.get("id"),
                )

    def _load(self):
        if self._index_path.exists():
            try:
                with open(self._index_path, "r", encoding="utf-8") as f:
                    for line in f:
                        if not line.strip():
                            continue
                        data = json.loads(line)
                        entry = MemoryEntry(
                            id=data["id"],
                            category=data["category"],
                            content=data["content"],
                            keywords=data.get("keywords", []),
                            metadata=data.get("metadata", {}),
                            timestamp=data.get("timestamp", 0),
                            access_count=data.get("access_count", 0),
                        )
                        self._entries[entry.id] = entry
            except Exception:
                pass

    def _append_to_index(self, entry: MemoryEntry):
        with open(self._index_path, "a", encoding="utf-8") as f:
            f.write(json.dumps({
                "id": entry.id,
                "category": entry.category,
                "content": entry.content[:200],
                "keywords": entry.keywords,
                "metadata": entry.metadata,
                "timestamp": entry.timestamp,
                "access_count": entry.access_count,
            }, ensure_ascii=False) + "\n")

    @property
    def size(self) -> int:
        return len(self._entries)
