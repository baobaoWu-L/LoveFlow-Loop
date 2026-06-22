"""loveflow run — 执行自主编码 Loop"""

import asyncio
import time
from pathlib import Path

from .cli_ui_renderer import UI
from .cli_credential_manager import CredentialManager


def run(requirement: str, project_path: str | Path, model_override: str | None = None):
    project_path = Path(project_path).resolve()

    # 加载配置
    cfg = CredentialManager.load(project_path)
    if not cfg.get("api_key") or not cfg.get("base_url") or not cfg.get("model"):
        UI.error("LLM not configured. Run 'loveflow config' first.")
        return 1

    model = model_override or cfg["model"]
    UI.banner()
    UI.info(f"Project:     {project_path}")
    UI.info(f"Model:       {model}")
    UI.info(f"Base URL:    {cfg['base_url']}")
    UI.info(f"Requirement: {requirement[:100]}...")

    async def _run():
        from core.core_llm_gateway import LLMGateway
        from core.core_loop_orchestrator import LoopOrchestrator

        gateway = LLMGateway(api_key=cfg["api_key"], model=model, base_url=cfg["base_url"])
        orchestrator = LoopOrchestrator(project_root=project_path, gateway=gateway)

        start = time.monotonic()

        with UI.progress() as progress:
            t = progress.add_task(f"Running Loop...")
            result = await orchestrator.execute(requirement)
            progress.advance(t)

        UI.loop_result(result)
        UI.cost_dashboard(0, gateway.total_api_calls, gateway.total_cache_hits)

        if result.committed_files:
            UI.header("📁 Created/Modified Files")
            for f in result.committed_files:
                full = Path(project_path) / f
                size = full.stat().st_size if full.exists() else 0
                UI.success(f"  {f} ({size} bytes)")

        return 0 if result.success else 1

    return asyncio.run(_run())
