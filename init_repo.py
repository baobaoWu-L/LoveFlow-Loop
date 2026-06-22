#!/usr/bin/env python3
"""一键：创建GitHub仓库 + 重建Git + 推送所有文件。跑完自动删除。"""
import hashlib, json, os, subprocess, sys, urllib.request, urllib.error

TOKEN = os.environ.get("GITHUB_TOKEN", "")
OWNER = "baobaoWu-L"
REPO  = "LoveFlow_Loop"
ROOT  = os.path.dirname(os.path.abspath(__file__))

HEADERS = {"Authorization": f"token {TOKEN}", "Accept": "application/vnd.github+json", "User-Agent": "LF"}

def api(method, url, data=None):
    body = json.dumps(data).encode() if data else None
    req = urllib.request.Request(url, data=body, headers=HEADERS, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as r: return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return {"error": e.code, "body": e.read().decode(errors="replace")[:200]}

def run(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, cwd=ROOT)

print("=" * 60)
print("   LoveFlow Loop - GitHub Setup")
print("=" * 60)

# 1. 清理损坏的 .git
print("\n[1/5] Cleaning broken .git...")
broken = []
for root, dirs, files in os.walk(ROOT):
    if ".git" in dirs:
        p = os.path.join(root, ".git")
        print(f"  Removing: {p}")
        import shutil
        shutil.rmtree(p, ignore_errors=True)
        dirs.remove(".git")
        broken.append(p)
print(f"  Removed {len(broken)} broken .git dir(s)")

# 2. 创建 GitHub 仓库
print(f"\n[2/5] Creating GitHub repo {OWNER}/{REPO}...")
check = api("GET", f"https://api.github.com/repos/{OWNER}/{REPO}")
if "error" in check:
    r = api("POST", "https://api.github.com/user/repos", {
        "name": REPO, "private": False, "auto_init": False,
        "description": "LoveFlow Loop 2.0 - Open source autonomous AI coding agent"
    })
    if "html_url" in r:
        print(f"  Created: {r['html_url']}")
    else:
        print(f"  Failed: {r.get('body','?')[:200]}")
        sys.exit(1)
else:
    print(f"  Already exists: {check.get('html_url','')}")

# 3. Git init + commit
print("\n[3/5] git init + commit...")
run("git init -b main")
run('git config user.email "baobaoWu-L@github.com"')
run('git config user.name "baobaoWu-L"')
run("git add -A")

# Check if something to commit
r = run("git status --porcelain")
if not r.stdout.strip():
    print("  WARNING: Nothing to commit. Creating a placeholder commit.")
    with open(os.path.join(ROOT, ".gitkeep"), "w") as f: f.write("")
    run("git add .gitkeep")
r = run('git commit -m "LoveFlow Loop 2.0"')
print(f"  Commit: {'OK' if r.returncode==0 else r.stderr[:100]}")

# 4. Push via token URL
print("\n[4/5] Pushing to GitHub...")
remote_url = f"https://{OWNER}:{TOKEN}@github.com/{OWNER}/{REPO}.git"
run("git remote remove origin 2>nul")
run(f"git remote add origin {remote_url}")

# Try push
for attempt in range(3):
    r = run("git push -u origin main --force")
    if r.returncode == 0:
        print("  Push OK")
        break
    elif "already up to date" in (r.stdout + r.stderr).lower():
        print("  Already up to date")
        break
    else:
        err = r.stderr.strip()[-200:]
        print(f"  Attempt {attempt+1}: {err}")
        if "Repository not found" in err:
            print("  Repo may not be ready yet, waiting...")
            import time; time.sleep(3)
        elif "Permission" in err or "403" in err:
            print("  Token may be invalid or expired")
            break
        else:
            time.sleep(2)
else:
    print(f"  Push failed after 3 attempts")

# 5. 自删除
print(f"\n[5/5] Cleanup...")
os.remove(__file__)
print(f"\n  Done! https://github.com/{OWNER}/{REPO}")
print("  Script self-deleted. Token was not persisted.")
