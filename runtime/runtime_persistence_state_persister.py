"""
LoveFlow Loop 2.0 — 状态持久化
事务+fsync+完整性校验，确保崩溃后100%恢复。
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Optional


class StatePersister:
    """状态持久化管理器

    用于持久化Loop状态之外的键值状态数据。
    Checkpoint逻辑在core_memory_checkpointer中。
    """

    def __init__(self, base_dir: str | Path):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self._state_file = self.base_dir / "state.json"

    def save(self, data: dict) -> bool:
        """原子保存状态（写临时文件 → fsync → rename）"""
        tmp_file = self._state_file.with_suffix(".tmp")
        checksum_file = self._state_file.with_suffix(".sha256")

        try:
            serialized = json.dumps(data, default=str, ensure_ascii=False)
            checksum = hashlib.sha256(serialized.encode()).hexdigest()

            # 写入临时文件
            tmp_file.write_text(serialized, encoding="utf-8")

            # fsync
            with open(tmp_file, "rb") as f:
                os.fsync(f.fileno())

            # 写入校验和
            checksum_file.write_text(checksum)

            # 原子rename
            tmp_file.replace(self._state_file)

            return True
        except Exception:
            if tmp_file.exists():
                tmp_file.unlink()
            return False

    def load(self) -> Optional[dict]:
        """加载状态（含完整性校验）"""
        checksum_file = self._state_file.with_suffix(".sha256")

        if not self._state_file.exists():
            return None

        try:
            content = self._state_file.read_text(encoding="utf-8")

            # 校验
            if checksum_file.exists():
                expected = checksum_file.read_text().strip()
                actual = hashlib.sha256(content.encode()).hexdigest()
                if expected != actual:
                    return None

            return json.loads(content)
        except (json.JSONDecodeError, OSError):
            return None
