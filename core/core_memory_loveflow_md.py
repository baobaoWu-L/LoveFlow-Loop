"""
LoveFlow Loop 2.0 — LoveFlow.md 持久记忆系统
每次启动自动读取，注入 Planner；Loop 结束时自动更新。
类似 Claude Code 的 CLAUDE.md，是 LoveFlow 自己的项目记忆。
"""

from __future__ import annotations

import os
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Optional


class LoveFlowMemory:
    """管理 .loveflow/LoveFlow.md 持久记忆文件

    文件结构:
    ---
    updated: 2026-06-22T15:30:00
    session_count: 5
    ---

    # Project Overview
    项目概述，自动生成

    # Conventions
    项目规范，从代码中学习

    # Session History
    历次 Loop 会话摘要

    # User Preferences
    用户偏好，从交互中学习
    """

    DEFAULT_PATH = ".loveflow/LoveFlow.md"

    def __init__(self, project_root: str | Path):
        self.project_root = Path(project_root)
        self.path = self.project_root / self.DEFAULT_PATH

    # ========================================================================
    # 读取
    # ========================================================================

    def read(self) -> str:
        """读取记忆文件，不存在返回空"""
        if not self.path.exists():
            return ""
        try:
            return self.path.read_text(encoding="utf-8")
        except Exception:
            return ""

    def read_sections(self) -> dict[str, str]:
        """按 # 标题分段读取"""
        content = self.read()
        if not content:
            return {}

        sections = {}
        current_key = "_header"
        current_lines = []

        for line in content.split("\n"):
            if line.startswith("# ") and not line.startswith("# ##"):
                if current_lines:
                    sections[current_key] = "\n".join(current_lines).strip()
                current_key = line.lstrip("# ").strip().lower().replace(" ", "_")
                current_lines = []
            else:
                current_lines.append(line)

        if current_lines:
            sections[current_key] = "\n".join(current_lines).strip()

        return sections

    def get_planner_context(self) -> str:
        """获取注入 Planner 的记忆上下文（精简版）"""
        content = self.read()
        if not content:
            return ""

        # 去除 frontmatter 和 Session History（太长的历史）
        lines = content.split("\n")
        result = []
        in_frontmatter = False
        in_history = False

        for line in lines:
            if line.strip() == "---":
                in_frontmatter = not in_frontmatter
                continue
            if in_frontmatter:
                continue
            if line.startswith("# Session History"):
                in_history = True
                result.append(line)
                result.append("(see below for recent sessions)")
                result.append("")
                continue
            if in_history and line.startswith("# "):
                in_history = False
            if in_history:
                continue
            result.append(line)

        # 限制长度，避免 Token 爆炸
        text = "\n".join(result)
        if len(text) > 3000:
            text = text[:3000] + "\n\n... (truncated)"

        return text

    # ========================================================================
    # 写入 / 更新
    # ========================================================================

    def initialize(self, project_name: str = "", language: str = ""):
        """首次初始化记忆文件"""
        if self.path.exists():
            return

        self.path.parent.mkdir(parents=True, exist_ok=True)

        name = project_name or self.project_root.name
        content = f"""---
created: {datetime.now().isoformat()}
session_count: 0
---

# Project Overview
- **Project**: {name}
- **Path**: {self.project_root}
- **Language**: {language or 'unknown'}
- **Created**: {datetime.now().strftime('%Y-%m-%d')}

# Conventions
(Learned automatically from code patterns over time)

# User Preferences
(Learned from user interactions)

# Session History
"""
        self.path.write_text(content, encoding="utf-8")

    def update_session(self, summary: str, files_changed: list[str], test_pass_rate: float):
        """Loop 结束后追加会话记录"""
        content = self.read()
        if not content:
            self.initialize()
            content = self.read()

        # 更新 frontmatter
        content = self._update_frontmatter(content)

        # 追加会话
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        files_str = ", ".join(files_changed[:10]) if files_changed else "none"
        entry = f"""
## {now}
- **Result**: {'✅ Pass' if test_pass_rate >= 0.8 else '⚠️ Issues'}
- **Files**: {files_str}
- **Summary**: {summary[:300]}
"""
        content = content.rstrip() + "\n" + entry + "\n"

        self.path.write_text(content, encoding="utf-8")

    def update_conventions(self, new_conventions: str):
        """更新项目规范（追加，不覆盖已有的不同内容）"""
        content = self.read()
        if not content:
            return

        if new_conventions.strip() in content:
            return  # 不重复

        # 在 Conventions 段落后追加
        marker = "# Conventions"
        if marker in content:
            parts = content.split(marker, 1)
            # 找到下一个 # 标题
            rest = parts[1]
            lines = rest.split("\n")
            insert_at = 0
            for i, line in enumerate(lines):
                if i > 0 and line.startswith("# ") and not line.startswith("## "):
                    insert_at = i
                    break
            else:
                insert_at = len(lines)

            lines.insert(insert_at, f"- {new_conventions.strip()}")
            content = parts[0] + marker + "\n".join(lines)
            self.path.write_text(content, encoding="utf-8")

    def update_preferences(self, preferences: str):
        """更新用户偏好"""
        content = self.read()
        if not content:
            return

        marker = "# User Preferences"
        if marker in content:
            parts = content.split(marker, 1)
            rest = parts[1]
            lines = rest.split("\n")
            insert_at = 0
            for i, line in enumerate(lines):
                if i > 0 and line.startswith("# "):
                    insert_at = i
                    break
            else:
                insert_at = len(lines)

            lines.insert(insert_at, f"- {preferences.strip()}")
            content = parts[0] + marker + "\n".join(lines)
            self.path.write_text(content, encoding="utf-8")

    def _update_frontmatter(self, content: str) -> str:
        """更新 frontmatter 中的 session_count"""
        m = re.search(r"session_count:\s*(\d+)", content)
        if m:
            count = int(m.group(1)) + 1
            content = content.replace(m.group(0), f"session_count: {count}")

        if "updated:" in content:
            content = re.sub(
                r"updated:.*",
                f"updated: {datetime.now().isoformat()}",
                content,
            )
        else:
            # 在 --- 之后插入
            content = content.replace("---\n", f"---\nupdated: {datetime.now().isoformat()}\n", 1)

        return content

    # ========================================================================
    # 查询
    # ========================================================================

    @property
    def exists(self) -> bool:
        return self.path.exists()

    @property
    def session_count(self) -> int:
        content = self.read()
        m = re.search(r"session_count:\s*(\d+)", content)
        return int(m.group(1)) if m else 0

    @property
    def last_updated(self) -> Optional[str]:
        content = self.read()
        m = re.search(r"updated:\s*([\dT:.\-]+)", content)
        return m.group(1) if m else None
