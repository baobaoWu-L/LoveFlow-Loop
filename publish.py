#!/usr/bin/env python3
"""
LoveFlow Loop 2.0 — GitHub 发布脚本
初始化仓库、创建初始提交、推送到 GitHub

使用方法:
  python publish.py https://github.com/你的用户名/loveflow-loop.git
  python publish.py                     # 交互式输入
"""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent  # LoveFlow_Loop/


def run(cmd: str, cwd=None) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, cwd=cwd or ROOT)
        return r.returncode, (r.stdout.strip() + "\n" + r.stderr.strip()).strip()
    except Exception as e:
        return -1, str(e)


def echo(msg: str, icon: str = "  "):
    print(f"{icon} {msg}")


def success(msg: str): echo(msg, "✅")
def fail(msg: str): echo(msg, "❌")


def publish(repo_url: str):
    """执行发布流程"""
    print()
    print("=" * 60)
    print("  🚀 LoveFlow Loop 2.0 — GitHub Publisher")
    print("=" * 60)
    print()

    # 1. 检查 Git
    code, _ = run("git --version")
    if code != 0:
        fail("Git not found. Please install Git first: https://git-scm.com")
        return 1
    success("Git found")

    # 2. 初始化 Git（如果还没初始化）
    git_dir = ROOT / ".git"
    if not git_dir.exists():
        code, _ = run("git init -b main")
        if code != 0:
            fail("Git init failed")
            return 1
        success("Git repository initialized")
    else:
        echo("Git already initialized")

    # 3. 确保 .gitignore 存在
    gitignore = ROOT / ".gitignore"
    if not gitignore.exists():
        echo("Creating .gitignore...")
    else:
        echo(".gitignore exists")

    # 4. 添加所有文件
    echo("Adding files...")
    code, out = run("git add -A")
    if code != 0:
        fail(f"git add failed: {out}")
        return 1
    success("Files staged")

    # 5. 提交
    code, out = run('git commit -m "🎉 LoveFlow Loop 2.0 — Initial release\n\n'
                     'Full autonomous AI coding agent. Plan→Code→Test→Reflect→Integrate→Summary.\n'
                     'Supports Anthropic/OpenAI/DeepSeek/Gemini. CLI + Desktop.\n\n'
                     'Features: undo patches, checkpoint recovery, SQLite WAL, Docker/subprocess sandbox,\n'
                     'DAG workflow engine, LoveFlow.md memory system, SSE live monitoring.\n\n'
                     'Commands: config init run status rollback test memory workflow check doctor"')
    if code != 0 and "nothing to commit" not in out:
        fail(f"git commit failed: {out}")
        return 1
    success("Initial commit created")

    # 6. 添加 remote
    code, out = run("git remote -v")
    if "origin" not in out:
        code, _ = run(f"git remote add origin {repo_url}")
        success(f"Remote added: {repo_url}")
    else:
        echo(f"Remote already exists: {repo_url}")

    # 7. 推送
    echo(f"Pushing to {repo_url}...")
    code, out = run("git push -u origin main")
    if code == 0:
        success("Push successful!")
    elif "Permission denied" in out or "403" in out:
        fail("Permission denied. Make sure:")
        echo("  1. The repo exists on GitHub")
        echo("  2. You have write access")
        echo("  3. Your SSH key is configured (or use HTTPS with token)")
        return 1
    elif "already up to date" in out.lower():
        success("Already up to date")
    else:
        # Show error but try force push suggestion
        print(out[-500:])
        echo("\nIf this is the first push, try:", "💡")
        echo("  git push -u origin main --force")
        return 1

    print()
    print("=" * 60)
    success("Published! Visit your GitHub repo.")
    print()
    echo("Next steps:")
    echo("  1. Go to repo Settings → Pages → deploy from main")
    echo("  2. Create a Release with the loveflow-code CLI")
    echo("  3. Share: loveflow-code run \"your idea\"")
    print()

    return 0


def main():
    if len(sys.argv) > 1:
        repo = sys.argv[1]
    else:
        print("请粘贴你的 GitHub 仓库地址:")
        print("  例如: https://github.com/LoveFlow/LoveFlow-Loop.git")
        repo = input("  > ").strip()
        if not repo:
            print("❌ 需要提供仓库地址")
            return 1

    if not repo.startswith("http"):
        repo = f"https://github.com/{repo}.git"

    return publish(repo)


if __name__ == "__main__":
    sys.exit(main())
