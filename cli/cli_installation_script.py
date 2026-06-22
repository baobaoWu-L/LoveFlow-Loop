#!/usr/bin/env python3
"""
LoveFlow Loop 2.0 — 一键安装脚本
支持: uv tool install / pip install / 环境健康检查

用法:
  python cli/cli_installation_script.py install    # 安装 loveflow
  python cli/cli_installation_script.py check      # 环境健康检查
  python cli/cli_installation_script.py doctor     # 完整诊断
"""

from __future__ import annotations

import os
import subprocess
import sys
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def echo(msg: str, icon: str = "  "):
    print(f"{icon} {msg}")


def success(msg: str):
    echo(msg, "✅")


def fail(msg: str):
    echo(msg, "❌")


def warn(msg: str):
    echo(msg, "⚠️ ")


def run_cmd(cmd: str, silent: bool = False) -> tuple[int, str]:
    """运行 shell 命令"""
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=120)
        return r.returncode, (r.stdout.strip() + "\n" + r.stderr.strip()).strip()
    except subprocess.TimeoutExpired:
        return -1, "Command timed out"
    except FileNotFoundError:
        return -1, f"Command not found: {cmd.split()[0]}"


def check_python():
    """Python 版本检查"""
    v = sys.version_info
    if v < (3, 11):
        fail(f"Python {v.major}.{v.minor} — 需要 3.11+")
        return False
    success(f"Python {v.major}.{v.minor}.{v.micro}")
    return True


def check_dependencies():
    """依赖检查"""
    deps = {
        "pydantic": "pydantic",
        "httpx": "httpx",
        "openai": "openai",
        "anthropic": "anthropic",
        "typer": "typer",
    }
    all_ok = True
    for mod, pkg in deps.items():
        try:
            __import__(mod)
            success(mod)
        except ImportError:
            fail(f"{mod} — pip install {pkg}")
            all_ok = False

    # 可选
    for mod in ("rich",):
        try:
            __import__(mod)
            success(f"{mod} (optional)")
        except ImportError:
            warn(f"{mod} (optional, for better output)")

    return all_ok


def check_docker():
    """Docker 检查"""
    ok = os.system("docker info > /dev/null 2>&1") == 0
    if ok:
        success("Docker available")
    else:
        warn("Docker not available — sandbox will fall back to subprocess mode")
    return ok


def check_config():
    """配置检查"""
    from cli.cli_credential_manager import CredentialManager
    cfg = CredentialManager.load()
    if cfg.get("api_key"):
        success(f"API Key: {cfg['api_key'][:12]}***")
    else:
        fail("API Key not configured — run: loveflow config")
    if cfg.get("base_url"):
        success(f"Base URL: {cfg['base_url']}")
    else:
        fail("Base URL not configured")
    if cfg.get("model"):
        success(f"Model: {cfg['model']}")
    else:
        fail("Model not configured")
    return bool(cfg.get("api_key") and cfg.get("base_url") and cfg.get("model"))


def check_network():
    """网络连通性检查"""
    import urllib.request
    try:
        urllib.request.urlopen("https://api.deepseek.com/v1/models", timeout=5)
        success("Network: OK (api.deepseek.com reachable)")
        return True
    except Exception as e:
        warn(f"Network check failed: {e}")
        return False


def cmd_check():
    """loveflow check — 环境健康检查"""
    print()
    print("=" * 50)
    print("  LoveFlow Loop 2.0 — Environment Check")
    print("=" * 50)
    print()

    results = {
        "Python": check_python(),
        "Dependencies": check_dependencies(),
        "Docker": check_docker(),
        "Configuration": check_config(),
        "Network": check_network(),
    }

    print()
    print("=" * 50)
    passed = sum(results.values())
    total = len(results)
    print(f"  Results: {passed}/{total} checks passed")
    if passed == total:
        print("  ✅ All systems go!")
    else:
        print("  ❌ Some checks failed — see above")
    print()
    return passed == total


def cmd_doctor():
    """loveflow doctor — 完整诊断"""
    import platform
    print()
    print("=" * 60)
    print("  LoveFlow Loop 2.0 — System Doctor")
    print("=" * 60)
    print()

    echo(f"OS:      {platform.system()} {platform.release()}")
    echo(f"Arch:    {platform.machine()}")
    echo(f"Python:  {sys.version}")
    echo(f"pip:     {shutil.which('pip') or 'N/A'}")
    echo(f"docker:  {shutil.which('docker') or 'N/A'}")
    echo(f"git:     {shutil.which('git') or 'N/A'}")
    echo(f"node:    {shutil.which('node') or 'N/A'}")
    echo(f"npm:     {shutil.which('npm') or 'N/A'}")
    echo(f"uv:      {shutil.which('uv') or 'N/A'}")

    print()
    cmd_check()

    # 模型连通性测试
    from cli.cli_credential_manager import CredentialManager
    cfg = CredentialManager.load()
    if cfg.get("api_key") and cfg.get("base_url"):
        print()
        print("=" * 60)
        print("  Model Connectivity Test")
        print("=" * 60)
        print()

        import json, urllib.request
        try:
            url = cfg["base_url"].rstrip("/") + "/chat/completions"
            data = json.dumps({
                "model": cfg["model"],
                "messages": [{"role": "user", "content": "回复：OK"}],
                "max_tokens": 10,
            }).encode()
            req = urllib.request.Request(url, data=data, headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {cfg['api_key']}",
            })
            resp = urllib.request.urlopen(req, timeout=15)
            result = json.loads(resp.read())
            content = result["choices"][0]["message"]["content"]
            success(f"Model {cfg['model']} responds: {content}")
        except Exception as e:
            fail(f"Model test failed: {e}")


def cmd_install():
    """loveflow install — 安装依赖并配置 PATH"""
    print()
    print("=" * 50)
    print("  Installing LoveFlow Loop 2.0")
    print("=" * 50)
    print()

    # 1. 安装依赖
    echo("Installing Python dependencies...")
    deps = "pydantic pydantic-settings httpx openai anthropic typer rich"
    code, out = run_cmd(f"{sys.executable} -m pip install {deps} --break-system-packages --quiet")
    if code == 0:
        success("Dependencies installed")
    else:
        fail(f"Dependency install failed:\n{out[-200:]}")

    # 2. 提示配置
    print()
    echo("Next steps:")
    echo("  1.  loveflow config    # 配置 API Key + Base URL + Model")
    echo("  2.  loveflow check     # 环境健康检查")
    echo("  3.  loveflow init      # 在项目中初始化")
    echo("  4.  loveflow run       # 开始编码")
    print()

    # 3. 创建别名提示
    if sys.platform == "win32":
        echo("Windows: 添加别名到 PowerShell profile:")
        echo('  echo \'function loveflow { python "D:\\LoveFlow_Loop\\cli\\cli_main.py" $args }\' >> $PROFILE')
    else:
        echo("Linux/macOS: 添加别名:")
        echo("  alias loveflow='python /path/to/LoveFlow_Loop/cli/cli_main.py'")
        echo("  或使用 uv tool install")


def main():
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python cli/cli_installation_script.py install   # 安装依赖")
        print("  python cli/cli_installation_script.py check     # 环境检查")
        print("  python cli/cli_installation_script.py doctor    # 完整诊断")
        return 1

    cmd = sys.argv[1]
    if cmd == "install":
        cmd_install()
    elif cmd == "check":
        ok = cmd_check()
        return 0 if ok else 1
    elif cmd == "doctor":
        cmd_doctor()
    else:
        print(f"Unknown command: {cmd}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
