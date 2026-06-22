"""
LoveFlow Loop 2.0 — 项目骨架索引器（懒加载）
仅提取目录结构、入口文件、依赖声明、公开API签名等骨架信息。
Planner按需动态检索详细AST，避免上下文爆炸。
冷启动Token预算 < 5k。
"""

from __future__ import annotations

import ast
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class FileSkeleton:
    """文件骨架信息"""
    path: str
    language: str
    exports: list[str] = field(default_factory=list)
    imports: list[str] = field(default_factory=list)
    classes: list[str] = field(default_factory=list)
    functions: list[str] = field(default_factory=list)
    size_bytes: int = 0


@dataclass
class ProjectSkeleton:
    """项目骨架"""
    project_root: str
    project_type: str = "unknown"
    languages: list[str] = field(default_factory=list)
    entry_points: list[str] = field(default_factory=list)
    dependencies: dict[str, list[str]] = field(default_factory=dict)
    directory_tree: str = ""
    files: list[FileSkeleton] = field(default_factory=list)
    total_files: int = 0
    total_size_bytes: int = 0


class CodebaseIndexer:
    """项目骨架索引器

    冷启动策略：
    1. 扫描目录结构（排除node_modules/__pycache__/.git等）
    2. 识别入口文件（main.py, index.ts, setup.py, pyproject.toml等）
    3. 提取依赖声明（requirements.txt, pyproject.toml, package.json）
    4. 提取公开API签名（类名、函数签名、导出列表，不含实现）
    5. 限制总Token < 5000
    """

    EXCLUDE_PATTERNS = [
        "node_modules", "__pycache__", ".git", ".venv", "venv",
        "dist", "build", ".loveflow", ".agent", "*.pyc", "*.pyo",
        "*.so", "*.dylib", "*.dll", ".DS_Store",
    ]

    ENTRY_FILE_PATTERNS = [
        "main.py", "app.py", "cli_main.py", "__main__.py",
        "index.ts", "main.ts", "index.js",
        "src/main.rs", "main.go",
    ]

    DEPENDENCY_FILES = {
        "python": ["pyproject.toml", "setup.py", "setup.cfg", "requirements.txt", "Pipfile"],
        "typescript": ["package.json", "tsconfig.json"],
        "rust": ["Cargo.toml"],
        "go": ["go.mod"],
    }

    def __init__(self, project_root: str | Path, max_tokens: int = 5000):
        self.project_root = Path(project_root)
        self.max_tokens = max_tokens

    def build_skeleton(self) -> ProjectSkeleton:
        """构建项目骨架索引"""
        skeleton = ProjectSkeleton(project_root=str(self.project_root))

        # 1. 目录结构
        skeleton.directory_tree = self._generate_tree()

        # 2. 扫描文件
        all_files = list(self._iter_source_files())
        skeleton.total_files = len(all_files)

        # 3. 识别入口文件
        skeleton.entry_points = self._find_entry_points(all_files)

        # 4. 提取依赖
        skeleton.dependencies = self._extract_dependencies()

        # 5. 提取文件骨架（限制数量以控制Token）
        token_budget = self.max_tokens
        for file_path in all_files[:100]:  # 最多100个文件
            file_skel = self._analyze_file(file_path)
            if file_skel:
                skeleton.files.append(file_skel)
                skeleton.total_size_bytes += file_skel.size_bytes
                token_budget -= len(self._skel_to_text(file_skel)) // 4
                if token_budget <= 0:
                    break

        # 6. 检测语言
        skeleton.languages = list(set(f.language for f in skeleton.files))

        # 7. 推断项目类型
        skeleton.project_type = self._infer_project_type(skeleton)

        return skeleton

    def _generate_tree(self) -> str:
        """生成简化的目录树"""
        lines = []
        root = self.project_root

        def walk(dir_path: Path, prefix: str = "", depth: int = 0):
            if depth > 3:  # 最多3层
                lines.append(f"{prefix}...")
                return

            try:
                entries = sorted(dir_path.iterdir())
            except PermissionError:
                return

            dirs = [e for e in entries if e.is_dir() and not self._is_excluded(e)]
            files = [e for e in entries if e.is_file() and not self._is_excluded(e)]

            for i, entry in enumerate(dirs + files):
                is_last = i == len(dirs + files) - 1
                connector = "└── " if is_last else "├── "
                name = entry.name
                if entry.is_dir():
                    name += "/"
                lines.append(f"{prefix}{connector}{name}")

                if entry.is_dir():
                    next_prefix = prefix + ("    " if is_last else "│   ")
                    walk(entry, next_prefix, depth + 1)

        walk(root)
        return "\n".join(lines)

    def _is_excluded(self, path: Path) -> bool:
        """检查路径是否应被排除"""
        name = path.name
        for pattern in self.EXCLUDE_PATTERNS:
            if pattern.startswith("*"):
                if name.endswith(pattern[1:]):
                    return True
            elif name == pattern:
                return True
        return False

    def _iter_source_files(self):
        """迭代所有源码文件"""
        for ext in [".py", ".ts", ".tsx", ".js", ".jsx", ".rs", ".go"]:
            for f in self.project_root.rglob(f"*{ext}"):
                if not any(excl in str(f) for excl in ["node_modules", "__pycache__", ".git", "dist", "build"]):
                    yield f

    def _find_entry_points(self, files: list[Path]) -> list[str]:
        """查找入口文件"""
        entries = []
        for f in files:
            rel = str(f.relative_to(self.project_root))
            for pattern in self.ENTRY_FILE_PATTERNS:
                if rel.endswith(pattern):
                    entries.append(rel)
        return entries

    def _extract_dependencies(self) -> dict[str, list[str]]:
        """提取依赖声明"""
        deps: dict[str, list[str]] = {}

        # Python: pyproject.toml
        pyproject = self.project_root / "pyproject.toml"
        if pyproject.exists():
            deps["python"] = self._parse_pyproject_deps(pyproject)

        # Node.js: package.json
        package_json = self.project_root / "package.json"
        if package_json.exists():
            try:
                data = json.loads(package_json.read_text())
                node_deps = []
                for dep_type in ["dependencies", "devDependencies"]:
                    if dep_type in data:
                        node_deps.extend(data[dep_type].keys())
                deps["typescript"] = node_deps
            except Exception:
                pass

        # Rust: Cargo.toml
        cargo = self.project_root / "Cargo.toml"
        if cargo.exists():
            deps["rust"] = self._parse_cargo_deps(cargo)

        return deps

    def _parse_pyproject_deps(self, path: Path) -> list[str]:
        """解析pyproject.toml中的依赖"""
        try:
            content = path.read_text()
            deps = []
            in_deps = False
            for line in content.split("\n"):
                if "dependencies" in line and "=" in line:
                    in_deps = True
                    continue
                if in_deps:
                    if line.strip().startswith("["):
                        break
                    stripped = line.strip().strip('",').strip('"').strip("'")
                    if stripped and not stripped.startswith("#"):
                        deps.append(stripped)
            return deps
        except Exception:
            return []

    def _parse_cargo_deps(self, path: Path) -> list[str]:
        """解析Cargo.toml中的依赖"""
        try:
            content = path.read_text()
            deps = []
            in_deps = False
            for line in content.split("\n"):
                if "[dependencies]" in line:
                    in_deps = True
                    continue
                if in_deps:
                    if line.strip().startswith("[") and line.strip() != "[dependencies]":
                        break
                    if "=" in line and not line.strip().startswith("#"):
                        deps.append(line.split("=")[0].strip())
            return deps
        except Exception:
            return []

    def _analyze_file(self, file_path: Path) -> Optional[FileSkeleton]:
        """分析单个文件，提取骨架（不含实现）"""
        try:
            content = file_path.read_text(encoding="utf-8")
        except Exception:
            return None

        rel_path = str(file_path.relative_to(self.project_root))
        ext = file_path.suffix
        language = self._detect_language(ext)

        skel = FileSkeleton(
            path=rel_path,
            language=language,
            size_bytes=len(content.encode()),
        )

        if language == "python":
            self._analyze_python(skel, content)
        elif language in ("typescript", "javascript"):
            self._analyze_typescript(skel, content)

        return skel

    def _analyze_python(self, skel: FileSkeleton, content: str):
        """分析Python文件签名"""
        try:
            tree = ast.parse(content)
        except SyntaxError:
            return

        for node in ast.iter_child_nodes(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    skel.imports.append(alias.name)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    for alias in node.names:
                        skel.imports.append(f"{node.module}.{alias.name}")
            elif isinstance(node, ast.ClassDef):
                skel.classes.append(node.name)
            elif isinstance(node, ast.FunctionDef):
                if not node.name.startswith("_"):
                    skel.functions.append(node.name)
            elif isinstance(node, ast.AsyncFunctionDef):
                if not node.name.startswith("_"):
                    skel.functions.append(node.name)

        # 导出 = 公开函数+类
        skel.exports = [f for f in skel.functions if not f.startswith("_")]
        skel.exports.extend(skel.classes)

    def _analyze_typescript(self, skel: FileSkeleton, content: str):
        """分析TS/JS文件签名（基于正则，轻量级）"""
        import re
        # 导出函数
        export_funcs = re.findall(
            r'export\s+(?:async\s+)?function\s+(\w+)', content
        )
        skel.functions.extend(export_funcs)

        # 导出类
        export_classes = re.findall(
            r'export\s+class\s+(\w+)', content
        )
        skel.classes.extend(export_classes)

        # 导出const/let/var
        export_consts = re.findall(
            r'export\s+(?:const|let|var)\s+(\w+)', content
        )
        skel.exports.extend(export_funcs + export_classes + export_consts)

        # 导入
        imports = re.findall(
            r'import\s+.*?\s+from\s+[\'"]([^\'"]+)[\'"]', content
        )
        skel.imports.extend(imports)

    @staticmethod
    def _detect_language(ext: str) -> str:
        lang_map = {
            ".py": "python",
            ".ts": "typescript",
            ".tsx": "typescript",
            ".js": "javascript",
            ".jsx": "javascript",
            ".rs": "rust",
            ".go": "go",
        }
        return lang_map.get(ext, "unknown")

    @staticmethod
    def _skel_to_text(skel: FileSkeleton) -> str:
        """文件骨架转文本（用于Token估算）"""
        return (
            f"{skel.path}: exports={skel.exports}, "
            f"classes={skel.classes}, functions={skel.functions}"
        )

    def _infer_project_type(self, skeleton: ProjectSkeleton) -> str:
        """推断项目类型"""
        if any("cli" in ep.lower() for ep in skeleton.entry_points):
            return "cli"
        if any(ep.endswith(".tsx") for ep in skeleton.entry_points):
            return "web_app"
        if "pyproject.toml" in str(skeleton.entry_points) or "setup.py" in str(skeleton.entry_points):
            return "library"
        if any(ep.endswith(".rs") for ep in skeleton.entry_points):
            return "rust_app"
        return "unknown"
