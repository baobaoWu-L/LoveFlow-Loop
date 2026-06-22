"""
LoveFlow Loop 2.0 — 轻量级变异测试器
仅在Reflector连续失败2次或测试首次通过但覆盖率<60%时触发。
仅对关键断言做取反/边界值替换，单次验证≤30秒。
"""

from __future__ import annotations

import ast
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from .core_tools_shell_executor import ShellExecutor


@dataclass
class MutationOperator:
    """变异操作定义"""
    name: str
    description: str
    pattern: str  # 用于匹配的AST节点类型或正则


@dataclass
class MutationResult:
    """变异测试结果"""
    total_mutations: int = 0
    killed: int = 0        # 变异被测试杀死
    survived: int = 0      # 变异未被发现（测试弱点）
    timeout: int = 0       # 变异导致超时
    errors: int = 0        # 变异导致错误
    duration_ms: float = 0.0
    mutation_score: float = 0.0  # killed / total
    survived_details: list[str] = field(default_factory=list)


# Light级别变异操作
LIGHT_MUTATION_OPERATORS = [
    MutationOperator(
        name="negate_conditional",
        description="取反if/while条件",
        pattern="negate_if",
    ),
    MutationOperator(
        name="boundary_shift",
        description="边界值±1",
        pattern="boundary_shift",
    ),
    MutationOperator(
        name="return_null",
        description="返回None/null替代实际返回值",
        pattern="return_null",
    ),
    MutationOperator(
        name="swap_operator",
        description="交换二元运算符（+/-、*/ /、==/!=）",
        pattern="swap_operator",
    ),
]


class MutationTester:
    """轻量级变异测试器"""

    def __init__(
        self,
        project_root: str | Path,
        shell: Optional[ShellExecutor] = None,
        max_duration_seconds: int = 30,
    ):
        self.project_root = Path(project_root)
        self.shell = shell or ShellExecutor()
        self.max_duration_seconds = max_duration_seconds

    async def run_light_mutation(
        self,
        test_command: str,
        target_files: list[str],
    ) -> MutationResult:
        """运行轻量级变异测试"""
        start = time.monotonic()
        result = MutationResult()

        for file_path in target_files:
            if time.monotonic() - start > self.max_duration_seconds:
                break

            full_path = self.project_root / file_path
            if not full_path.exists():
                continue

            content = full_path.read_text(encoding="utf-8")
            mutations = self._generate_mutations(content, file_path)

            for mutation in mutations[:10]:  # 最多10个变异点
                if time.monotonic() - start > self.max_duration_seconds:
                    result.timeout += 1
                    break

                result.total_mutations += 1

                # 应用变异
                mutated_file = self._apply_mutation(full_path, mutation)
                if mutated_file is None:
                    result.errors += 1
                    continue

                try:
                    # 运行测试
                    test_result = await self.shell.execute(
                        test_command,
                        cwd=str(self.project_root),
                    )

                    if test_result.exit_code != 0 or test_result.timed_out:
                        # 测试失败或超时 = 变异被杀死
                        result.killed += 1
                    else:
                        # 测试通过 = 变异存活（测试弱点）
                        result.survived += 1
                        result.survived_details.append(
                            f"{file_path}:{mutation['line']} - {mutation['description']}"
                        )
                finally:
                    # 恢复原文件
                    full_path.write_text(content, encoding="utf-8")

        duration = (time.monotonic() - start) * 1000
        result.duration_ms = duration
        result.mutation_score = (
            result.killed / max(1, result.total_mutations)
            if result.total_mutations > 0
            else 1.0
        )

        return result

    def _generate_mutations(
        self, source: str, file_path: str
    ) -> list[dict]:
        """生成变异点列表"""
        mutations = []

        try:
            tree = ast.parse(source)
        except SyntaxError:
            return mutations

        for node in ast.walk(tree):
            # 条件取反
            if isinstance(node, ast.If):
                mutations.append({
                    "line": node.lineno,
                    "col": node.col_offset,
                    "description": "Negate if condition",
                    "type": "negate_conditional",
                    "original": ast.unparse(node.test),
                    "mutated": f"not ({ast.unparse(node.test)})",
                })

            # 比较运算符交换
            elif isinstance(node, ast.Compare):
                for op_idx, op in enumerate(node.ops):
                    swapped = self._swap_comparison_op(op)
                    if swapped:
                        mutations.append({
                            "line": node.lineno,
                            "col": node.col_offset,
                            "description": f"Swap comparison operator: {type(op).__name__}",
                            "type": "swap_operator",
                            "original": ast.unparse(node),
                        })

            # 二元运算符交换
            elif isinstance(node, ast.BinOp):
                swapped = self._swap_binary_op(node.op)
                if swapped:
                    mutations.append({
                        "line": node.lineno,
                        "col": node.col_offset,
                        "description": f"Swap binary operator: {type(node.op).__name__}",
                        "type": "swap_operator",
                        "original": ast.unparse(node),
                    })

            # 数值边界±1
            elif isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
                if isinstance(node.value, int) and node.value != 0:
                    mutations.append({
                        "line": node.lineno,
                        "col": node.col_offset,
                        "description": f"Boundary shift: {node.value} → {node.value + 1}",
                        "type": "boundary_shift",
                    })
                    mutations.append({
                        "line": node.lineno,
                        "col": node.col_offset,
                        "description": f"Boundary shift: {node.value} → {node.value - 1}",
                        "type": "boundary_shift",
                    })

        return mutations

    def _apply_mutation(self, file_path: Path, mutation: dict) -> Optional[str]:
        """应用单个变异到文件，返回变异后内容"""
        try:
            content = file_path.read_text(encoding="utf-8")
            lines = content.split("\n")
            target_line = mutation["line"] - 1  # 0-indexed

            if target_line >= len(lines):
                return None

            if mutation["type"] == "negate_conditional":
                line = lines[target_line]
                # 简单取反：在if后插入 not
                mutated_line = re.sub(
                    r'if\s+', 'if not ', line, count=1
                )
                lines[target_line] = mutated_line

            elif mutation["type"] == "boundary_shift":
                line = lines[target_line]
                if "→" in mutation["description"]:
                    old_val, new_val = mutation["description"].split(" → ")[1].split("?")
                    # 简化：替换第一个匹配的数字
                    mutated_line = line.replace(str(old_val.strip()), str(new_val.strip()), 1)
                    lines[target_line] = mutated_line

            else:
                return None

            mutated_content = "\n".join(lines)
            file_path.write_text(mutated_content, encoding="utf-8")
            return mutated_content

        except Exception:
            return None

    @staticmethod
    def _swap_comparison_op(op) -> Optional[type]:
        """交换比较运算符"""
        swaps = {
            ast.Eq: ast.NotEq,
            ast.NotEq: ast.Eq,
            ast.Lt: ast.Gt,
            ast.Gt: ast.Lt,
            ast.LtE: ast.GtE,
            ast.GtE: ast.LtE,
        }
        for orig, swapped in swaps.items():
            if isinstance(op, orig):
                return swapped
        return None

    @staticmethod
    def _swap_binary_op(op) -> Optional[type]:
        """交换二元运算符"""
        swaps = {
            ast.Add: ast.Sub,
            ast.Sub: ast.Add,
            ast.Mult: ast.Div,
            ast.Div: ast.Mult,
        }
        for orig, swapped in swaps.items():
            if isinstance(op, orig):
                return swapped
        return None
