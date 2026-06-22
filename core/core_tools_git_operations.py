"""
LoveFlow Loop 2.0 — Git操作工具
提供Git状态查询、提交、分支管理等操作。
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class GitStatus:
    """Git仓库状态"""
    branch: str
    is_clean: bool
    modified_files: list[str]
    staged_files: list[str]
    untracked_files: list[str]
    ahead_count: int = 0
    behind_count: int = 0
    last_commit_hash: Optional[str] = None
    last_commit_message: Optional[str] = None


class GitOperations:
    """Git操作封装"""

    def __init__(self, project_root: str | Path):
        self.project_root = Path(project_root)

    async def _run_git(self, *args: str) -> tuple[int, str, str]:
        """执行Git命令"""
        cmd = ["git", "-C", str(self.project_root)] + list(args)
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await process.communicate()
        return (
            process.returncode or 0,
            stdout.decode("utf-8", errors="replace").strip(),
            stderr.decode("utf-8", errors="replace").strip(),
        )

    async def get_status(self) -> GitStatus:
        """获取仓库状态"""
        rc, branch, _ = await self._run_git("rev-parse", "--abbrev-ref", "HEAD")
        if rc != 0:
            return GitStatus(
                branch="N/A",
                is_clean=True,
                modified_files=[],
                staged_files=[],
                untracked_files=[],
            )

        _, status_output, _ = await self._run_git("status", "--porcelain")
        modified = []
        staged = []
        untracked = []

        for line in status_output.split("\n"):
            if not line.strip():
                continue
            status = line[:2]
            filename = line[3:].strip()
            if status.strip() == "??":
                untracked.append(filename)
            elif status[0] in ("M", "A", "D", "R", "C"):
                staged.append(filename)
            if status[1] in ("M", "D"):
                modified.append(filename)

        _, last_hash, _ = await self._run_git("log", "-1", "--format=%H")
        _, last_msg, _ = await self._run_git("log", "-1", "--format=%s")

        _, ahead_str, _ = await self._run_git(
            "rev-list", "--count", "@{u}..HEAD"
        )
        _, behind_str, _ = await self._run_git(
            "rev-list", "--count", "HEAD..@{u}"
        )

        ahead = int(ahead_str) if ahead_str.isdigit() else 0
        behind = int(behind_str) if behind_str.isdigit() else 0

        return GitStatus(
            branch=branch,
            is_clean=not (modified or staged or untracked),
            modified_files=modified,
            staged_files=staged,
            untracked_files=untracked,
            ahead_count=ahead,
            behind_count=behind,
            last_commit_hash=last_hash if last_hash else None,
            last_commit_message=last_msg if last_msg else None,
        )

    async def commit(self, message: str, files: Optional[list[str]] = None) -> bool:
        """提交变更"""
        if files:
            await self._run_git("add", *files)
        else:
            await self._run_git("add", "-A")

        rc, _, stderr = await self._run_git("commit", "-m", message)
        return rc == 0

    async def create_branch(self, branch_name: str) -> bool:
        """创建新分支"""
        rc, _, _ = await self._run_git("checkout", "-b", branch_name)
        return rc == 0

    async def checkout(self, branch_name: str) -> bool:
        """切换分支"""
        rc, _, _ = await self._run_git("checkout", branch_name)
        return rc == 0

    async def get_diff(self, staged: bool = False) -> str:
        """获取diff"""
        args = ["diff"]
        if staged:
            args.append("--staged")
        _, output, _ = await self._run_git(*args)
        return output

    async def get_log(self, max_count: int = 20) -> str:
        """获取提交日志"""
        _, output, _ = await self._run_git(
            "log", f"-{max_count}", "--oneline", "--decorate"
        )
        return output

    async def is_git_repo(self) -> bool:
        """检查是否为Git仓库"""
        rc, _, _ = await self._run_git("rev-parse", "--git-dir")
        return rc == 0
