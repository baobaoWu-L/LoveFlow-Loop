"""
模型参数配置 — 预设模型、自动协议识别、参数默认值
"""

from pydantic import BaseModel, Field


class ModelSettings(BaseModel):
    model_id: str
    provider: str              # "anthropic" | "openai"
    max_tokens: int = 8192
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    top_p: float = Field(default=1.0, ge=0.0, le=1.0)
    context_window: int = 200000
    supports_streaming: bool = True
    supports_tools: bool = True


# === 预设 ===

CLAUDE_SONNET = ModelSettings(model_id="claude-sonnet-4-20250514", provider="anthropic")
CLAUDE_OPUS = ModelSettings(model_id="claude-opus-4-20250514", provider="anthropic")
CLAUDE_HAIKU = ModelSettings(model_id="claude-haiku-3-5-20241022", provider="anthropic", max_tokens=4096)
GPT4O = ModelSettings(model_id="gpt-4o", provider="openai", max_tokens=4096, context_window=128000)
GPT4O_MINI = ModelSettings(model_id="gpt-4o-mini", provider="openai", max_tokens=4096, context_window=128000)
DEEPSEEK_V3 = ModelSettings(model_id="deepseek-chat", provider="openai", max_tokens=4096, context_window=65536)
DEEPSEEK_V4 = ModelSettings(model_id="deepseek-v4-pro", provider="openai", max_tokens=8192, context_window=131072)  # 推理模型，需要更多 token
GEMINI_FLASH = ModelSettings(model_id="gemini-2.0-flash", provider="openai", max_tokens=4096, context_window=1048576)

# === 注册表 ===

MODEL_REGISTRY: dict[str, ModelSettings] = {
    "claude-sonnet-4-20250514": CLAUDE_SONNET,
    "claude-opus-4-20250514": CLAUDE_OPUS,
    "claude-haiku-3-5-20241022": CLAUDE_HAIKU,
    "gpt-4o": GPT4O,
    "gpt-4o-mini": GPT4O_MINI,
    "deepseek-chat": DEEPSEEK_V3,
    "deepseek-v4-pro": DEEPSEEK_V4,
    "gemini-2.0-flash": GEMINI_FLASH,
}


def get_model_settings(model_id: str) -> ModelSettings:
    """获取模型预设，未注册的返回安全默认值（兼容 OpenAI 协议）"""
    if model_id in MODEL_REGISTRY:
        return MODEL_REGISTRY[model_id]
    return ModelSettings(model_id=model_id, provider="openai", max_tokens=4096)
