"""
LoveFlow Loop 2.0 — Loop编排器
完整 Plan → Code → Test → Reflect → Integrate → Summary 流程
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from .core_loop_states_machine import (
    LoopStateMachine, LoopState, LoopContext, TransitionReason,
)
from .core_loop_task_queue import TaskQueue, SubTask, TaskStatus
from .core_loop_summary_generator import SummaryGenerator
from .core_memory_working_memory import WorkingMemory
from .core_memory_checkpointer import Checkpointer
from .core_llm_gateway import LLMGateway
from .core_llm_protocol_adapter import LLMRequest, Message, Role
from .core_tools_codebase_indexer import CodebaseIndexer, ProjectSkeleton
from .core_tools_file_operations import FileOperations
from .core_tools_auto_test_runner import AutoTestRunner
from .core_tools_shell_executor import ShellExecutor
from .core_validators_mutation_tester import MutationTester
from .core_validators_test_validator import TestValidator
from .core_tools_registry import get_tool_registry
from .core_memory_loveflow_md import LoveFlowMemory
from .core_tools_online_search import OnlineSearchClient


@dataclass
class LoopExecutionResult:
    success: bool
    task_id: str
    duration_seconds: float
    steps_completed: int
    test_pass_rate: float
    mutation_score: Optional[float] = None
    decision_log: list[dict] = field(default_factory=list)
    error_message: Optional[str] = None
    summary_report: Optional[str] = None
    committed_files: list[str] = field(default_factory=list)


# === 精简版 Prompt — 一次调用完成 Planning + Coding ===

PLAN_AND_CODE_PROMPT = """你是一个全自主的编程 Agent。分析用户需求，直接生成完整的代码文件。

## 项目记忆（从 .loveflow/LoveFlow.md 加载）
{project_memory}

## 项目信息
{project_info}

## 现有文件
{existing_files}

## 用户需求
{user_requirement}

## 输出格式（严格遵守）

你必须输出一个 JSON 对象，格式如下：
```json
{{
  "analysis": "简短的需求分析（一句话）",
  "files": [
    {{
      "path": "相对于项目根目录的文件路径",
      "content": "完整的文件内容",
      "description": "这个文件的作用"
    }}
  ]
}}
```

### 规则
1. 每个文件给出完整的、可直接运行的代码
2. 如果是 Python 项目，在文件底部加上 `if __name__ == '__main__':` 测试代码块来验证功能
3. 不要输出 markdown 代码块，JSON 内部用 `\\n` 表示换行
4. 保持代码简洁，只实现需求要求的功能
5. 参考项目记忆中的规范和偏好"""


REFLECT_AND_FIX_PROMPT = """你是一个代码修复专家。分析下面的问题并直接给出修复后的代码。

## 原始需求
{user_requirement}

## 当前代码文件
{current_files}

## 问题 / 错误信息
{errors}

## 输出格式（严格遵守）

```json
{{
  "root_cause": "问题根因（一句话）",
  "fixes": [
    {{
      "path": "文件路径",
      "content": "修复后的完整文件内容"
    }}
  ]
}}
```

### 规则
1. 每个修复给出完整的文件内容（不要只给 diff）
2. 确保修复后的代码可以直接运行"""


class LoopOrchestrator:
    """Loop编排器 — 完整实现 Plan→Code→Test→Reflect→Integrate→Summary"""

    def __init__(
        self,
        project_root: str | Path,
        gateway: LLMGateway,
        user_id: str = "default",
        task_id: Optional[str] = None,
    ):
        self.project_root = Path(project_root)
        self.gateway = gateway
        self.user_id = user_id
        self.max_reflect_retries = 3

        import hashlib
        project_hash = hashlib.sha256(str(project_root).encode()).hexdigest()[:16]

        self.context = LoopContext(
            task_id=task_id or f"task_{int(time.time())}",
            user_requirement="",
            project_root=str(project_root),
        )
        self.state_machine = LoopStateMachine(self.context)
        self.file_ops = FileOperations(project_root)
        self.shell = ShellExecutor()
        self.test_runner = AutoTestRunner(project_root, self.shell)
        self.mutation_tester = MutationTester(project_root, self.shell)
        self.test_validator = TestValidator()
        self.indexer = CodebaseIndexer(project_root)
        self.task_queue = TaskQueue()
        self.working_memory = WorkingMemory(user_id, project_hash)
        self.checkpointer = Checkpointer(project_root, user_id, project_hash)
        self.summary_generator = SummaryGenerator(gateway)
        self.tool_registry = get_tool_registry()
        self.memory = LoveFlowMemory(project_root)
        self.search = OnlineSearchClient()  # 自动从环境变量读取 Tavily/Brave Key

    # ========================================================================

    async def execute(self, user_requirement: str) -> LoopExecutionResult:
        start_time = time.monotonic()
        self.context.user_requirement = user_requirement

        try:
            restored = await self.checkpointer.load()
            if restored:
                self._restore_from_checkpoint(restored)

            while not self.state_machine.is_terminal():
                state = self.state_machine.current_state

                if state == LoopState.IDLE:
                    await self._handle_idle()
                elif state == LoopState.PLANNING:
                    await self._handle_planning()
                elif state == LoopState.CODING:
                    await self._handle_coding()
                elif state == LoopState.TESTING:
                    await self._handle_testing()
                elif state == LoopState.REFLECTING:
                    await self._handle_reflecting()
                elif state == LoopState.MUTATION_TESTING:
                    await self._handle_mutation_testing()
                elif state == LoopState.INTEGRATING:
                    await self._handle_integrating()
                elif state == LoopState.REVIEWING:
                    await self._handle_reviewing()
                elif state == LoopState.SUMMARIZING:
                    await self._handle_summarizing()
                else:
                    break

                if self.context.step_count % 5 == 0:
                    await self.checkpointer.save(self._get_checkpoint_data())

            duration = time.monotonic() - start_time
            success = self.context.current_state == LoopState.COMPLETED

            last_test = self.working_memory.get("latest_test_results")
            test_pass_rate = last_test.pass_rate if last_test else 0.0
            committed = self.working_memory.get("committed_files", [])

            return LoopExecutionResult(
                success=success,
                task_id=self.context.task_id,
                duration_seconds=duration,
                steps_completed=self.context.step_count,
                test_pass_rate=test_pass_rate,
                decision_log=self.context.decision_log,
                error_message="; ".join(self.context.errors) if self.context.errors else None,
                summary_report=self.working_memory.get("summary_report"),
                committed_files=committed,
            )

        except Exception as e:
            duration = time.monotonic() - start_time
            await self.checkpointer.save(self._get_checkpoint_data())
            return LoopExecutionResult(
                success=False,
                task_id=self.context.task_id,
                duration_seconds=duration,
                steps_completed=self.context.step_count,
                test_pass_rate=0.0,
                error_message=f"{type(e).__name__}: {e}",
                decision_log=self.context.decision_log,
            )

    # ========================================================================
    # IDLE — 扫项目
    # ========================================================================

    async def _handle_idle(self):
        skel = self.indexer.build_skeleton()
        self.working_memory.set("project_skeleton", skel)

        # 初始化 LoveFlow 记忆
        if not self.memory.exists:
            self.memory.initialize(
                project_name=self.project_root.name,
                language=", ".join(skel.languages) if skel else "",
            )

        self.state_machine.transition(LoopState.PLANNING, TransitionReason.PLAN_COMPLETE)

    # ========================================================================
    # PLANNING — 调用 LLM，输出 Plan + Code 文件
    # ========================================================================

    async def _handle_planning(self):
        skel = self.working_memory.get("project_skeleton")

        # 收集已有文件列表（让 LLM 知道项目现状）
        existing_files = self._list_existing_files()

        # 加载项目记忆
        memory_context = self.memory.get_planner_context() or "(no prior memory)"

        # 联网搜索（如果需求看起来需要外部知识）
        search_context = ""
        if self.search.is_available and self._needs_search(self.context.user_requirement):
            results = await self.search.search(self.context.user_requirement, max_results=3)
            if results:
                search_context = "\n## 联网搜索结果\n" + "\n".join(
                    f"- {r.title}: {r.snippet[:200]}" for r in results
                )

        prompt = PLAN_AND_CODE_PROMPT.format(
            project_memory=memory_context,
            project_info=self._format_skeleton(skel),
            existing_files=existing_files + search_context,
            user_requirement=self.context.user_requirement,
        )

        request = LLMRequest(
            model=self.gateway.model,
            messages=[Message(role=Role.USER, content=prompt)],
            max_tokens=8000,
            temperature=0.0,
        )

        try:
            response = await self.gateway.chat(request)

            # 推理模型（DeepSeek-R1/v4等）答案可能在 reasoning_content 中
            full_text = (response.reasoning_content or "") + (response.content or "")
            if not full_text.strip():
                self.context.errors.append("Planner returned empty response")
                self.state_machine.transition(LoopState.FAILED, TransitionReason.FATAL_ERROR)
                return

            plan = self._parse_json_response(full_text)
            if plan is None:
                # 保存原始响应用于调试
                snippet = full_text[:500]
                self.context.errors.append(f"Planner returned unparseable response: {snippet}")
                self.state_machine.transition(LoopState.FAILED, TransitionReason.FATAL_ERROR)
                return

            self.working_memory.set("plan", plan)
            self.working_memory.set("analysis", plan.get("analysis", ""))

            # 直接提交到编码阶段
            self.state_machine.transition(LoopState.CODING, TransitionReason.PLAN_COMPLETE)

        except Exception as e:
            self.context.errors.append(f"Planning failed: {e}")
            self.state_machine.transition(LoopState.FAILED, TransitionReason.FATAL_ERROR)

    # ========================================================================
    # CODING — 把 LLM 输出的文件写入暂存区
    # ========================================================================

    async def _handle_coding(self):
        plan = self.working_memory.get("plan", {})
        files = plan.get("files", [])

        # 如果 Planner 没有输出文件，再让 LLM 补一次
        if not files:
            await self._ask_llm_for_files()
            plan = self.working_memory.get("plan", {})
            files = plan.get("files", [])

        if not files:
            self.context.errors.append("No files generated")
            self.state_machine.transition(LoopState.FAILED, TransitionReason.FATAL_ERROR)
            return

        changed = []
        for f in files:
            path = f.get("path", "").strip()
            content = f.get("content", "")
            if not path or not content:
                continue

            # 写入暂存区
            try:
                patch = await self.file_ops.write_file(
                    relative_path=path,
                    content=content,
                    task_id=self.context.task_id,
                )
                changed.append(path)
            except Exception as e:
                self.context.errors.append(f"Write failed for {path}: {e}")

        self.working_memory.set("changed_files", changed)
        self.working_memory.set("code_changes", files)

        if not changed:
            self.context.errors.append("No files could be written")
            self.state_machine.transition(LoopState.FAILED, TransitionReason.FATAL_ERROR)
        else:
            self.state_machine.transition(LoopState.TESTING, TransitionReason.CODE_COMPLETE)

    # ========================================================================
    # TESTING — 如果 pytest 存在则跑，否则直接执行验证
    # ========================================================================

    async def _handle_testing(self):
        changed = self.working_memory.get("changed_files", [])

        # 先试试 pytest
        test_result = await self.test_runner.run_tests(language="python")
        self.working_memory.set("latest_test_results", test_result)

        # 如果 pytest 没有任何测试（total_tests=0），直接执行代码做基础验证
        if test_result.total_tests == 0:
            test_result = await self._run_execution_check(changed)
            self.working_memory.set("latest_test_results", test_result)

        # 判断结果
        if test_result.success and test_result.pass_rate >= 0.8:
            self.state_machine.record_test_success()
            self.state_machine.transition(LoopState.INTEGRATING, TransitionReason.TESTS_PASSED)
        else:
            self.state_machine.record_test_failure()
            self.state_machine.record_retry()

            if self.context.retry_count > self.state_machine.max_retries:
                self.state_machine.transition(LoopState.FAILED, TransitionReason.MAX_RETRIES_EXCEEDED)
            else:
                self.state_machine.transition(LoopState.REFLECTING, TransitionReason.TESTS_FAILED)

    # ========================================================================
    # REFLECTING — 分析失败，让 LLM 修复代码
    # ========================================================================

    async def _handle_reflecting(self):
        test_result = self.working_memory.get("latest_test_results")
        errors = test_result.raw_output if test_result else self.context.errors
        current_files = self._dump_current_files()
        plan = self.working_memory.get("plan", {})

        prompt = REFLECT_AND_FIX_PROMPT.format(
            user_requirement=self.context.user_requirement,
            current_files=current_files,
            errors=str(errors)[:3000],
        )

        request = LLMRequest(
            model=self.gateway.model,
            messages=[Message(role=Role.USER, content=prompt)],
            max_tokens=8000,
            temperature=0.0,
        )

        try:
            response = await self.gateway.chat(request)
            full_text = (response.reasoning_content or "") + (response.content or "")
            fix = self._parse_json_response(full_text)

            if fix and fix.get("fixes"):
                self.working_memory.set("reflection_notes", fix.get("root_cause", ""))
                plan["files"] = fix["fixes"]
                self.working_memory.set("plan", plan)

            self.state_machine.transition(LoopState.CODING, TransitionReason.REFLECTION_COMPLETE)

        except Exception as e:
            self.context.errors.append(f"Reflection failed: {e}")
            self.state_machine.transition(LoopState.FAILED, TransitionReason.FATAL_ERROR)

    # ========================================================================
    # MUTATION_TESTING / INTEGRATING / REVIEWING / SUMMARIZING
    # ========================================================================

    async def _handle_mutation_testing(self):
        # 跳过变异测试，直接进入集成（简化流程）
        self.state_machine.transition(LoopState.INTEGRATING, TransitionReason.MUTATION_PASSED)

    async def _handle_integrating(self):
        committed = self.file_ops.staging.commit_all()
        self.working_memory.set("committed_files", committed)

        # 直接进入审查
        self.state_machine.transition(LoopState.REVIEWING, TransitionReason.ALL_TASKS_DONE)

    async def _handle_reviewing(self):
        # 最终检查：生成的文件是否存在
        committed = self.working_memory.get("committed_files", [])
        missing = []
        for path in committed:
            if not (self.project_root / path).exists():
                missing.append(path)

        if missing:
            self.context.errors.append(f"Missing files after commit: {missing}")
            self.state_machine.transition(LoopState.FAILED, TransitionReason.FATAL_ERROR)
        else:
            self.state_machine.transition(LoopState.SUMMARIZING, TransitionReason.REVIEW_PASSED)

    async def _handle_summarizing(self):
        test_result = self.working_memory.get("latest_test_results")
        execution_data = {
            "task_id": self.context.task_id,
            "duration_seconds": 0,
            "test_pass_rate": test_result.pass_rate if test_result else 0,
            "files_changed": len(self.working_memory.get("committed_files", [])),
            "decision_log": self.context.decision_log,
            "error_code": "OK" if not self.context.errors else self.context.errors[0][:50],
        }

        report = await self.summary_generator.generate(execution_data)
        if report:
            self.working_memory.set("summary_report", report)
        else:
            self.working_memory.set("summary_report", self.summary_generator.generate_minimal(execution_data))

        # 写回 LoveFlow 记忆
        summary = report[:200] if report else "Session completed"
        files = self.working_memory.get("committed_files", [])
        pass_rate = test_result.pass_rate if test_result else 0
        self.memory.update_session(summary=summary, files_changed=files, test_pass_rate=pass_rate)

        self.state_machine.transition(LoopState.COMPLETED, TransitionReason.SUMMARY_COMPLETE)

    # ========================================================================
    # 辅助方法
    # ========================================================================

    def _parse_json_response(self, text: str) -> Optional[dict]:
        """从 LLM 返回中提取 JSON，兼容推理模型"""
        if not text or not text.strip():
            return None

        # 1. 提取 ```json ... ``` 代码块
        m = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', text, re.DOTALL)
        if m:
            json_str = m.group(1).strip()
            try:
                return json.loads(json_str)
            except json.JSONDecodeError:
                pass

        # 2. 找最后一个完整的 JSON 对象（推理模型常把 JSON 放最后）
        # 从文本末尾向前找 }，再向前匹配 {
        last_brace = text.rfind('}')
        if last_brace > 0:
            # 向前找匹配的 {
            depth = 1
            i = last_brace - 1
            while i >= 0 and depth > 0:
                if text[i] == '}':
                    depth += 1
                elif text[i] == '{':
                    depth -= 1
                i -= 1
            if depth == 0:
                json_str = text[i+1:last_brace+1]
                try:
                    return json.loads(json_str)
                except json.JSONDecodeError:
                    pass

        # 3. 尝试找第一个 { 开始的 JSON
        for start_char in ['{', '[']:
            idx = text.find(start_char)
            if idx >= 0:
                json_str = text[idx:]
                try:
                    return json.loads(json_str)
                except json.JSONDecodeError:
                    pass

        # 4. 尝试清洗特殊字符后解析
        try:
            cleaned = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', text)
            # 找最后的 JSON
            idx = cleaned.rfind('{')
            if idx >= 0:
                return json.loads(cleaned[idx:])
        except json.JSONDecodeError:
            pass

        return None

    async def _ask_llm_for_files(self):
        """让 LLM 只输出代码文件"""
        skel = self.working_memory.get("project_skeleton")
        analysis = self.working_memory.get("analysis", "")

        prompt = f"""基于以下分析，直接生成代码文件（JSON 格式）。

需求: {self.context.user_requirement}
分析: {analysis}
项目: {self._format_skeleton(skel)}

输出格式:
```json
{{"files": [{{"path": "相对路径", "content": "完整代码"}}]}}
```"""

        request = LLMRequest(
            model=self.gateway.model,
            messages=[Message(role=Role.USER, content=prompt)],
            max_tokens=8000,
            temperature=0.0,
        )

        try:
            response = await self.gateway.chat(request)
            full_text = (response.reasoning_content or "") + (response.content or "")
            plan = self._parse_json_response(full_text)
            if plan and plan.get("files"):
                self.working_memory.set("plan", plan)
        except Exception:
            pass

    async def _run_execution_check(self, changed_files: list[str]) -> TestSuiteResult:
        """无 pytest 时直接执行 Python 文件做基础验证"""
        from .core_tools_auto_test_runner import TestSuiteResult

        passed, total = 0, 0
        errors = []

        for path in changed_files:
            if not path.endswith('.py'):
                continue

            # 提交到项目目录再执行
            self.file_ops.staging.commit(path)
            py_file = self.project_root / path

            if not py_file.exists():
                errors.append(f"File not found: {path}")
                continue

            result = await self.shell.execute(
                f"python {py_file}",
                cwd=str(self.project_root),
            )

            total += 1
            if result.exit_code == 0 and not result.timed_out:
                passed += 1
            else:
                errors.append(f"{path}: {result.stderr[:200] or result.stdout[:200]}")

        return TestSuiteResult(
            language="python",
            test_runner="execution_check",
            total_tests=max(1, total),
            passed=passed,
            failed=total - passed,
            pass_rate=passed / max(1, total),
            raw_output="\n".join(errors) if errors else "All execution checks passed",
            success=(passed == total),
        )

    def _list_existing_files(self) -> str:
        """列出项目中的现有源文件"""
        files = []
        for root, dirs, filenames in os.walk(self.project_root):
            # 跳过隐藏目录
            dirs[:] = [d for d in dirs if not d.startswith('.') and d != 'node_modules']
            for fn in filenames:
                if fn.endswith(('.py', '.ts', '.js', '.json', '.toml', '.md', '.yaml', '.yml')):
                    p = Path(root) / fn
                    rel = p.relative_to(self.project_root)
                    try:
                        size = p.stat().st_size
                        files.append(f"  {rel} ({size} bytes)")
                    except OSError:
                        files.append(f"  {rel}")
            if len(files) > 50:
                break

        if not files:
            return "(empty project)"
        return "\n".join(files[:30])

    def _dump_current_files(self) -> str:
        """获取当前暂存区或项目的文件内容"""
        plan = self.working_memory.get("plan", {})
        lines = []
        for f in plan.get("files", []):
            lines.append(f"### {f.get('path', '?')}")
            content = f.get("content", "")
            lines.append(content[:500])
            lines.append("")
        return "\n".join(lines) if lines else "(no files)"

    def _format_skeleton(self, skel: Optional[ProjectSkeleton]) -> str:
        if skel is None:
            return "No project structure available."
        return (
            f"Type: {skel.project_type}\n"
            f"Languages: {', '.join(skel.languages)}\n"
            f"Entries: {', '.join(skel.entry_points)}\n"
            f"Files: {skel.total_files}\n"
        )

    def _get_checkpoint_data(self) -> dict:
        return {
            "context": self.context,
            "working_memory": self.working_memory.to_dict(),
        }

    def _restore_from_checkpoint(self, data: dict):
        if "context" in data:
            self.context = data["context"]
        if "working_memory" in data:
            self.working_memory = WorkingMemory.from_dict(data["working_memory"])

    @staticmethod
    def _needs_search(requirement: str) -> bool:
        """判断需求是否需要联网搜索"""
        search_triggers = [
            "最新", "latest", "upgrade", "deprecat", "how to",
            "what is", "api document", "官方文档", "version",
            "漏洞", "CVE", "security", "漏洞修复", "补丁",
        ]
        r = requirement.lower()
        return any(t in r for t in search_triggers)
