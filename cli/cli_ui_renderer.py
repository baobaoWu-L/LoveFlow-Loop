"""CLI UI 渲染器 — Rich 美化输出"""

from __future__ import annotations

from typing import Any, Optional

try:
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.progress import Progress, SpinnerColumn, TextColumn
    from rich.syntax import Syntax
    from rich.tree import Tree
    from rich.text import Text
    from rich import box
    _console = Console()
    HAS_RICH = True
except ImportError:
    HAS_RICH = False


class UI:
    """CLI 渲染器"""

    @staticmethod
    def banner():
        if HAS_RICH:
            _console.print()
            _console.print(Panel.fit(
                "[bold cyan]LoveFlow Loop 2.0[/bold cyan] — 全自主 AI 编程代理",
                border_style="cyan",
            ))
        else:
            print("\n🤖 LoveFlow Loop 2.0 — 全自主 AI 编程代理")

    @staticmethod
    def info(msg: str):
        if HAS_RICH:
            _console.print(f"  [dim]{msg}[/dim]")
        else:
            print(f"  {msg}")

    @staticmethod
    def success(msg: str):
        if HAS_RICH:
            _console.print(f"  [green]✅ {msg}[/green]")
        else:
            print(f"  ✅ {msg}")

    @staticmethod
    def error(msg: str):
        if HAS_RICH:
            _console.print(f"  [red]❌ {msg}[/red]")
        else:
            print(f"  ❌ {msg}")

    @staticmethod
    def warning(msg: str):
        if HAS_RICH:
            _console.print(f"  [yellow]⚠️  {msg}[/yellow]")
        else:
            print(f"  ⚠️  {msg}")

    @staticmethod
    def header(title: str):
        if HAS_RICH:
            _console.print()
            _console.print(f"  [bold]{title}[/bold]")
            _console.print("  " + "─" * 50)
        else:
            print(f"\n  {title}")
            print("  " + "-" * 50)

    @staticmethod
    def table(headers: list[str], rows: list[list[str]], title: str = ""):
        if HAS_RICH:
            t = Table(title=title, box=box.SIMPLE, header_style="bold cyan")
            for h in headers:
                t.add_column(h)
            for row in rows:
                t.add_row(*[str(c) for c in row])
            _console.print(t)
        else:
            if title:
                print(f"\n  {title}")
            col_widths = [max(len(h), *(len(str(r[i])) for r in rows)) for i, h in enumerate(headers)]
            sep = "  "
            print("  " + sep.join(h.ljust(col_widths[i]) for i, h in enumerate(headers)))
            print("  " + sep.join("-" * w for w in col_widths))
            for row in rows:
                print("  " + sep.join(str(c).ljust(col_widths[i]) for i, c in enumerate(row)))

    @staticmethod
    def progress():
        """创建 Rich 进度条上下文"""
        if HAS_RICH:
            return Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=_console)
        return _DummyProgress()

    @staticmethod
    def code(content: str, language: str = "python", title: str = ""):
        if HAS_RICH:
            if title:
                _console.print(f"  [bold]{title}[/bold]")
            _console.print(Syntax(content, language, theme="monokai", line_numbers=False))
        else:
            if title:
                print(f"\n  {title}")
            print(content)

    @staticmethod
    def tree(items: dict, title: str = ""):
        if HAS_RICH:
            t = Tree(f"[bold]{title}[/bold]") if title else Tree(".")
            for key, value in items.items():
                if isinstance(value, dict):
                    branch = t.add(f"[cyan]{key}[/cyan]")
                    for k, v in value.items():
                        branch.add(f"{k}: {v}")
                elif isinstance(value, list):
                    branch = t.add(f"[cyan]{key}[/cyan]")
                    for item in value:
                        branch.add(str(item))
                else:
                    t.add(f"[cyan]{key}[/cyan]: {value}")
            _console.print(t)
        else:
            if title:
                print(f"\n  {title}")
            for k, v in items.items():
                print(f"  {k}: {v}")

    @staticmethod
    def decision_trail(log: list[dict], limit: int = 10):
        """渲染决策轨迹"""
        UI.header("📊 Decision Trail")
        rows = []
        for entry in log[-limit:]:
            rows.append([
                entry.get("step", "?"),
                entry.get("state", "?"),
                entry.get("event_type", "?"),
                entry.get("message", "")[:60],
            ])
        UI.table(["Step", "State", "Event", "Message"], rows, "Recent Decisions")

    @staticmethod
    def cost_dashboard(cost: float, calls: int, cache_hits: int):
        """渲染成本面板"""
        rows = [
            ["API Calls", str(calls)],
            ["Cache Hits", str(cache_hits)],
            ["Cache Hit Rate", f"{cache_hits/max(1,calls+cache_hits)*100:.1f}%"],
        ]
        UI.table(["Metric", "Value"], rows, "📈 Session Stats")

    @staticmethod
    def loop_result(result):
        """渲染 Loop 执行结果"""
        UI.header("📊 Loop Execution Result")
        status = "[green]✅ Success[/green]" if result.success else "[red]❌ Failed[/red]"
        if HAS_RICH:
            _console.print(f"  Status: {status}")
        else:
            print(f"  Status: {'✅ Success' if result.success else '❌ Failed'}")

        rows = [
            ["Task ID", result.task_id],
            ["Steps", str(result.steps_completed)],
            ["Duration", f"{result.duration_seconds:.1f}s"],
            ["Test Pass Rate", f"{result.test_pass_rate*100:.1f}%"],
        ]
        UI.table(["Metric", "Value"], rows)

        if result.error_message:
            UI.error(result.error_message)

        if result.summary_report:
            UI.header("📋 Summary Report")
            if HAS_RICH:
                _console.print(Panel(result.summary_report[:800], border_style="green"))
            else:
                print(result.summary_report[:800])


class _DummyProgress:
    """无 Rich 时的降级进度条"""
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def add_task(self, desc: str, **kw): return _DummyTask(desc)

class _DummyTask:
    def __init__(self, desc): print(f"  ⏳ {desc}...")
    def advance(self, n=1): pass
    def update(self, **kw): pass
