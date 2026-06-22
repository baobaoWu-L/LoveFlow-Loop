"""CLI 凭证管理 — 读取/验证/保存 .loveflow/config.json"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Optional


class CredentialManager:
    """从 .loveflow/config.json 或 .env 读取 LLM 配置"""

    @staticmethod
    def load(project_root: Optional[str | Path] = None) -> dict:
        """加载凭据，返回 {"api_key": ..., "base_url": ..., "model": ...}"""
        # 1. 环境变量
        key = os.getenv("ANTHROPIC_API_KEY") or os.getenv("OPENAI_API_KEY")
        base = os.getenv("ANTHROPIC_BASE_URL") or os.getenv("OPENAI_BASE_URL")
        model = os.getenv("LOVEFLOW_MODEL")
        if key and base and model:
            return {"api_key": key, "base_url": base, "model": model}

        # 2. .env（运行目录下）
        env_path = Path(".env")
        if env_path.exists():
            key, base, model = CredentialManager._parse_env(env_path)
            if key and base and model:
                return {"api_key": key, "base_url": base, "model": model}

        # 3. .loveflow/config.json
        if project_root:
            cfg = Path(project_root) / ".loveflow" / "config.json"
            if cfg.exists():
                data = json.loads(cfg.read_text())
                llm = data.get("llm", {})
                if llm.get("api_key") and llm.get("base_url") and llm.get("model"):
                    return llm

        # 4. 全局 ~/.loveflow/config.json
        cfg = Path.home() / ".loveflow" / "config.json"
        if cfg.exists():
            data = json.loads(cfg.read_text())
            llm = data.get("llm", {})
            if llm.get("api_key") and llm.get("base_url") and llm.get("model"):
                return llm

        return {}

    @staticmethod
    def save(config: dict, project_root: Optional[str | Path] = None, global_: bool = False):
        """保存到 config.json"""
        if global_:
            d = Path.home() / ".loveflow"
        elif project_root:
            d = Path(project_root) / ".loveflow"
        else:
            d = Path(".loveflow")
        d.mkdir(parents=True, exist_ok=True)

        cfg = d / "config.json"
        existing = {}
        if cfg.exists():
            try:
                existing = json.loads(cfg.read_text())
            except Exception:
                pass
        existing["llm"] = {
            "api_key": config["api_key"],
            "base_url": config["base_url"],
            "model": config["model"],
        }
        cfg.write_text(json.dumps(existing, indent=2, ensure_ascii=False))

    @staticmethod
    def is_configured(project_root: Optional[str | Path] = None) -> bool:
        c = CredentialManager.load(project_root)
        return bool(c.get("api_key") and c.get("base_url") and c.get("model"))

    @staticmethod
    def _parse_env(env_path: Path) -> tuple:
        key = base = model = ""
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    k, v = k.strip(), v.strip().strip('"').strip("'")
                    if k == "ANTHROPIC_API_KEY" or k == "OPENAI_API_KEY":
                        key = v
                    elif k == "ANTHROPIC_BASE_URL" or k == "OPENAI_BASE_URL":
                        base = v
                    elif k == "LOVEFLOW_MODEL":
                        model = v
        return key, base, model

    @staticmethod
    def install_check() -> dict:
        """环境健康检查，返回 {ok: bool, issues: [...], warnings: [...]}"""
        issues = []
        warnings = []

        # Python 版本
        if sys.version_info < (3, 11):
            issues.append(f"Python 3.11+ required (current: {sys.version})")

        # 依赖检查
        for mod, name in [("pydantic", "pydantic"), ("httpx", "httpx"), ("openai", "openai"), ("anthropic", "anthropic")]:
            try:
                __import__(mod)
            except ImportError:
                issues.append(f"Missing dependency: pip install {name}")

        try:
            __import__("rich")
        except ImportError:
            warnings.append("pip install rich  (optional, for better CLI output)")

        # Docker 检查
        if os.system("docker info > /dev/null 2>&1") != 0:
            warnings.append("Docker not available (sandbox will use subprocess mode)")

        # 配置检查
        cfg = CredentialManager.load()
        if not cfg.get("api_key"):
            issues.append("API Key not configured — run: loveflow config")
        if not cfg.get("base_url"):
            issues.append("Base URL not configured — run: loveflow config")
        if not cfg.get("model"):
            issues.append("Model not configured — run: loveflow config")

        return {
            "ok": len(issues) == 0,
            "issues": issues,
            "warnings": warnings,
        }
