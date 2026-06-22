#!/usr/bin/env python3
"""
LoveFlow Loop 2.0 — CLI 入口
注册为系统命令: loveflow-code

安装后全局可用:
  loveflow-code config             交互式配置模型接入
  loveflow-code init [path]        初始化项目（冷启动索引）
  loveflow-code run <requirement>  执行自主编码 Loop
  loveflow-code status             查看状态
  loveflow-code rollback [patch]   回滚变更
  loveflow-code test               运行测试
  loveflow-code memory             查看项目记忆
  loveflow-code workflow           工作流管理
  loveflow-code check              环境健康检查
  loveflow-code doctor             完整系统诊断
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Optional

# 确保项目模块可导入
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import typer
from cli.cli_logo import LOGO_MINI

app = typer.Typer(
    name="loveflow-code",
    help="LoveFlow Loop 2.0 — 全自主 AI 编程代理",
    add_completion=False,
    no_args_is_help=False,
)

# ============================================================================
# 全局回调：无参数时显示 Logo
# ============================================================================

@app.callback(invoke_without_command=True)
def show_logo(ctx: typer.Context):
    """无子命令时显示 Logo 和帮助"""
    if ctx.invoked_subcommand is None:
        print(LOGO_MINI)
        print("  Usage: loveflow-code [COMMAND] [OPTIONS]")
        print()
        print("  Commands:")
        print("    config             配置模型接入 (api_key + base_url + model)")
        print("    init [path]        初始化项目")
        print("    run  <requirement> 执行自主编码 Loop")
        print("    status             查看状态")
        print("    rollback [patch]   回滚变更")
        print("    test               运行测试")
        print("    memory             查看项目记忆")
        print("    workflow           工作流管理")
        print("    check              环境健康检查")
        print("    doctor             完整系统诊断")
        print()
        print("  Run 'loveflow-code config' to get started.")


# ============================================================================
# loveflow-code config
# ============================================================================

@app.command()
def config(
    path: str = typer.Option(".", "--path", "-p", help="项目路径"),
    global_: bool = typer.Option(False, "--global", "-g", help="保存为全局配置"),
):
    """交互式配置模型接入（api_key + base_url + model）"""
    from cli.cli_ui_renderer import UI
    from cli.cli_credential_manager import CredentialManager

    UI.banner()
    UI.header("🔧 模型接入配置（三项必填）")

    current = CredentialManager.load(path)
    default_key = current.get("api_key", "") or os.getenv("ANTHROPIC_API_KEY", "") or os.getenv("OPENAI_API_KEY", "")
    api_key = typer.prompt("API Key", default=default_key, show_default=False if default_key else True).strip()
    if not api_key:
        UI.error("API Key 不能为空")
        raise typer.Exit(1)

    UI.info("")
    UI.info("常用模型:")
    models = [
        ("claude-sonnet-4-20250514", "Claude Sonnet 4 (Anthropic)"),
        ("claude-opus-4-20250514", "Claude Opus 4 (Anthropic)"),
        ("claude-haiku-3-5-20241022", "Claude Haiku 3.5 (Anthropic)"),
        ("gpt-4o", "GPT-4o (OpenAI)"),
        ("gpt-4o-mini", "GPT-4o-mini (OpenAI)"),
        ("deepseek-chat", "DeepSeek V3"),
        ("deepseek-v4-pro", "DeepSeek V4 Pro"),
        ("gemini-2.0-flash", "Gemini 2.0 Flash"),
    ]
    for i, (mid, label) in enumerate(models, 1):
        UI.info(f"  {i}. {mid:<30} {label}")
    UI.info(f"  {len(models)+1}. 自定义")

    choice = typer.prompt("选择模型", default="1")
    try:
        idx = int(choice) - 1
        model = models[idx][0] if 0 <= idx < len(models) else typer.prompt(
            "模型名称", default=current.get("model", "claude-sonnet-4-20250514"))
    except ValueError:
        model = typer.prompt("模型名称", default=current.get("model", "claude-sonnet-4-20250514"))

    UI.info("")
    UI.info("Base URL（必填）:")
    url_map = {"claude": "https://api.anthropic.com", "gpt": "https://api.openai.com/v1",
               "deepseek": "https://api.deepseek.com/v1", "gemini": "https://generativelanguage.googleapis.com/v1beta/openai"}
    hint = next((u for kw, u in url_map.items() if kw in model.lower()), "")
    base_url = typer.prompt("Base URL", default=current.get("base_url", "") or hint).strip()
    if not base_url:
        UI.error("Base URL 不能为空")
        raise typer.Exit(1)

    cfg = {"api_key": api_key, "base_url": base_url, "model": model}
    CredentialManager.save(cfg, path, global_=global_)
    loc = f"~/.loveflow/config.json (全局)" if global_ else f"{Path(path).resolve() / '.loveflow' / 'config.json'}"
    UI.success(f"配置已保存 → {loc}")
    UI.info(f"  API Key:  {api_key[:12]}***")
    UI.info(f"  Base URL: {base_url}")
    UI.info(f"  Model:    {model}")


# ============================================================================
# loveflow-code init
# ============================================================================

@app.command()
def init(path: str = typer.Argument(".", help="项目路径")):
    """初始化项目（构建冷启动索引）"""
    from cli.cli_commands_init import run
    run(path)


# ============================================================================
# loveflow-code run
# ============================================================================

@app.command()
def run(
    requirement: str = typer.Argument(..., help="需求描述（自然语言）"),
    path: str = typer.Option(".", "--path", "-p", help="项目路径"),
    model: Optional[str] = typer.Option(None, "--model", "-m", help="覆盖配置文件中的模型"),
):
    """执行自主编码 Loop"""
    from cli.cli_commands_run import run as run_cmd
    sys.exit(run_cmd(requirement, path, model))


# ============================================================================
# loveflow-code status
# ============================================================================

@app.command()
def status(path: str = typer.Option(".", "--path", "-p", help="项目路径")):
    """查看 Loop 执行状态和配置"""
    from cli.cli_commands_status import run
    run(path)


# ============================================================================
# loveflow-code rollback
# ============================================================================

@app.command()
def rollback(
    patch_id: Optional[str] = typer.Argument(None, help="Patch ID（前缀匹配）"),
    path: str = typer.Option(".", "--path", "-p", help="项目路径"),
    all: bool = typer.Option(False, "--all", "-a", help="回滚所有变更"),
):
    """回滚变更（优先使用 undo patch）"""
    from cli.cli_commands_rollback import run
    sys.exit(run(path, patch_id, all) or 0)


# ============================================================================
# loveflow-code test
# ============================================================================

@app.command()
def test(path: str = typer.Option(".", "--path", "-p", help="项目路径"),
         language: str = typer.Option("python", "--lang", "-l", help="python / typescript")):
    """运行自动化测试"""
    from cli.cli_commands_test import run
    import asyncio
    asyncio.run(run(path, language))


# ============================================================================
# loveflow-code memory
# ============================================================================

@app.command()
def memory(path: str = typer.Option(".", "--path", "-p", help="项目路径")):
    """查看/管理 LoveFlow 项目记忆（.loveflow/LoveFlow.md）"""
    from core.core_memory_loveflow_md import LoveFlowMemory
    project_path = Path(path).resolve()
    mem = LoveFlowMemory(project_path)
    if not mem.exists:
        typer.echo("No LoveFlow memory yet. Run a Loop to create one.")
        return
    content = mem.read()
    typer.echo(f"📝 {project_path / '.loveflow' / 'LoveFlow.md'}")
    typer.echo(f"   Sessions: {mem.session_count}  ·  Updated: {mem.last_updated or 'unknown'}\n")
    typer.echo(content[:3000] if len(content) > 3000 else content)


# ============================================================================
# loveflow-code workflow
# ============================================================================

@app.command()
def workflow(
    action: str = typer.Argument("list", help="list / validate / convert / export / import"),
    path: str = typer.Option(".", "--path", "-p", help="项目路径"),
    file: Optional[str] = typer.Option(None, "--file", "-f", help="工作流 JSON 文件路径"),
):
    """工作流管理（V1.1 画布引擎）"""
    from core.core_workflow_graph_engine import WorkflowDAG, WorkflowToLoopConverter, list_templates, get_template
    project_path = Path(path).resolve()

    if action == "list":
        typer.echo("📦 官方工作流模板:"); typer.echo("─" * 50)
        for t in list_templates():
            typer.echo(f"  {t['id']:<12} {t['name']:<12} {t['desc']}")

    elif action == "export":
        dag = get_template(file or "standard")
        if dag is None: typer.echo(f"❌ 未知模板: {file}"); raise typer.Exit(1)
        (project_path / f"workflow_{file or 'standard'}.json").write_text(dag.to_json(), encoding="utf-8")
        typer.echo(f"✅ 已导出: workflow_{file or 'standard'}.json  ({len(dag.nodes)} 节点)")

    elif action == "validate":
        if not file: typer.echo("❌ 请指定 --file"); raise typer.Exit(1)
        fp = Path(file)
        if not fp.exists(): typer.echo(f"❌ 文件不存在: {file}"); raise typer.Exit(1)
        dag = WorkflowDAG.from_json(fp.read_text(encoding="utf-8"))
        issues = dag.validate()
        if not issues: typer.echo(f"✅ DAG 通过 ({len(dag.nodes)} 节点)")
        else:
            typer.echo(f"❌ {len(issues)} 个问题:")
            for i in issues: typer.echo(f"   - {i}")
            raise typer.Exit(1)

    elif action == "convert":
        if not file: typer.echo("❌ 请指定 --file"); raise typer.Exit(1)
        fp = Path(file)
        if not fp.exists(): typer.echo(f"❌ 文件不存在: {file}"); raise typer.Exit(1)
        dag = WorkflowDAG.from_json(fp.read_text(encoding="utf-8"))
        fixed = WorkflowToLoopConverter().convert(dag)
        import json as _json
        (fp.with_suffix(".loop.json")).write_text(_json.dumps(fixed, indent=2, ensure_ascii=False), encoding="utf-8")
        typer.echo(f"✅ 回滚转换完成  固定序列: {len(fixed['fixed_loop_sequence'])} 步")

    elif action == "import":
        dag = get_template(file or "standard")
        if dag is None: typer.echo(f"❌ 未知模板: {file}"); raise typer.Exit(1)
        wd = project_path / ".loveflow" / "workflows"; wd.mkdir(parents=True, exist_ok=True)
        (wd / f"{file or 'standard'}.json").write_text(dag.to_json(), encoding="utf-8")
        typer.echo(f"✅ 已导入: {file or 'standard'}")

    else:
        typer.echo(f"用法: loveflow-code workflow [list|validate|export|convert|import]")


# ============================================================================
# loveflow-code check / doctor
# ============================================================================

@app.command()
def check():
    """环境健康检查"""
    from cli.cli_installation_script import cmd_check
    sys.exit(cmd_check() or 0)


@app.command()
def doctor():
    """完整系统诊断（含模型连通性测试）"""
    from cli.cli_installation_script import cmd_doctor
    cmd_doctor()


def main():
    app()


if __name__ == "__main__":
    main()
