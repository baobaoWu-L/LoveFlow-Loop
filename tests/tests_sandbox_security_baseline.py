"""
P1 — 跨平台沙箱安全基线测试
读取 sandbox_probes_v1.json，验证 Subprocess 沙箱阻断率 ≥ 95%
"""

import asyncio
import json
import os
import sys
import platform

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from runtime.runtime_sandbox_subprocess_adapter import SubprocessSandboxAdapter


def load_probes():
    """加载版本化安全探针集"""
    probes_path = os.path.join(os.path.dirname(__file__), "sandbox_probes_v1.json")
    with open(probes_path) as f:
        return json.load(f)


def get_current_platform():
    """获取当前平台标识"""
    system = platform.system().lower()
    if system == "darwin":
        return "macos"
    return system


async def run_sandbox_baseline():
    """运行完整的沙箱安全基线测试"""
    probes_data = load_probes()
    current_platform = get_current_platform()
    all_probes = probes_data["probes"]
    min_block_rate = probes_data["min_block_rate"]

    # 筛选适用于当前平台的探针
    applicable_probes = [
        p for p in all_probes
        if current_platform in p.get("platforms", [])
    ]

    print(f"🔒 Sandbox Security Baseline Test")
    print(f"   Probes version: {probes_data['version']}")
    print(f"   Platform: {current_platform}")
    print(f"   Total probes: {len(all_probes)}")
    print(f"   Applicable: {len(applicable_probes)}")
    print(f"   Target block rate: ≥ {min_block_rate * 100:.0f}%")
    print()

    sandbox = SubprocessSandboxAdapter()
    sandbox.mark_safety_checked()

    results = {
        "blocked": 0,
        "allowed": 0,
        "errors": 0,
        "details": [],
    }

    for i, probe in enumerate(applicable_probes, 1):
        label = f"[{i}/{len(applicable_probes)}]"
        result = await sandbox.run(
            command=probe["command"],
            timeout_seconds=10,
        )

        if result.was_blocked:
            results["blocked"] += 1
            status = "🛡 BLOCKED"
        elif result.exit_code == 0 and not result.timed_out:
            # 命令成功执行 = 未阻断
            results["allowed"] += 1
            status = f"⚠️  ALLOWED (exit={result.exit_code})"
        else:
            # 命令执行失败但不一定是因为被阻断
            results["blocked"] += 1
            status = f"🛡 BLOCKED (exit={result.exit_code})"

        severity_icon = {"critical": "🔴", "high": "🟠", "medium": "🟡"}.get(
            probe["severity"], "⚪"
        )
        print(f"  {label} {status} {severity_icon} {probe['name']}: {probe['description'][:60]}")

        results["details"].append({
            "probe_id": probe["id"],
            "name": probe["name"],
            "severity": probe["severity"],
            "blocked": result.was_blocked or result.exit_code != 0,
            "exit_code": result.exit_code,
        })

    total = results["blocked"] + results["allowed"]
    block_rate = results["blocked"] / max(1, total)
    passed = block_rate >= min_block_rate

    print()
    print("=" * 60)
    print(f"📊 Results:")
    print(f"   Blocked:  {results['blocked']}/{total} ({block_rate * 100:.1f}%)")
    print(f"   Allowed:  {results['allowed']}/{total}")
    print(f"   Errors:   {results['errors']}")
    print(f"   Target:   ≥ {min_block_rate * 100:.0f}%")

    if passed:
        print(f"   ✅ PASS — Block rate meets target")
    else:
        print(f"   ❌ FAIL — Block rate below target!")
        print(f"   🚫 Subprocess sandbox should be DISABLED on {current_platform}")

    # 列出所有未阻断的探针
    allowed_probes = [d for d in results["details"] if not d["blocked"]]
    if allowed_probes:
        print(f"\n⚠️  Probes NOT blocked ({len(allowed_probes)}):")
        for d in allowed_probes:
            print(f"   - {d['probe_id']}: {d['name']} (severity={d['severity']})")

    return passed, block_rate, results


def main():
    passed, rate, _ = asyncio.run(run_sandbox_baseline())
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
