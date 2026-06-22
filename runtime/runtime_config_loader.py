"""
LoveFlow Loop 2.0 — 配置加载器
像 Claude Code 一样简单：从环境变量或配置文件读取 api_key + base_url + model。
优先级：环境变量 > .loveflow/config.json > .env > 默认值
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional


class LLMConfig:
    """LLM 接入配置 — 三项即可接入任意兼容模型"""

    def __init__(
        self,
        api_key: str,
        model: str = "claude-sonnet-4-20250514",
        base_url: Optional[str] = None,
    ):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url  # 用户必须配置

    def to_dict(self) -> dict:
        return {
            "api_key": self.api_key[:12] + "***",  # 脱敏显示
            "model": self.model,
            "base_url": self.base_url or "(auto-detect)",
        }

    @classmethod
    def from_dict(cls, data: dict) -> "LLMConfig":
        return cls(
            api_key=data["api_key"],
            model=data.get("model", "claude-sonnet-4-20250514"),
            base_url=data.get("base_url"),
        )


class ConfigLoader:
    """配置加载器 — 自动从多个来源加载

    优先级:
    1. 环境变量 (ANTHROPIC_API_KEY / OPENAI_API_KEY)
    2. .loveflow/config.json (项目级)
    3. .env 文件 (Pydantic Settings 自动加载)
    """

    def __init__(self, project_root: Optional[str | Path] = None):
        self.project_root = Path(project_root) if project_root else Path.cwd()

    def load_llm_config(self) -> LLMConfig:
        """加载 LLM 接入配置"""
        # 1. 尝试从环境变量加载
        api_key = os.getenv("ANTHROPIC_API_KEY") or os.getenv("OPENAI_API_KEY")
        base_url = os.getenv("ANTHROPIC_BASE_URL") or os.getenv("OPENAI_BASE_URL")
        model = os.getenv("LOVEFLOW_MODEL", "claude-sonnet-4-20250514")

        if api_key and base_url:
            return LLMConfig(
                api_key=api_key,
                model=model,
                base_url=base_url,
            )
        elif api_key and not base_url:
            raise ConfigError(
                "未找到 Base URL。请在 .env 中设置 ANTHROPIC_BASE_URL 或 OPENAI_BASE_URL。\n"
                "例如: ANTHROPIC_BASE_URL=https://api.deepseek.com/v1"
            )

        # 2. 尝试从 .loveflow/config.json 加载
        config_path = self.project_root / ".loveflow" / "config.json"
        if config_path.exists():
            try:
                data = json.loads(config_path.read_text())
                llm_cfg = data.get("llm", {})
                if llm_cfg.get("api_key"):
                    return LLMConfig.from_dict(llm_cfg)
            except Exception:
                pass

        # 3. 全局 .loveflow/config.json（用户目录）
        global_config = Path.home() / ".loveflow" / "config.json"
        if global_config.exists():
            try:
                data = json.loads(global_config.read_text())
                llm_cfg = data.get("llm", {})
                if llm_cfg.get("api_key"):
                    return LLMConfig.from_dict(llm_cfg)
            except Exception:
                pass

        raise ConfigError(
            "未找到 LLM 配置。请设置环境变量 ANTHROPIC_API_KEY 或 OPENAI_API_KEY，\n"
            "或在 .loveflow/config.json 中配置:\n"
            '  {"llm": {"api_key": "sk-...", "model": "claude-sonnet-4-20250514", "base_url": "https://..."}}\n'
            "CLI 用户可运行: loveflow config 来交互式配置"
        )

    def save_llm_config(self, config: LLMConfig, global_: bool = False):
        """保存 LLM 配置到文件"""
        if global_:
            config_dir = Path.home() / ".loveflow"
            config_dir.mkdir(parents=True, exist_ok=True)
            config_path = config_dir / "config.json"
        else:
            config_dir = self.project_root / ".loveflow"
            config_dir.mkdir(parents=True, exist_ok=True)
            config_path = config_dir / "config.json"

        # 保留已有配置，只更新 llm 部分
        existing = {}
        if config_path.exists():
            try:
                existing = json.loads(config_path.read_text())
            except Exception:
                pass

        existing["llm"] = {
            "api_key": config.api_key,
            "model": config.model,
            "base_url": config.base_url,
        }

        config_path.write_text(json.dumps(existing, indent=2, ensure_ascii=False))

    def get_security_policy(self):
        from configs.configs_security_policy import DEFAULT_SECURITY_POLICY
        return DEFAULT_SECURITY_POLICY

    def get_mutation_config(self):
        from configs.configs_mutation import DEFAULT_MUTATION_CONFIG
        return DEFAULT_MUTATION_CONFIG


class ConfigError(Exception):
    pass
