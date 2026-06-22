#!/usr/bin/env python3
"""
LoveFlow Loop 2.0 — CLI 测试入口

用法:
  python tests/run_all_tests.py              # 运行全部测试
  python tests/run_all_tests.py gateway      # 仅测 Gateway 连通性
  python tests/run_all_tests.py sandbox      # 仅测沙箱安全基线
  python tests/run_all_tests.py checkpoint   # 仅测 Checkpoint 恢复
  python tests/run_all_tests.py stress       # 仅测写入队列压力
  python tests/run_all_tests.py loop         # 端到端 Loop 测试（需要 .env）
"""

import asyncio
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_dotenv():
    """加载 .env 到 os.environ（所有子进程自动继承）"""
    env_path = os.path.join(ROOT_DIR, ".env")
    if not os.path.exists(env_path):
        return

    loaded = 0
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip().strip('"').strip("'")
            if k and v and k not in os.environ:
                os.environ[k] = v
                loaded += 1

    if loaded:
        key = os.environ.get("ANTHROPIC_API_KEY", "") or os.environ.get("OPENAI_API_KEY", "")
        model = os.environ.get("LOVEFLOW_MODEL", "")
        base = os.environ.get("ANTHROPIC_BASE_URL", "") or os.environ.get("OPENAI_BASE_URL", "")
        print(f"📄 Loaded .env: {loaded} vars")
        if key:
            print(f"   API Key:  {key[:12]}***")
        if base:
            print(f"   Base URL: {base}")
        if model:
            print(f"   Model:    {model}")
        print()


# 启动时立即加载 .env
load_dotenv()


def banner(title: str):
    print()
    print("=" * 65)
    print(f"  {title}")
    print("=" * 65)
    print()


def run_gateway_test():
    """Gateway 连通性测试"""
    banner("🔌 LLM Gateway Connectivity Test")
    os.system(f"{sys.executable} {os.path.join(os.path.dirname(__file__), 'test_gateway_connectivity.py')}")


def run_sandbox_test():
    """沙箱安全基线测试"""
    banner("🔒 Sandbox Security Baseline Test")
    os.system(f"{sys.executable} {os.path.join(os.path.dirname(__file__), 'tests_sandbox_security_baseline.py')}")


def run_checkpoint_test():
    """Checkpoint 崩溃恢复测试"""
    banner("💾 Checkpoint Crash Recovery Test")
    os.system(f"{sys.executable} {os.path.join(os.path.dirname(__file__), 'tests_crash_checkpoint_recovery.py')}")


def run_stress_test():
    """SQLite 写入队列压力测试"""
    banner("⚡ SQLite Write Queue Stress Test")
    os.system(f"{sys.executable} {os.path.join(os.path.dirname(__file__), 'tests_stress_sqlite_write_queue.py')}")


def run_loop_e2e_test():
    """端到端 Loop 测试 — 在临时目录执行一次完整的 Plan→Code→Test→Reflect→Summary 流程"""
    banner("🔄 End-to-End Loop Test")

    import tempfile
    import shutil

    api_key = os.getenv("ANTHROPIC_API_KEY") or os.getenv("OPENAI_API_KEY")
    model = os.getenv("LOVEFLOW_MODEL", "claude-sonnet-4-20250514")

    if not api_key:
        print("❌ 未找到 API Key。请确保 .env 文件存在且包含 ANTHROPIC_API_KEY")
        return 1

    print(f"🤖 Model: {model}")
    print(f"🔑 API Key: {api_key[:12]}***")

    # 创建临时项目
    tmpdir = tempfile.mkdtemp(prefix="loveflow_e2e_")
    try:
        # 创建一个简单 Python 项目
        proj = os.path.join(tmpdir, "test_project")
        os.makedirs(proj)

        with open(os.path.join(proj, "main.py"), "w") as f:
            f.write("# Test project\n")

        print(f"📁 Test project: {proj}")
        print(f"📝 Requirement: 创建一个 greet(name) 函数，返回 'Hello, {name}!'")
        print()

        async def run_loop():
            from core.core_llm_gateway import LLMGateway
            from core.core_loop_orchestrator import LoopOrchestrator

            gateway = LLMGateway(api_key=api_key, model=model)
            orch = LoopOrchestrator(project_root=proj, gateway=gateway)

            print("🚀 Starting Loop execution...")
            start = time.monotonic()

            result = await orch.execute(
                "在 main.py 中添加一个 greet(name: str) -> str 函数，"
                "返回 f'Hello, {name}!'，并在文件底部添加 if __name__ == '__main__': 测试代码"
            )

            elapsed = time.monotonic() - start

            print()
            print("=" * 65)
            print("📊 Loop Execution Result")
            print("=" * 65)
            print(f"  Success:      {'✅ Yes' if result.success else '❌ No'}")
            print(f"  Steps:        {result.steps_completed}")
            print(f"  Duration:     {elapsed:.1f}s")
            print(f"  Test Pass:    {result.test_pass_rate * 100:.0f}%")
            print(f"  API Calls:    {gateway.total_api_calls}")
            print(f"  Cache Hits:   {gateway.total_cache_hits}")

            if result.summary_report:
                print(f"\n📋 Summary Report:")
                print(result.summary_report[:800])

            if result.error_message:
                print(f"\n❌ Errors: {result.error_message[:500]}")

            # 检查生成的文件
            print(f"\n📁 Generated files:")
            for f in os.listdir(proj):
                path = os.path.join(proj, f)
                size = os.path.getsize(path)
                print(f"  {f} ({size} bytes)")
                if f.endswith(".py"):
                    with open(path) as fh:
                        content = fh.read()
                        print(f"    Content preview: {content[:200]}...")

            return result.success

        success = asyncio.run(run_loop())
        return 0 if success else 1

    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def main():
    target = sys.argv[1] if len(sys.argv) > 1 else "all"

    print("🧪 LoveFlow Loop 2.0 — Test Suite")
    print(f"   Target: {target}")
    print(f"   Python: {sys.version}")

    all_start = time.monotonic()

    if target == "gateway":
        run_gateway_test()
    elif target == "sandbox":
        run_sandbox_test()
    elif target == "checkpoint":
        run_checkpoint_test()
    elif target == "stress":
        run_stress_test()
    elif target == "loop":
        run_loop_e2e_test()
    elif target == "all":
        print("\n📋 Running all tests...\n")

        results = {}

        # 1. Gateway（需要网络）
        print("[1/5]")
        run_gateway_test()

        # 2. Checkpoint（纯本地）
        print("[2/5]")
        run_checkpoint_test()

        # 3. Stress（纯本地）
        print("[3/5]")
        run_stress_test()

        # 4. Sandbox（纯本地）
        print("[4/5]")
        run_sandbox_test()

        # 5. Loop E2E（需要 API）
        print("[5/5]")
        run_loop_e2e_test()

        elapsed = time.monotonic() - all_start
        banner(f"✅ All tests completed in {elapsed:.0f}s")

    else:
        print(f"Unknown target: {target}")
        print("Usage: python tests/run_all_tests.py [gateway|sandbox|checkpoint|stress|loop|all]")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
