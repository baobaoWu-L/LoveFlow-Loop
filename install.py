#!/usr/bin/env python3
"""
LoveFlow Loop 2.0 — 一键安装脚本
安装 loveflow-code 到系统 PATH

Linux/macOS:
  python3 install.py
  # 或
  chmod +x install.py && ./install.py

Windows:
  python install.py
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PLATFORM = sys.platform  # 'win32' | 'darwin' | 'linux'


def echo(msg: str, icon: str = "  "):
    print(f"{icon} {msg}")


def success(msg: str): echo(msg, "✅")
def fail(msg: str): echo(msg, "❌")
def warn(msg: str): echo(msg, "⚠️ ")
def step(n: int, msg: str): echo(f"[{n}/4] {msg}", "🔹")


# ========================================================================


def install_dependencies() -> bool:
    """安装 Python 依赖"""
    step(1, "Installing Python dependencies...")
    deps = "pydantic pydantic-settings httpx openai anthropic typer rich"
    try:
        subprocess.run(
            [sys.executable, "-m", "pip", "install"] + deps.split()
            + ["--break-system-packages", "--quiet"],
            check=True, capture_output=True,
        )
        success("Dependencies installed")
        return True
    except subprocess.CalledProcessError as e:
        fail(f"Dependency install failed")
        echo(e.stderr.decode()[-300:] if e.stderr else str(e))
        return False


def create_entry_point() -> bool:
    """创建 loveflow-code 可执行入口"""
    step(2, "Creating loveflow-code entry point...")

    if PLATFORM == "win32":
        return _install_windows()
    else:
        return _install_unix()


def _install_windows() -> bool:
    """Windows: 创建 .bat 脚本并放入 PATH"""
    # 方法1: pip install -e . (推荐)
    try:
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "-e", str(ROOT), "--break-system-packages", "--quiet"],
            check=True, capture_output=True,
        )
        r = subprocess.run([sys.executable, "-m", "pip", "show", "loveflow-loop"],
                          capture_output=True, text=True)
        if r.returncode == 0:
            success("loveflow-code installed via pip")
            echo("  Now run: loveflow-code")
            return True
    except subprocess.CalledProcessError:
        pass

    # 方法2: 手动创建 bat
    bat_path = Path(os.path.expandvars("%USERPROFILE%")) / "loveflow-code.bat"
    python_path = sys.executable
    cli_path = ROOT / "cli" / "cli_main.py"
    content = f'@echo off\n"{python_path}" "{cli_path}" %*'
    bat_path.write_text(content)
    echo(f"  Created: {bat_path}")
    success("loveflow-code.bat created")
    echo("  Add it to PATH or copy to C:\\Windows\\System32\\")
    return True


def _install_unix() -> bool:
    """Linux/macOS: pip install -e ."""
    try:
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "-e", str(ROOT), "--break-system-packages", "--quiet"],
            check=True, capture_output=True,
        )
        success("loveflow-code installed")
        echo("  Run: loveflow-code")
        return True
    except subprocess.CalledProcessError:
        # fallback: 创建 shell 别名
        fail("pip install failed, creating shell alias instead...")
        shell_rc = Path.home() / (".zshrc" if "zsh" in os.environ.get("SHELL", "") else ".bashrc")
        alias_cmd = f"\n# LoveFlow Loop\nalias loveflow-code='{sys.executable} {ROOT / 'cli' / 'cli_main.py'}'\n"
        with open(shell_rc, "a") as f:
            f.write(alias_cmd)
        success(f"Added alias to {shell_rc}")
        echo("  Run: source ~/.bashrc   then: loveflow-code")
        return True


def verify_installation() -> bool:
    """验证安装"""
    step(3, "Verifying installation...")
    try:
        r = subprocess.run(
            [sys.executable, str(ROOT / "cli" / "cli_main.py"), "--help"],
            capture_output=True, text=True,
        )
        if r.returncode == 0:
            success("loveflow-code CLI works")
            return True
    except Exception:
        pass
    fail("Verification failed")
    return False


def print_next_steps():
    """打印后续步骤"""
    step(4, "Next steps")
    print()
    echo("  loveflow-code config     # 配置 API Key + Base URL + Model")
    echo("  loveflow-code init       # 初始化项目")
    echo("  loveflow-code run \"需求\" # 开始编码")
    echo("  loveflow-code doctor     # 系统诊断")
    print()
    echo("CLI commands:", "⭐")
    echo("  config  init  run  status  rollback  test  memory  workflow  check  doctor")
    print()


# ========================================================================


def main():
    print()
    print("┌" + "─" * 58 + "┐")
    print("│  🤖 LoveFlow Loop 2.0 — Installer" + " " * 25 + "│")
    print("│  loveflow-code CLI · 全自主AI编程代理" + " " * 22 + "│")
    print("└" + "─" * 58 + "┘")
    print()

    ok = True
    ok &= install_dependencies()
    if ok:
        ok &= create_entry_point()
    if ok:
        ok &= verify_installation()
    print_next_steps()

    if ok:
        success("Installation complete! Run 'loveflow-code' to start.")
    else:
        fail("Installation had issues. See above.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
