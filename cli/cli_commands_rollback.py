"""loveflow rollback — 回滚变更（优先使用 undo patch）"""

from pathlib import Path
from typing import Optional

from .cli_ui_renderer import UI


def run(project_path: str | Path, patch_id: Optional[str] = None, rollback_all: bool = False):
    project_path = Path(project_path).resolve()
    UI.banner()
    UI.info(f"Project: {project_path}")

    from core.core_tools_file_operations import UndoPatchManager, StagingArea

    staging = StagingArea(project_path)
    manager = UndoPatchManager(project_path)

    # 检查暂存区
    staged = staging.list_staged()
    if staged:
        UI.warning(f"Staging area has {len(staged)} uncommitted files")
        for f in staged:
            UI.info(f"  {f}")
        UI.info("Use 'loveflow rollback --all' to discard")

    if rollback_all:
        # 清理暂存区
        staging.rollback_all()
        # 回滚所有已提交的变更
        count = manager.apply_undo_all()
        UI.success(f"Rolled back all changes ({count} operations)")
        return

    if patch_id:
        # 精确回滚
        patches = manager.export_patches()
        matching = [p for p in patches if p.get("patch_id", "").startswith(patch_id)]
        if not matching:
            UI.error(f"No patch found matching '{patch_id}'")
            return 1

        for patch_data in sorted(matching, key=lambda p: p.get("timestamp", 0), reverse=True):
            UI.info(f"Rolling back: {patch_data.get('file_path')} ({patch_data.get('operation')})")
            manager.apply_undo(patch_data["patch_id"])

        UI.success(f"Rolled back {len(matching)} patch(es)")
        return

    # 展示可用的 patches
    patches = manager.export_patches()
    if not patches:
        UI.info("No undo patches available.")
        UI.info("Patches are created automatically when files are modified during a Loop run.")
        return

    UI.header("📋 Available Undo Patches")
    rows = []
    for p in sorted(patches, key=lambda x: x.get("timestamp", 0), reverse=True)[:20]:
        ts = p.get("timestamp", 0)
        from datetime import datetime
        time_str = datetime.fromtimestamp(ts).strftime("%m-%d %H:%M")
        rows.append([
            p.get("patch_id", "")[:12],
            p.get("file_path", ""),
            p.get("operation", ""),
            time_str,
        ])
    UI.table(["Patch ID", "File", "Operation", "Time"], rows, "Recent Changes")

    UI.info("Usage: loveflow rollback <patch_id>   or  loveflow rollback --all")
