"""loveflow status — 查看 Loop 执行状态和配置"""

import json
import time
from pathlib import Path

from .cli_ui_renderer import UI
from .cli_credential_manager import CredentialManager


def run(project_path: str | Path):
    project_path = Path(project_path).resolve()
    UI.banner()

    # LLM 配置
    UI.header("🔧 LLM Configuration")
    cfg = CredentialManager.load(project_path)
    if cfg:
        UI.table(
            ["Setting", "Value"],
            [
                ["API Key", cfg["api_key"][:12] + "***"],
                ["Base URL", cfg["base_url"]],
                ["Model", cfg["model"]],
            ],
        )
    else:
        UI.warning("Not configured — run 'loveflow config'")

    # 项目信息
    loveflow_dir = project_path / ".loveflow"
    if not loveflow_dir.exists():
        UI.info("No active session — run 'loveflow init' first")
        return

    # 列出 sessions
    projects_dir = loveflow_dir / "projects"
    if projects_dir.exists():
        sessions = sorted(projects_dir.glob("*_*"), reverse=True)
        if sessions:
            UI.header("📜 Recent Sessions")
            rows = []
            for s_dir in sessions[:10]:
                state_file = s_dir / "state.db"
                ckpt_dir = s_dir / "checkpoints"
                rows.append([
                    s_dir.name,
                    f"{len(list(ckpt_dir.glob('ckpt_*.json'))) if ckpt_dir.exists() else 0} checkpoints",
                    "DB exists" if state_file.exists() else "no DB",
                ])
            UI.table(["Session ID", "Checkpoints", "DB"], rows)
        else:
            UI.info("No sessions yet")

    # 暂存区
    staging = project_path / ".agent" / "staging"
    if staging.exists():
        staged_files = list(staging.rglob("*"))
        if staged_files:
            UI.header("📝 Staging Area")
            for f in staged_files[:10]:
                if f.is_file():
                    UI.info(str(f.relative_to(staging)))
            if len(staged_files) > 10:
                UI.info(f"... and {len(staged_files)-10} more files")

    UI.success("Status check complete")
