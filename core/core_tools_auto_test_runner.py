"""
LoveFlow Loop 2.0 — 自动化测试执行器
P0支持 Python (pytest) + TypeScript (jest/vitest)。
自动发现测试、执行、收集覆盖率和失败详情。
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from .core_tools_shell_executor import ShellExecutor, ShellResult


@dataclass
class TestCase:
    """单个测试用例"""
    name: str
    status: str  # "passed" | "failed" | "skipped" | "error"
    duration_ms: float = 0.0
    error_message: Optional[str] = None
    error_type: Optional[str] = None


@dataclass
class TestSuiteResult:
    """测试套件执行结果"""
    language: str
    test_runner: str
    total_tests: int = 0
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    errors: int = 0
    duration_ms: float = 0.0
    pass_rate: float = 0.0
    coverage_percentage: Optional[float] = None
    failed_tests: list[TestCase] = field(default_factory=list)
    raw_output: str = ""
    success: bool = False


class AutoTestRunner:
    """自动化测试执行器

    支持 Python (pytest) 和 TypeScript (jest/vitest)。
    """

    def __init__(
        self,
        project_root: str | Path,
        shell: Optional[ShellExecutor] = None,
    ):
        self.project_root = Path(project_root)
        self.shell = shell or ShellExecutor()

    async def run_python_tests(
        self,
        test_path: Optional[str] = None,
        source_path: Optional[str] = None,
        with_coverage: bool = True,
    ) -> TestSuiteResult:
        """运行Python测试（pytest）"""
        start = time.monotonic()

        # 构建pytest命令
        cmd_parts = ["python", "-m", "pytest"]

        if test_path:
            cmd_parts.append(str(test_path))
        else:
            cmd_parts.append(str(self.project_root))

        cmd_parts.extend(["-v", "--tb=short", "--timeout=120"])

        if with_coverage and source_path:
            cmd_parts.extend([
                f"--cov={source_path}",
                "--cov-report=json",
                "--cov-report=term",
            ])

        result = await self.shell.execute(
            " ".join(cmd_parts),
            cwd=str(self.project_root),
        )

        duration = (time.monotonic() - start) * 1000
        return self._parse_pytest_output(result, duration)

    async def run_typescript_tests(
        self,
        test_path: Optional[str] = None,
        with_coverage: bool = True,
    ) -> TestSuiteResult:
        """运行TypeScript测试（jest）"""
        start = time.monotonic()

        cmd_parts = ["npx", "jest"]

        if test_path:
            cmd_parts.append(str(test_path))

        cmd_parts.append("--verbose")
        cmd_parts.append("--forceExit")

        if with_coverage:
            cmd_parts.extend(["--coverage", "--coverageReporters=json", "--coverageReporters=text"])

        result = await self.shell.execute(
            " ".join(cmd_parts),
            cwd=str(self.project_root),
        )

        duration = (time.monotonic() - start) * 1000
        return self._parse_jest_output(result, duration)

    async def run_tests(
        self,
        language: str,
        test_path: Optional[str] = None,
        source_path: Optional[str] = None,
        with_coverage: bool = True,
    ) -> TestSuiteResult:
        """根据语言自动选择测试运行器"""
        if language == "python":
            return await self.run_python_tests(test_path, source_path, with_coverage)
        elif language in ("typescript", "javascript"):
            return await self.run_typescript_tests(test_path, with_coverage)
        elif language == "go":
            return await self.run_go_tests(test_path, with_coverage)
        elif language == "rust":
            return await self.run_rust_tests(test_path, with_coverage)
        else:
            return TestSuiteResult(
                language=language,
                test_runner="unknown",
                success=False,
                raw_output=f"Unsupported language: {language}",
            )

    # ========================================================================
    # P6 扩展: Go / Rust
    # ========================================================================

    async def run_go_tests(
        self,
        test_path: Optional[str] = None,
        with_coverage: bool = True,
    ) -> TestSuiteResult:
        """运行 Go 测试"""
        start = time.monotonic()
        cmd_parts = ["go", "test"]
        if test_path:
            cmd_parts.append(test_path)
        else:
            cmd_parts.append("./...")
        cmd_parts.extend(["-v", "-timeout", "120s"])
        if with_coverage:
            cmd_parts.extend(["-coverprofile=coverage.out"])

        result = await self.shell.execute(" ".join(cmd_parts), cwd=str(self.project_root))
        duration = (time.monotonic() - start) * 1000
        return self._parse_go_output(result, duration)

    async def run_rust_tests(
        self,
        test_path: Optional[str] = None,
        with_coverage: bool = True,
    ) -> TestSuiteResult:
        """运行 Rust 测试"""
        start = time.monotonic()
        cmd_parts = ["cargo", "test"]
        if test_path:
            cmd_parts.append(test_path)
        cmd_parts.extend(["--", "--test-threads=1"])

        result = await self.shell.execute(" ".join(cmd_parts), cwd=str(self.project_root))
        duration = (time.monotonic() - start) * 1000
        return self._parse_rust_output(result, duration)

    def _parse_go_output(self, result, duration_ms: float) -> TestSuiteResult:
        """解析 go test 输出"""
        suite = TestSuiteResult(
            language="go", test_runner="go test",
            duration_ms=duration_ms, raw_output=result.stdout + "\n" + result.stderr,
            success=result.exit_code == 0,
        )
        # ok / FAIL patterns
        for line in result.stdout.split("\n"):
            m = re.match(r'(ok|FAIL)\s+(\S+)\s+[\d.]+s', line)
            if m:
                if m.group(1) == "ok":
                    suite.passed += 1
                else:
                    suite.failed += 1
                suite.total_tests += 1

        if result.exit_code == 0 and suite.total_tests == 0:
            suite.total_tests = 1
            suite.passed = 1

        suite.pass_rate = suite.passed / max(1, suite.total_tests)
        return suite

    def _parse_rust_output(self, result, duration_ms: float) -> TestSuiteResult:
        """解析 cargo test 输出"""
        suite = TestSuiteResult(
            language="rust", test_runner="cargo test",
            duration_ms=duration_ms, raw_output=result.stdout + "\n" + result.stderr,
            success=result.exit_code == 0,
        )
        # test result: ok. 5 passed; 0 failed
        m = re.search(r'test result:\s*(ok|FAILED)', result.stdout)
        if m:
            passed_m = re.search(r'(\d+)\s+passed', result.stdout)
            failed_m = re.search(r'(\d+)\s+failed', result.stdout)
            if passed_m:
                suite.passed = int(passed_m.group(1))
            if failed_m:
                suite.failed = int(failed_m.group(1))
            suite.total_tests = suite.passed + suite.failed

        if result.exit_code == 0 and suite.total_tests == 0:
            suite.total_tests = 1
            suite.passed = 1

        suite.pass_rate = suite.passed / max(1, suite.total_tests)
        return suite

    def _parse_pytest_output(
        self, result: ShellResult, duration_ms: float
    ) -> TestSuiteResult:
        """解析pytest输出"""
        suite = TestSuiteResult(
            language="python",
            test_runner="pytest",
            duration_ms=duration_ms,
            raw_output=result.stdout + "\n" + result.stderr,
            success=result.exit_code == 0,
        )

        # 解析测试统计
        # 格式: "X passed, Y failed, Z skipped in As"
        stats_match = re.search(
            r"(\d+)\s+passed.*?(\d+)\s+failed.*?(\d+)\s+skipped",
            result.stdout,
        )
        if stats_match:
            suite.passed = int(stats_match.group(1))
            suite.failed = int(stats_match.group(2))
            suite.skipped = int(stats_match.group(3))
        else:
            # 尝试简短格式
            short_match = re.search(
                r"(\d+)\s+passed", result.stdout
            )
            if short_match:
                suite.passed = int(short_match.group(1))
            failed_match = re.search(r"(\d+)\s+failed", result.stdout)
            if failed_match:
                suite.failed = int(failed_match.group(1))

        suite.total_tests = suite.passed + suite.failed + suite.skipped
        suite.pass_rate = (
            suite.passed / max(1, suite.total_tests) if suite.total_tests > 0 else 0.0
        )

        # 解析失败测试详情
        fail_sections = re.split(r"FAILED\s+", result.stdout)
        for section in fail_sections[1:]:
            lines = section.strip().split("\n")
            if lines:
                test_name = lines[0].strip()
                error_msg = "\n".join(lines[2:6]) if len(lines) > 2 else ""
                suite.failed_tests.append(TestCase(
                    name=test_name,
                    status="failed",
                    error_message=error_msg[:500],
                ))

        # 解析覆盖率
        cov_match = re.search(r"TOTAL.*?(\d+)%", result.stdout)
        if cov_match:
            suite.coverage_percentage = float(cov_match.group(1))

        return suite

    def _parse_jest_output(
        self, result: ShellResult, duration_ms: float
    ) -> TestSuiteResult:
        """解析jest输出"""
        suite = TestSuiteResult(
            language="typescript",
            test_runner="jest",
            duration_ms=duration_ms,
            raw_output=result.stdout + "\n" + result.stderr,
            success=result.exit_code == 0,
        )

        # 解析Tests统计行
        # Tests: X passed, Y failed, Z total
        stats_match = re.search(
            r"Tests:\s*(\d+)\s+passed.*?(\d+)\s+failed.*?(\d+)\s+total",
            result.stdout,
        )
        if stats_match:
            suite.passed = int(stats_match.group(1))
            suite.failed = int(stats_match.group(2))
            suite.total_tests = int(stats_match.group(3))
        else:
            # 备选解析
            pass_match = re.search(r"(\d+)\s+passing", result.stdout)
            fail_match = re.search(r"(\d+)\s+failing", result.stdout)
            if pass_match:
                suite.passed = int(pass_match.group(1))
            if fail_match:
                suite.failed = int(fail_match.group(1))
            suite.total_tests = suite.passed + suite.failed

        suite.skipped = max(0, suite.total_tests - suite.passed - suite.failed)
        suite.pass_rate = (
            suite.passed / max(1, suite.total_tests) if suite.total_tests > 0 else 0.0
        )

        # 解析失败详情
        fail_blocks = re.split(r"●\s+", result.stdout)
        for block in fail_blocks[1:]:
            lines = block.strip().split("\n")
            if lines:
                test_name = lines[0].strip()
                suite.failed_tests.append(TestCase(
                    name=test_name,
                    status="failed",
                    error_message=block[:500],
                ))

        # 解析覆盖率
        cov_match = re.search(
            r"All files.*?(\d+\.?\d*)\s*\|\s*(\d+\.?\d*)\s*\|\s*(\d+\.?\d*)\s*\|\s*(\d+\.?\d*)",
            result.stdout,
            re.DOTALL,
        )
        if cov_match:
            try:
                suite.coverage_percentage = float(cov_match.group(4))
            except (ValueError, IndexError):
                pass

        return suite
