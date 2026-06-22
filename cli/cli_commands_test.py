"""loveflow test — 运行自动化测试"""

import asyncio
from pathlib import Path

from .cli_ui_renderer import UI


def run(project_path: str | Path, language: str = "python"):
    project_path = Path(project_path).resolve()
    UI.banner()
    UI.info(f"Language: {language}")
    UI.info(f"Project:  {project_path}")

    async def _run():
        from core.core_tools_auto_test_runner import AutoTestRunner
        runner = AutoTestRunner(project_path)
        result = await runner.run_tests(language=language)

        UI.header("🧪 Test Results")
        rows = [
            ["Framework", result.test_runner],
            ["Total", str(result.total_tests)],
            ["Passed", str(result.passed)],
            ["Failed", str(result.failed)],
            ["Skipped", str(result.skipped)],
            ["Pass Rate", f"{result.pass_rate * 100:.1f}%"],
            ["Duration", f"{result.duration_ms:.0f}ms"],
        ]
        if result.coverage_percentage is not None:
            rows.append(["Coverage", f"{result.coverage_percentage:.1f}%"])
        UI.table(["Metric", "Value"], rows)

        if result.failed_tests:
            UI.header("❌ Failed Tests")
            for tc in result.failed_tests[:10]:
                msg = tc.error_message[:120] if tc.error_message else "no details"
                UI.error(f"{tc.name}\n     {msg}")

        if result.pass_rate == 1.0:
            UI.success("All tests pass!")
        elif result.pass_rate >= 0.8:
            UI.warning(f"{result.failed}/{result.total_tests} tests failed")
        else:
            UI.error(f"Low pass rate: {result.pass_rate*100:.0f}%")

        return result

    return asyncio.run(_run())
