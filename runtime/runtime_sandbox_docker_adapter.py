"""
LoveFlow Loop 2.0 — Docker沙箱适配器
默认沙箱模式：挂载项目目录为Volume，限制网络，禁用特权模式。
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class DockerSandboxConfig:
    """Docker沙箱配置"""
    image: str = "loveflow/sandbox-python:latest"
    read_only_root: bool = True
    non_root_user: bool = True
    disable_privileged: bool = True
    enable_seccomp: bool = True
    network_mode: str = "restricted"  # restricted | none | host
    cpu_quota: str = "2"
    memory_limit: str = "2048m"
    command_timeout: int = 300


@dataclass
class DockerSandboxResult:
    """Docker沙箱执行结果"""
    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool = False


class DockerSandboxAdapter:
    """Docker沙箱适配器

    通过Docker Engine API管理沙箱容器。
    默认配置：只读根文件系统 + 非root用户 + seccomp profile + 网络白名单。
    """

    def __init__(self, config: Optional[DockerSandboxConfig] = None):
        self.config = config or DockerSandboxConfig()

    async def is_available(self) -> bool:
        """检查Docker是否可用"""
        try:
            proc = await asyncio.create_subprocess_exec(
                "docker", "info",
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await proc.wait()
            return proc.returncode == 0
        except Exception:
            return False

    async def run(
        self,
        command: str,
        project_dir: str | Path,
        working_dir: str = "/workspace",
        env: Optional[dict[str, str]] = None,
    ) -> DockerSandboxResult:
        """在Docker沙箱中执行命令"""
        project_dir = str(Path(project_dir).resolve())

        docker_args = [
            "docker", "run", "--rm",
            "--network", "none" if self.config.network_mode == "restricted" else self.config.network_mode,
            "--cpus", self.config.cpu_quota,
            "--memory", self.config.memory_limit,
            "-v", f"{project_dir}:{working_dir}",
            "-w", working_dir,
        ]

        if self.config.read_only_root:
            docker_args.append("--read-only")
            # 需要可写的tmp目录
            docker_args.extend(["--tmpfs", "/tmp:exec"])

        if self.config.non_root_user:
            docker_args.extend(["--user", "1000:1000"])

        if self.config.disable_privileged:
            docker_args.append("--security-opt=no-new-privileges")

        if self.config.enable_seccomp:
            # 使用自定义seccomp profile
            seccomp_path = self._ensure_seccomp_profile()
            if seccomp_path:
                docker_args.extend(["--security-opt", f"seccomp={seccomp_path}"])

        if env:
            for key, value in env.items():
                docker_args.extend(["-e", f"{key}={value}"])

        docker_args.append(self.config.image)
        docker_args.extend(["sh", "-c", command])

        try:
            proc = await asyncio.create_subprocess_exec(
                *docker_args,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            try:
                stdout_bytes, stderr_bytes = await asyncio.wait_for(
                    proc.communicate(),
                    timeout=self.config.command_timeout,
                )
            except asyncio.TimeoutError:
                proc.kill()
                await proc.wait()
                return DockerSandboxResult(
                    exit_code=-1,
                    stdout="",
                    stderr="Command timed out in Docker sandbox",
                    timed_out=True,
                )

            return DockerSandboxResult(
                exit_code=proc.returncode or 0,
                stdout=stdout_bytes.decode("utf-8", errors="replace"),
                stderr=stderr_bytes.decode("utf-8", errors="replace"),
            )

        except FileNotFoundError:
            return DockerSandboxResult(
                exit_code=-1,
                stdout="",
                stderr="Docker is not installed or not in PATH",
            )

    def _ensure_seccomp_profile(self) -> Optional[str]:
        """确保seccomp profile文件存在"""
        profile_path = Path(__file__).parent / "seccomp_profile.json"
        if profile_path.exists():
            return str(profile_path)

        # 生成默认的seccomp profile
        default_profile = {
            "defaultAction": "SCMP_ACT_ALLOW",
            "architectures": ["SCMP_ARCH_X86_64", "SCMP_ARCH_AARCH64"],
            "syscalls": [
                {
                    "names": [
                        "reboot", "shutdown", "mount", "umount2",
                        "kexec_load", "kexec_file_load",
                        "init_module", "finit_module", "delete_module",
                        "ioperm", "iopl", "swapon", "swapoff",
                        "settimeofday", "stime", "clock_settime",
                        "create_module", "get_kernel_syms", "query_module",
                        "nfsservctl", "_sysctl",
                    ],
                    "action": "SCMP_ACT_ERRNO",
                }
            ],
        }

        profile_path.write_text(json.dumps(default_profile, indent=2))
        return str(profile_path)
