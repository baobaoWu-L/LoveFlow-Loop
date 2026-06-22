"""
LoveFlow Loop 2.0 — .env 配置模板
复制为 .env 填入你的配置，或运行: loveflow config

三项必填：
  api_key  — API 密钥
  base_url — API 端点地址
  model    — 模型名称
"""

# === 必填：API Key（二选一） ===
ANTHROPIC_API_KEY = "sk-ant-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
# OPENAI_API_KEY = "sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"

# === 必填：Base URL（注意带 /v1） ===
# Anthropic:   https://api.anthropic.com    （不带 /v1）
# OpenAI:      https://api.openai.com/v1
# DeepSeek:    https://api.deepseek.com/v1
# 中转/代理:   https://your-proxy.com/v1
# 本地模型:    http://localhost:11434/v1
ANTHROPIC_BASE_URL = "https://api.anthropic.com"
# OPENAI_BASE_URL = "https://api.openai.com/v1"

# === 必填：模型名称 ===
LOVEFLOW_MODEL = "claude-sonnet-4-20250514"

# === 搜索（可选） ===
# TAVILY_API_KEY = "tvly-..."
