"""
安全策略配置 — 沙箱隔离、命令拦截、网络白名单
凭证通过 .loveflow/config.json 或环境变量管理，不落明盘
"""

from pydantic import BaseModel, Field
from enum import Enum


class SandboxMode(str, Enum):
    DOCKER = "docker"
    SUBPROCESS = "subprocess"
    AUTO = "auto"


class SecurityPolicy(BaseModel):
    sandbox_mode: SandboxMode = SandboxMode.AUTO

    # Docker
    docker_read_only_root: bool = True
    docker_non_root_user: bool = True
    docker_disable_privileged: bool = True
    docker_enable_seccomp: bool = True
    docker_network_mode: str = "restricted"

    # Subprocess（降级时）
    subprocess_enable_seccomp: bool = True
    subprocess_enable_job_objects: bool = True
    subprocess_enable_seatbelt: bool = True

    # 安全基线
    sandbox_probes_version: str = "v1"
    sandbox_block_rate_target: float = 0.95
    sandbox_probe_count_minimum: int = 20

    # 系统调用黑名单
    blocked_syscalls: list[str] = Field(default_factory=lambda: [
        "reboot", "shutdown", "mount", "umount", "swapoff", "swapon",
        "kexec_load", "kexec_file_load", "init_module", "finit_module",
    ])

    # 禁止的命令模式
    blocked_command_patterns: list[str] = Field(default_factory=lambda: [
        r"rm\s+-rf\s+/",
        r"mkfs\.",
        r"dd\s+if=.*of=/dev/",
        r">\s*/dev/sd",
        r"chmod\s+777\s+/",
        r"chown\s+-R\s+.*\s+/",
    ])

    # 网络白名单
    network_allowlist: list[str] = Field(default_factory=lambda: [
        "api.anthropic.com", "api.openai.com",
        "api.tavily.com", "api.search.brave.com",
        "pypi.org", "files.pythonhosted.org",
        "registry.npmjs.org",
        "github.com", "raw.githubusercontent.com",
    ])

    # 资源限制
    cpu_quota_cores: int = 2
    memory_limit_mb: int = 2048
    disk_limit_mb: int = 10240
    process_limit: int = 50
    command_timeout_seconds: int = 300

    # 文件保护
    file_write_protected_paths: list[str] = Field(default_factory=lambda: [
        "/etc/", "/boot/", "/sys/", "/proc/", "/dev/",
        "~/.ssh/", "~/.gnupg/",
        "C:\\Windows\\", "C:\\Program Files\\",
    ])


DEFAULT_SECURITY_POLICY = SecurityPolicy()
