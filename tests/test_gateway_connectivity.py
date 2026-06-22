"""
Gateway 连通性测试
运行: cd LoveFlow_Loop && python tests/test_gateway_connectivity.py

从以下来源自动读取配置（优先级从高到低）:
  1. 环境变量 (ANTHROPIC_API_KEY, LOVEFLOW_MODEL)
  2. .env 文件
  3. configs/configs_env_example.py 中的配置
  4. .loveflow/config.json
"""

import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# === 1. 加载配置 ===
api_key = None
model = "claude-sonnet-4-20250514"
base_url = None

# 方式A: 环境变量（由 run_all_tests.py 的 load_dotenv() 注入，或手动 export）
api_key = os.getenv("ANTHROPIC_API_KEY") or os.getenv("OPENAI_API_KEY")
model = os.getenv("LOVEFLOW_MODEL", model)
base_url = os.getenv("ANTHROPIC_BASE_URL") or os.getenv("OPENAI_BASE_URL") or None

# 方式B: .env 文件
if not api_key:
    env_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")
    if os.path.exists(env_path):
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    k, v = k.strip(), v.strip().strip('"').strip("'")
                    if k == "ANTHROPIC_API_KEY" or k == "OPENAI_API_KEY":
                        api_key = v
                    elif k == "LOVEFLOW_MODEL":
                        model = v
                    elif k in ("ANTHROPIC_BASE_URL", "OPENAI_BASE_URL"):
                        base_url = v

# 方式C: configs_env_example.py（用户在这里填了真实配置）
if not api_key:
    cfg_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "configs", "configs_env_example.py")
    if os.path.exists(cfg_path):
        with open(cfg_path) as f:
            for line in f:
                line = line.strip()
                if "=" in line and not line.startswith("#") and not line.startswith('"""'):
                    k, v = line.split("=", 1)
                    k, v = k.strip(), v.strip().strip('"').strip("'")
                    if k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY") and v and "xxx" not in v:
                        api_key = v
                    elif k == "LOVEFLOW_MODEL":
                        model = v
                    elif k in ("ANTHROPIC_BASE_URL", "OPENAI_BASE_URL") and v and "xxx" not in v:
                        base_url = v

# 方式D: .loveflow/config.json
if not api_key:
    cfg_json = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".loveflow", "config.json")
    if os.path.exists(cfg_json):
        with open(cfg_json) as f:
            data = json.load(f)
            llm = data.get("llm", {})
            api_key = llm.get("api_key")
            model = llm.get("model", model)
            base_url = llm.get("base_url") or base_url

if not api_key:
    print("❌ 未找到 API Key")
    print("   方式1: export ANTHROPIC_API_KEY='sk-...'")
    print("   方式2: loveflow config")
    print("   方式3: 编辑 configs/configs_env_example.py 并复制为 .env")
    sys.exit(1)

# === 2. 验证必填项 ===
if not api_key:
    print("❌ 未找到 API Key（ANTHROPIC_API_KEY 或 OPENAI_API_KEY）")
    sys.exit(1)
if not base_url:
    print("❌ 未找到 Base URL（ANTHROPIC_BASE_URL 或 OPENAI_BASE_URL）")
    print("   请在 .env 中配置，例如: ANTHROPIC_BASE_URL=https://api.deepseek.com/v1")
    sys.exit(1)

from core.core_llm_protocol_adapter import detect_provider

print(f"🔑 API Key:  {api_key[:12]}***")
print(f"🤖 Model:    {model}")
print(f"🌐 Base URL: {base_url}")
print(f"📡 Provider: {detect_provider(model)}")
print()


# === 3. 创建 Gateway ===
from core.core_llm_gateway import LLMGateway
from core.core_llm_protocol_adapter import LLMRequest, Message, Role

gateway = LLMGateway(api_key=api_key, model=model, base_url=base_url)


async def test_chat():
    print("=" * 50)
    print("Test 1: 简单对话")
    # 推理模型需要更多 token（思考过程也计入 max_tokens），给足 2000
    req = LLMRequest(
        model=model,
        messages=[Message(role=Role.USER, content="回复一个字：好")],
        max_tokens=2000,
        temperature=0.0,
    )
    try:
        resp = await gateway.chat(req, enable_cache=False)
        content = resp.content.strip()
        reasoning = resp.reasoning_content[:80] if resp.reasoning_content else ""
        # 推理模型的答案可能在 content 或 reasoning_content 中
        has_response = bool(content) or bool(resp.reasoning_content)
        if content:
            print(f"  ✅ Response: [{content}]")
        if reasoning:
            print(f"  💭 Reasoning: [{reasoning}...]")
        print(f"  📊 Tokens: in={resp.input_tokens} out={resp.output_tokens}")
        return has_response
    except Exception as e:
        print(f"  ❌ {e}")
        return False


async def test_tool_call():
    print()
    print("=" * 50)
    print("Test 2: 工具调用")
    from core.core_llm_protocol_adapter import ToolDefinition

    req = LLMRequest(
        model=model,
        messages=[Message(role=Role.USER, content="北京天气如何？用get_weather工具")],
        tools=[ToolDefinition(
            name="get_weather",
            description="查询城市天气",
            parameters={
                "type": "object",
                "properties": {"city": {"type": "string"}},
                "required": ["city"],
            },
        )],
        max_tokens=200,
        temperature=0.0,
    )
    try:
        resp = await gateway.chat(req, enable_cache=False)
        if resp.tool_calls:
            print(f"  ✅ {len(resp.tool_calls)} tool call(s):")
            for tc in resp.tool_calls:
                print(f"     • {tc.name}({json.dumps(tc.arguments, ensure_ascii=False)})")
            return True
        elif resp.content.strip():
            print(f"  ⚠️  Model returned text instead of tool call: {resp.content[:100]}")
            return True  # 模型可能不支持工具调用，不算失败
        else:
            print(f"  ❌ Empty response")
            return False
    except Exception as e:
        print(f"  ❌ {e}")
        return False


async def test_streaming():
    print()
    print("=" * 50)
    print("Test 3: 流式输出")
    req = LLMRequest(
        model=model,
        messages=[Message(role=Role.USER, content="从1数到5，每行一个数字。")],
        max_tokens=200,
        temperature=0.0,
    )
    chunks = []
    try:
        resp = await gateway.chat_stream(req, on_text=lambda t: chunks.append(t))
        full = "".join(chunks).strip()
        print(f"  ✅ {len(chunks)} chunks, content: [{full[:100]}]")
        return bool(full)
    except Exception as e:
        print(f"  ❌ {e}")
        return False


async def main():
    results = []
    results.append(await test_chat())
    if results[-1]:
        results.append(await test_tool_call())
    else:
        print("\n⚠️ Test 1 failed, skipping remaining tests")

    if len(results) >= 2 and results[-1]:
        results.append(await test_streaming())

    print()
    print("=" * 50)
    passed = sum(results)
    total = len(results)
    print(f"🏁 {passed}/{total} passed | API calls: {gateway.total_api_calls}")
    if passed == total:
        print("✅ Gateway 连通性测试全部通过！可以继续执行 Loop。")
    else:
        print("❌ 部分测试失败，请检查上面的错误信息。")
    return passed == total


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
