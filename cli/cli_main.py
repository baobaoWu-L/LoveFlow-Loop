#!/usr/bin/env python3
"""
LoveFlow Loop — CLI 对话入口
无参数启动对话模式，输入需求自动编码
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import typer
from cli.cli_logo import TINY

app = typer.Typer(
    name="loveflow-code",
    help="LoveFlow Loop 2.0 — 全自主 AI 编程代理",
    add_completion=False,
    no_args_is_help=False,
)

PINK = "\033[38;5;205m"
RESET = "\033[0m"
DIM  = "\033[2m"

# ── 对话模式（无命令时启动）─────────────────────────────────────────

@app.callback(invoke_without_command=True)
def dialog(ctx: typer.Context):
    """无子命令 → 对话模式"""
    if ctx.invoked_subcommand is not None:
        return

    from cli.cli_credential_manager import CredentialManager

    cfg = CredentialManager.load()
    if not cfg.get("api_key"):
        print(f"\n  {PINK}< LoveFlow >>{RESET}  先配置模型才能开始\n")
        print(f"  {DIM}loveflow-code config{RESET}\n")
        return

    print(f"\n{TINY}")
    print(f"  {PINK}< LoveFlow >>{RESET}  {DIM}输入需求，自动编码{RESET}")
    print(f"  {DIM}  输入 exit 退出{RESET}\n")

    while True:
        try:
            req = input(f"  {PINK}>>{RESET} ").strip()
        except (EOFError, KeyboardInterrupt):
            print(); break
        if not req:
            continue
        if req.lower() in ("exit", "quit", "q"):
            break

        from cli.cli_commands_run import run
        run(req)

        print(f"\n  {DIM}─{RESET}" * 30 + "\n")


# ── 各子命令 ────────────────────────────────────────────────────

@app.command()
def config(
    path: str = typer.Option(".", "--path", "-p", help="项目路径"),
    global_: bool = typer.Option(False, "--global", "-g", help="全局配置"),
):
    """配置模型接入 (api_key + base_url + model)"""
    from cli.cli_ui_renderer import UI
    from cli.cli_credential_manager import CredentialManager
    import os

    UI.header("模型接入配置（三项必填）")
    current = CredentialManager.load(path)
    default_key = current.get("api_key", "") or os.getenv("ANTHROPIC_API_KEY", "") or os.getenv("OPENAI_API_KEY", "")
    api_key = typer.prompt("API Key", default=default_key, show_default=False if default_key else True).strip()
    if not api_key: UI.error("不能为空"); raise typer.Exit(1)

    models = [("claude-sonnet-4-20250514","Claude Sonnet 4"),("claude-opus-4-20250514","Claude Opus 4"),
              ("claude-haiku-3-5-20241022","Claude Haiku"),("gpt-4o","GPT-4o"),("gpt-4o-mini","GPT-4o-mini"),
              ("deepseek-chat","DeepSeek V3"),("deepseek-v4-pro","DeepSeek V4 Pro"),("gemini-2.0-flash","Gemini 2.0")]
    UI.info("模型:")
    for i,(mid,lb) in enumerate(models,1): UI.info(f"  {i}. {mid:<30} {lb}")
    UI.info(f"  {len(models)+1}. 自定义")
    choice = typer.prompt("选择", default="1")
    try:
        idx = int(choice)-1
        model = models[idx][0] if 0 <= idx < len(models) else typer.prompt("模型名", default=current.get("model","claude-sonnet-4-20250514"))
    except ValueError:
        model = typer.prompt("模型名", default=current.get("model","claude-sonnet-4-20250514"))

    url_map = {"claude":"https://api.anthropic.com","gpt":"https://api.openai.com/v1","deepseek":"https://api.deepseek.com/v1"}
    hint = next((u for k,u in url_map.items() if k in model.lower()), "")
    base_url = typer.prompt("Base URL", default=current.get("base_url","") or hint).strip()
    if not base_url: UI.error("不能为空"); raise typer.Exit(1)

    CredentialManager.save({"api_key":api_key,"base_url":base_url,"model":model}, path, global_=global_)
    loc = f"~/.loveflow/config.json" if global_ else f"{Path(path).resolve() / '.loveflow' / 'config.json'}"
    UI.success(f"保存 → {loc}   {model}   {base_url}")


@app.command()
def init(path: str = typer.Argument(".", help="项目路径")):
    """初始化项目"""
    from cli.cli_commands_init import run
    run(path)


@app.command()
def run(requirement: str = typer.Argument(..., help="需求描述")):
    """执行编码 Loop"""
    from cli.cli_commands_run import run as cmd
    sys.exit(cmd(requirement) or 0)


@app.command()
def status(path: str = typer.Option(".", "--path", "-p")):
    """查看状态"""
    from cli.cli_commands_status import run
    run(path)


@app.command()
def rollback(patch_id: Optional[str] = typer.Argument(None, help="补丁ID"), path: str = typer.Option(".", "--path", "-p"), all: bool = typer.Option(False, "--all", "-a")):
    """回滚变更"""
    from cli.cli_commands_rollback import run
    sys.exit(run(path, patch_id, all) or 0)


@app.command()
def test(path: str = typer.Option(".", "--path", "-p"), language: str = typer.Option("python", "--lang", "-l")):
    """运行测试"""
    import asyncio
    from cli.cli_commands_test import run
    asyncio.run(run(path, language))


@app.command()
def memory(path: str = typer.Option(".", "--path", "-p")):
    """查看项目记忆"""
    from core.core_memory_loveflow_md import LoveFlowMemory
    p = Path(path).resolve()
    m = LoveFlowMemory(p)
    if not m.exists: typer.echo("暂无记忆"); return
    c = m.read()
    typer.echo(f"Sessions: {m.session_count}  Updated: {m.last_updated}\n")
    typer.echo(c[:3000] if len(c)>3000 else c)


@app.command()
def workflow(action: str = typer.Argument("list"), path: str = typer.Option(".","--path"), file: Optional[str] = typer.Option(None,"--file","-f")):
    """工作流管理"""
    from core.core_workflow_graph_engine import WorkflowDAG, list_templates, get_template
    p = Path(path).resolve()
    if action=="list":
        for t in list_templates(): typer.echo(f"  {t['id']:<12} {t['name']:<12} {t['desc']}")
    elif action=="export":
        d = get_template(file or "standard")
        if not d: typer.echo("未知模板"); raise typer.Exit(1)
        (p/f"workflow_{file or 'standard'}.json").write_text(d.to_json())
        typer.echo(f"导出完成 ({len(d.nodes)} 节点)")
    else:
        typer.echo("用法: workflow [list|export]")


@app.command()
def check():
    """环境健康检查"""
    from cli.cli_installation_script import cmd_check
    sys.exit(cmd_check() or 0)


@app.command()
def doctor():
    """完整系统诊断"""
    from cli.cli_installation_script import cmd_doctor
    cmd_doctor()


def main():
    app()


if __name__ == "__main__":
    main()
