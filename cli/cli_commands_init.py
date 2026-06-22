"""loveflow init — 初始化项目"""

from pathlib import Path

from .cli_ui_renderer import UI
from .cli_credential_manager import CredentialManager


def run(project_path: str | Path):
    project_path = Path(project_path).resolve()
    UI.banner()
    UI.info(f"Project: {project_path}")

    # 1. 冷启动索引
    with UI.progress() as progress:
        task = progress.add_task("Building project skeleton index...")
        from core.core_tools_codebase_indexer import CodebaseIndexer
        indexer = CodebaseIndexer(project_path)
        skeleton = indexer.build_skeleton()
        progress.advance(task)

    # 2. 显示结果
    UI.table(
        ["Property", "Value"],
        [
            ["Project Type", skeleton.project_type],
            ["Languages", ", ".join(skeleton.languages)],
            ["Files Indexed", str(skeleton.total_files)],
            ["Entry Points", ", ".join(skeleton.entry_points) or "(none detected)"],
        ],
        "📦 Project Skeleton",
    )

    # 3. 依赖
    if skeleton.dependencies:
        for lang, deps in skeleton.dependencies.items():
            if deps:
                UI.tree({lang: deps}, f"📚 Dependencies ({lang})")

    # 4. 配置状态
    if CredentialManager.is_configured(project_path):
        UI.success("LLM configured — ready to run 'loveflow run <requirement>'")
    else:
        UI.warning("LLM not configured yet. Run 'loveflow config' first.")

    UI.info(f"Data directory: {project_path / '.loveflow'}")
    UI.success("Initialization complete")
