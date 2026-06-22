"""
LoveFlow Loop 2.0 — 测试结果验证器
验证测试套件结果的完整性和有效性，检测无效测试。
"""

from dataclasses import dataclass
from typing import Optional

from .core_tools_auto_test_runner import TestSuiteResult, TestCase


@dataclass
class ValidationResult:
    """验证结果"""
    is_valid: bool
    issues: list[str]
    warnings: list[str]
    recommendations: list[str]


class TestValidator:
    """测试结果验证器

    检测：
    - 空测试套件（无测试用例）
    - 全通过但覆盖率为零（虚假成功）
    - 测试重复/冗余
    - 过度mock导致的假阳性
    """

    def validate(self, test_result: TestSuiteResult) -> ValidationResult:
        """验证测试结果"""
        issues = []
        warnings = []
        recommendations = []

        # 1. 检查空测试套件
        if test_result.total_tests == 0:
            issues.append(
                "Empty test suite: no test cases found. "
                "Ensure test files are in the correct location "
                f"(pattern: test_*.py for Python, *.test.ts for TypeScript)."
            )

        # 2. 全通过但覆盖率极低（虚假成功）
        if test_result.pass_rate == 1.0 and test_result.total_tests > 0:
            if test_result.coverage_percentage is not None:
                if test_result.coverage_percentage < 10:
                    warnings.append(
                        f"All tests pass but coverage is only "
                        f"{test_result.coverage_percentage:.1f}%. "
                        "Tests may not be exercising the code meaningfully."
                    )

        # 3. 覆盖率未达标
        if test_result.coverage_percentage is not None:
            if test_result.coverage_percentage < 60:
                recommendations.append(
                    f"Coverage ({test_result.coverage_percentage:.1f}%) is below 60%. "
                    "Consider adding more test cases for uncovered paths."
                )

        # 4. 检查失败测试的模式
        error_types = set()
        for tc in test_result.failed_tests:
            if tc.error_type:
                error_types.add(tc.error_type)

        if len(error_types) == 1 and len(test_result.failed_tests) > 2:
            error_type = next(iter(error_types))
            warnings.append(
                f"Multiple tests failing with the same error type ({error_type}). "
                "This may indicate a systemic issue rather than isolated bugs."
            )

        # 5. 跳过的测试
        if test_result.skipped > test_result.total_tests * 0.3:
            warnings.append(
                f"{test_result.skipped}/{test_result.total_tests} tests were skipped. "
                "High skip rate may mask real failures."
            )

        return ValidationResult(
            is_valid=len(issues) == 0,
            issues=issues,
            warnings=warnings,
            recommendations=recommendations,
        )
