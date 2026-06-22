"""
LoveFlow Loop 2.0 — 测试框架配置
定义各语言支持的测试框架、命令、覆盖率工具等。
"""

from pydantic import BaseModel
from typing import Optional


class TestFrameworkConfig(BaseModel):
    """单个语言的测试框架配置"""

    language: str
    test_runner: str                    # pytest / jest / vitest / go test / cargo test
    test_command: str                   # 执行测试的命令模板
    test_discovery_pattern: str         # 测试文件发现glob
    coverage_tool: str                  # 覆盖率工具
    coverage_command: str               # 覆盖率收集命令
    lint_tool: Optional[str] = None     # Lint工具
    lint_command: Optional[str] = None
    formatter: Optional[str] = None     # 格式化工具
    formatter_command: Optional[str] = None
    build_tool: Optional[str] = None    # 构建工具
    build_command: Optional[str] = None


# ============================================================================
# P0 支持的语言
# ============================================================================

PYTHON_CONFIG = TestFrameworkConfig(
    language="python",
    test_runner="pytest",
    test_command="python -m pytest {test_path} -v --tb=short --timeout=120",
    test_discovery_pattern="**/test_*.py",
    coverage_tool="coverage.py",
    coverage_command="python -m pytest {test_path} --cov={source_path} --cov-report=json --cov-report=term",
    lint_tool="ruff",
    lint_command="ruff check {source_path}",
    formatter="black",
    formatter_command="black --check {source_path}",
)

TYPESCRIPT_CONFIG = TestFrameworkConfig(
    language="typescript",
    test_runner="jest",
    test_command="npx jest {test_path} --verbose --forceExit",
    test_discovery_pattern="**/*.test.{ts,tsx}",
    coverage_tool="jest --coverage",
    coverage_command="npx jest {test_path} --coverage --coverageReporters=json --coverageReporters=text",
    lint_tool="eslint",
    lint_command="npx eslint {source_path}",
    formatter="prettier",
    formatter_command="npx prettier --check {source_path}",
    build_tool="tsc",
    build_command="npx tsc --noEmit",
)

# ============================================================================
# P6 扩展语言（预留）
# ============================================================================

GO_CONFIG = TestFrameworkConfig(
    language="go",
    test_runner="go test",
    test_command="go test {test_path} -v -timeout 120s",
    test_discovery_pattern="**/*_test.go",
    coverage_tool="go test -cover",
    coverage_command="go test {test_path} -coverprofile=coverage.out",
    lint_tool="golangci-lint",
    lint_command="golangci-lint run {source_path}",
    formatter="gofmt",
    formatter_command="gofmt -l {source_path}",
    build_tool="go build",
    build_command="go build ./...",
)

RUST_CONFIG = TestFrameworkConfig(
    language="rust",
    test_runner="cargo test",
    test_command="cargo test --manifest-path {manifest_path} -- --test-threads=1",
    test_discovery_pattern="**/tests/**/*.rs",
    coverage_tool="cargo-llvm-cov",
    coverage_command="cargo llvm-cov --manifest-path {manifest_path} --json",
    lint_tool="clippy",
    lint_command="cargo clippy --manifest-path {manifest_path} -- -D warnings",
    formatter="rustfmt",
    formatter_command="cargo fmt --manifest-path {manifest_path} -- --check",
    build_tool="cargo build",
    build_command="cargo build --manifest-path {manifest_path}",
)

# ============================================================================
# 注册表
# ============================================================================

TEST_FRAMEWORK_REGISTRY: dict[str, TestFrameworkConfig] = {
    "python": PYTHON_CONFIG,
    "typescript": TYPESCRIPT_CONFIG,
    "go": GO_CONFIG,
    "rust": RUST_CONFIG,
}

# P0 活动框架
P0_FRAMEWORKS = ["python", "typescript"]


def get_test_framework(language: str) -> Optional[TestFrameworkConfig]:
    """获取指定语言的测试框架配置。"""
    return TEST_FRAMEWORK_REGISTRY.get(language)


def is_language_supported(language: str) -> bool:
    """检查语言是否在当前阶段受支持。"""
    return language in P0_FRAMEWORKS


def is_language_planned(language: str) -> bool:
    """检查语言是否在规划中。"""
    return language in TEST_FRAMEWORK_REGISTRY
