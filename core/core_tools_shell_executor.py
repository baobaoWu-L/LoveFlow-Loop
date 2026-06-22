"""
LoveFlow Loop 2.0 — 沙箱Shell执行器
在安全沙箱中运行Shell命令，提供超时控制和输出截断。
"""

from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ShellResult:
    """Shell执行结果"""
    command: str
    stdout: str
    stderr: str
    exit_code: int
    duration_ms: float
    timed_out: bool = False
    was_blocked: bool = False
    block_reason: Optional[str] = None


class ShellExecutor:
    """沙箱Shell执行器

    职责：
    - 在沙箱中执行命令
    - 超时控制
    - 输出截断（避免上下文爆炸）
    - 危险命令检测
    """

    def __init__(
        self,
        timeout_seconds: int = 300,
        output_truncate_chars: int = 10000,
        blocked_patterns: Optional[list[str]] = None,
    ):
        self.timeout_seconds = timeout_seconds
        self.output_truncate_chars = output_truncate_chars
        self.blocked_patterns = blocked_patterns or self._default_blocked_patterns()

    @staticmethod
    def _default_blocked_patterns() -> list[str]:
        return [
            r"rm\s+-rf\s+/",
            r"mkfs\.",
            r"dd\s+if=.*of=/dev/",
            r">\s*/dev/sd",
            r"chmod\s+777\s+/",
            r"chown\s+-R\s+.*\s+/",
            r"reboot",
            r"shutdown",
            r"init\s+[0-6]",
            r"systemctl\s+(stop|disable|mask)",
            r"iptables\s+-F",
            r"ufw\s+disable",
        ]

    def _check_blocked(self, command: str) -> Optional[str]:
        """检查命令是否被拦截"""
        for pattern in self.blocked_patterns:
            if re.search(pattern, command, re.IGNORECASE):
                return f"Command blocked by pattern: {pattern}"
        return None

    async def execute(self, command: str, cwd: Optional[str] = None) -> ShellResult:
        """在沙箱中执行Shell命令"""
        # 安全检查
        block_reason = self._check_blocked(command)
        if block_reason:
            return ShellResult(
                command=command,
                stdout="",
                stderr=f"[BLOCKED] {block_reason}",
                exit_code=-1,
                duration_ms=0,
                was_blocked=True,
                block_reason=block_reason,
            )

        start = time.monotonic()

        try:
            process = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=cwd,
            )

            try:
                stdout_bytes, stderr_bytes = await asyncio.wait_for(
                    process.communicate(),
                    timeout=self.timeout_seconds,
                )
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
                duration = (time.monotonic() - start) * 1000
                return ShellResult(
                    command=command,
                    stdout="",
                    stderr="Command timed out",
                    exit_code=-1,
                    duration_ms=duration,
                    timed_out=True,
                )

            duration = (time.monotonic() - start) * 1000

            stdout = stdout_bytes.decode("utf-8", errors="replace")
            stderr = stderr_bytes.decode("utf-8", errors="replace")

            # 输出截断
            if len(stdout) > self.output_truncate_chars:
                stdout = (
                    stdout[:self.output_truncate_chars]
                    + f"\n\n[... truncated {len(stdout) - self.output_truncate_chars} chars]"
                )
            if len(stderr) > self.output_truncate_chars:
                stderr = (
                    stderr[:self.output_truncate_chars]
                    + f"\n\n[... truncated {len(stderr) - self.output_truncate_chars} chars]"
                )

            return ShellResult(
                command=command,
                stdout=stdout,
                stderr=stderr,
                exit_code=process.returncode or 0,
                duration_ms=duration,
            )

        except Exception as e:
            duration = (time.monotonic() - start) * 1000
            return ShellResult(
                command=command,
                stdout="",
                stderr=str(e),
                exit_code=-1,
                duration_ms=duration,
            )
