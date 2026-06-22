"""
LoveFlow Loop 2.0 — 代码Lint验证器
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from .core_tools_shell_executor import ShellExecutor


@dataclass
class LintResult:
    success: bool
    error_count: int = 0
    warning_count: int = 0
    issues: list[dict] = field(default_factory=list)
    raw_output: str = ""


class LintValidator:
    """代码质量检查"""

    def __init__(self, shell: Optional[ShellExecutor] = None):
        self.shell = shell or ShellExecutor()

    async def lint_python(self, source_path: str) -> LintResult:
        """使用ruff检查Python代码"""
        result = await self.shell.execute(
            f"ruff check {source_path} --output-format=text",
        )
        return self._parse_lint_output(result, "ruff")

    async def lint_typescript(self, source_path: str) -> LintResult:
        """使用eslint检查TypeScript代码"""
        result = await self.shell.execute(
            f"npx eslint {source_path} --format=json",
        )
        return self._parse_eslint_output(result)

    def _parse_lint_output(self, result, tool: str) -> LintResult:
        if result.exit_code == 0 and not result.stdout.strip():
            return LintResult(success=True)

        issues = []
        for line in result.stdout.split("\n"):
            if ":" in line and not line.startswith(" "):
                parts = line.split(":", 3)
                if len(parts) >= 4:
                    issues.append({
                        "file": parts[0],
                        "line": parts[1],
                        "col": parts[2],
                        "message": parts[3].strip(),
                    })

        return LintResult(
            success=result.exit_code == 0,
            error_count=len(issues),
            issues=issues,
            raw_output=result.stdout,
        )

    def _parse_eslint_output(self, result) -> LintResult:
        import json as _json
        try:
            data = _json.loads(result.stdout)
            issues = []
            error_count = 0
            warning_count = 0
            for item in data:
                for msg in item.get("messages", []):
                    severity = msg.get("severity", 0)
                    if severity >= 2:
                        error_count += 1
                    else:
                        warning_count += 1
                    issues.append({
                        "file": item.get("filePath", ""),
                        "line": msg.get("line", 0),
                        "col": msg.get("column", 0),
                        "rule": msg.get("ruleId", ""),
                        "message": msg.get("message", ""),
                    })
            return LintResult(
                success=error_count == 0,
                error_count=error_count,
                warning_count=warning_count,
                issues=issues,
                raw_output=result.stdout,
            )
        except Exception:
            return LintResult(success=False, raw_output=result.stdout)
