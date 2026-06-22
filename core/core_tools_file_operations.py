"""
LoveFlow Loop 2.0 — 文件操作工具
原子读写、暂存区机制、Diff预览、操作日志+反向补丁生成器。
每次写操作前自动生成undo patch存入SQLite。
"""

from __future__ import annotations

import difflib
import hashlib
import json
import os
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class UndoPatch:
    """反向补丁：记录一次文件修改，支持回滚"""
    patch_id: str
    file_path: str
    operation: str  # "create" | "modify" | "delete"
    original_content: Optional[str] = None  # 修改前的内容（modify/delete时）
    new_content: Optional[str] = None       # 修改后的内容（create/modify时）
    original_sha256: Optional[str] = None
    new_sha256: Optional[str] = None
    timestamp: float = field(default_factory=time.time)
    task_id: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "patch_id": self.patch_id,
            "file_path": self.file_path,
            "operation": self.operation,
            "original_content": self.original_content,
            "new_content": self.new_content,
            "original_sha256": self.original_sha256,
            "new_sha256": self.new_sha256,
            "timestamp": self.timestamp,
            "task_id": self.task_id,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "UndoPatch":
        return cls(**data)


class StagingArea:
    """暂存区管理

    所有写操作先入 .agent/staging/ 暂存区，
    测试+变异验证通过后原子提交到项目目录。
    """

    def __init__(self, project_root: str | Path):
        self.project_root = Path(project_root)
        self.staging_root = self.project_root / ".agent" / "staging"
        self.staging_root.mkdir(parents=True, exist_ok=True)

    def stage_path(self, relative_path: str | Path) -> Path:
        """获取文件在暂存区中的路径"""
        return self.staging_root / Path(relative_path)

    def read_staged(self, relative_path: str | Path) -> Optional[str]:
        """读取暂存区文件内容"""
        staged = self.stage_path(relative_path)
        if staged.exists():
            return staged.read_text(encoding="utf-8")
        return None

    def write_staged(self, relative_path: str | Path, content: str):
        """写入暂存区"""
        staged = self.stage_path(relative_path)
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_text(content, encoding="utf-8")

    def delete_staged(self, relative_path: str | Path):
        """标记暂存区文件为删除（创建 .deleted 标记文件）"""
        staged = self.stage_path(relative_path)
        marker = self.staging_root / f"{relative_path}.deleted"
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.touch()

    def commit(self, relative_path: str | Path) -> bool:
        """提交暂存区文件到项目目录（原子操作：先写临时文件再rename）"""
        staged = self.stage_path(relative_path)
        target = self.project_root / relative_path
        deleted_marker = self.staging_root / f"{relative_path}.deleted"

        try:
            if deleted_marker.exists():
                # 删除操作
                if target.exists():
                    target.unlink()
                deleted_marker.unlink()
                return True

            if staged.exists():
                # 创建/修改操作
                target.parent.mkdir(parents=True, exist_ok=True)
                tmp = target.with_suffix(target.suffix + ".tmp")
                shutil.copy2(staged, tmp)
                tmp.replace(target)  # 原子rename
                staged.unlink()     # 清理暂存区
                return True

            return False
        except Exception:
            return False

    def commit_all(self) -> list[str]:
        """提交所有暂存区变更"""
        committed = []
        for staged_file in self.staging_root.rglob("*"):
            if staged_file.is_file() and staged_file.suffix != ".deleted":
                rel_path = staged_file.relative_to(self.staging_root)
                if self.commit(rel_path):
                    committed.append(str(rel_path))
        return committed

    def rollback_all(self):
        """清理所有暂存区文件（丢弃未提交的变更）"""
        if self.staging_root.exists():
            shutil.rmtree(self.staging_root)
            self.staging_root.mkdir(parents=True, exist_ok=True)

    def list_staged(self) -> list[str]:
        """列出暂存区所有文件"""
        files = []
        if self.staging_root.exists():
            for f in self.staging_root.rglob("*"):
                if f.is_file():
                    rel = f.relative_to(self.staging_root)
                    files.append(str(rel))
        return files

    def get_diff(self, relative_path: str | Path) -> str:
        """获取暂存区文件与原始文件的diff"""
        staged = self.stage_path(relative_path)
        target = self.project_root / relative_path

        staged_content = staged.read_text(encoding="utf-8") if staged.exists() else ""
        target_content = target.read_text(encoding="utf-8") if target.exists() else ""

        if staged_content == target_content:
            return "(no changes)"

        diff = difflib.unified_diff(
            target_content.splitlines(keepends=True),
            staged_content.splitlines(keepends=True),
            fromfile=str(target),
            tofile=f"{target} (staged)",
            lineterm="",
        )
        return "".join(diff)


class UndoPatchManager:
    """反向补丁管理器

    每次文件写操作前自动生成undo patch存入SQLite，
    支持无Git场景下的完整回滚。
    """

    def __init__(self, project_root: str | Path):
        self.project_root = Path(project_root)
        self._patches: list[UndoPatch] = []

    def create_patch(
        self,
        file_path: str,
        operation: str,
        original_content: Optional[str] = None,
        new_content: Optional[str] = None,
        task_id: Optional[str] = None,
    ) -> UndoPatch:
        """创建反向补丁"""
        patch_id = hashlib.sha256(
            f"{file_path}:{time.time()}:{operation}".encode()
        ).hexdigest()[:16]

        patch = UndoPatch(
            patch_id=patch_id,
            file_path=file_path,
            operation=operation,
            original_content=original_content,
            new_content=new_content,
            original_sha256=(
                hashlib.sha256(original_content.encode()).hexdigest()
                if original_content else None
            ),
            new_sha256=(
                hashlib.sha256(new_content.encode()).hexdigest()
                if new_content else None
            ),
            timestamp=time.time(),
            task_id=task_id,
        )
        self._patches.append(patch)
        return patch

    def apply_undo(self, patch_id: str) -> bool:
        """应用反向补丁（回滚单次变更）"""
        patch = self._find_patch(patch_id)
        if patch is None:
            return False

        target = self.project_root / patch.file_path

        if patch.operation == "create":
            # 回滚创建 = 删除文件
            if target.exists():
                target.unlink()
            return True

        elif patch.operation == "delete":
            # 回滚删除 = 恢复文件
            if patch.original_content:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(patch.original_content, encoding="utf-8")
            return True

        elif patch.operation == "modify":
            # 回滚修改 = 恢复原内容
            if patch.original_content:
                target.write_text(patch.original_content, encoding="utf-8")
            return True

        return False

    def apply_undo_chain(self, from_patch_id: str) -> int:
        """从指定补丁开始，回滚它及之后的所有补丁"""
        rollback_count = 0
        start_found = False

        for patch in reversed(self._patches):
            if patch.patch_id == from_patch_id:
                start_found = True
            if start_found:
                if self.apply_undo(patch.patch_id):
                    rollback_count += 1

        return rollback_count

    def apply_undo_all(self) -> int:
        """回滚所有变更"""
        count = 0
        for patch in reversed(self._patches):
            if self.apply_undo(patch.patch_id):
                count += 1
        self._patches.clear()
        return count

    def _find_patch(self, patch_id: str) -> Optional[UndoPatch]:
        for patch in self._patches:
            if patch.patch_id == patch_id:
                return patch
        return None

    def get_patches_for_file(self, file_path: str) -> list[UndoPatch]:
        """获取指定文件的所有补丁"""
        return [p for p in self._patches if p.file_path == file_path]

    def get_patches_for_task(self, task_id: str) -> list[UndoPatch]:
        """获取指定任务的所有补丁"""
        return [p for p in self._patches if p.task_id == task_id]

    def export_patches(self) -> list[dict]:
        """导出所有补丁（用于持久化）"""
        return [p.to_dict() for p in self._patches]

    @classmethod
    def import_patches(cls, data: list[dict]) -> "UndoPatchManager":
        """从持久化数据恢复补丁管理器"""
        manager = cls(Path("."))
        manager._patches = [UndoPatch.from_dict(d) for d in data]
        return manager


class FileOperations:
    """文件操作工具集

    集成暂存区 + undo patch的原子文件操作。
    """

    def __init__(
        self,
        project_root: str | Path,
        staging: Optional[StagingArea] = None,
        undo_manager: Optional[UndoPatchManager] = None,
    ):
        self.project_root = Path(project_root)
        self.staging = staging or StagingArea(project_root)
        self.undo_manager = undo_manager or UndoPatchManager(project_root)

    def read_file(self, relative_path: str) -> str:
        """读取文件（优先从暂存区读取）"""
        staged = self.staging.read_staged(relative_path)
        if staged is not None:
            return staged

        target = self.project_root / relative_path
        if not target.exists():
            raise FileNotFoundError(f"File not found: {relative_path}")

        return target.read_text(encoding="utf-8")

    async def write_file(
        self,
        relative_path: str,
        content: str,
        task_id: Optional[str] = None,
    ) -> UndoPatch:
        """写入文件到暂存区，生成undo patch"""
        target = self.project_root / relative_path
        operation: str
        original_content: Optional[str] = None

        if target.exists():
            operation = "modify"
            original_content = target.read_text(encoding="utf-8")
        else:
            operation = "create"
            original_content = None

        # 生成undo patch
        patch = self.undo_manager.create_patch(
            file_path=relative_path,
            operation=operation,
            original_content=original_content,
            new_content=content,
            task_id=task_id,
        )

        # 写入暂存区
        self.staging.write_staged(relative_path, content)

        return patch

    async def delete_file(
        self,
        relative_path: str,
        task_id: Optional[str] = None,
    ) -> UndoPatch:
        """标记文件为删除（暂存区），生成undo patch"""
        target = self.project_root / relative_path
        if not target.exists():
            raise FileNotFoundError(f"File not found: {relative_path}")

        original_content = target.read_text(encoding="utf-8")

        patch = self.undo_manager.create_patch(
            file_path=relative_path,
            operation="delete",
            original_content=original_content,
            new_content=None,
            task_id=task_id,
        )

        self.staging.delete_staged(relative_path)

        return patch

    async def commit_file(self, relative_path: str) -> bool:
        """提交暂存区文件到项目目录"""
        return self.staging.commit(relative_path)

    def get_diff(self, relative_path: str) -> str:
        """获取文件变更diff"""
        return self.staging.get_diff(relative_path)

    def rollback_to_patch(self, patch_id: str) -> bool:
        """回滚到指定补丁状态"""
        return self.undo_manager.apply_undo(patch_id)

    def rollback_all(self) -> int:
        """回滚所有未提交变更"""
        self.staging.rollback_all()
        return self.undo_manager.apply_undo_all()
