"""
LoveFlow Loop 2.0 — 工作流 DAG 图引擎 (V1.1)
解析带版本号的 DAG，静态校验（循环依赖/孤立节点/必填参数），
支持回滚转换引擎（自定义流程 → 等效固定 Loop 配置）
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional
import json
import uuid


class NodeType(str, Enum):
    PLANNER = "planner"
    CODER = "coder"
    TESTER = "tester"
    REFLECTOR = "reflector"
    MUTATION_TESTER = "mutation_tester"
    INTEGRATOR = "integrator"
    REVIEWER = "reviewer"
    SUMMARIZER = "summarizer"
    APPROVAL = "approval"        # 审批断点
    CUSTOM_SCRIPT = "custom_script"  # 自定义脚本
    CONDITION = "condition"      # 条件分支


@dataclass
class WorkflowNode:
    """工作流节点"""
    id: str
    type: NodeType
    label: str = ""
    config: dict[str, Any] = field(default_factory=dict)
    position: tuple[float, float] = (0, 0)  # 画布坐标 (x, y)

    # 节点输入/输出定义
    inputs: list[str] = field(default_factory=list)    # 输入参数名
    outputs: list[str] = field(default_factory=list)   # 输出参数名

    # 审批节点配置
    approval_title: str = ""
    approval_description: str = ""

    # 条件节点配置
    condition_expression: str = ""  # Python 表达式
    condition_true_branch: str = ""
    condition_false_branch: str = ""

    # 自定义脚本
    script_content: str = ""

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "type": self.type.value,
            "label": self.label,
            "config": self.config,
            "position": list(self.position),
            "inputs": self.inputs,
            "outputs": self.outputs,
            "approval_title": self.approval_title,
            "approval_description": self.approval_description,
            "condition_expression": self.condition_expression,
            "script_content": self.script_content,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "WorkflowNode":
        pos = tuple(data.get("position", [0, 0]))
        return cls(
            id=data["id"],
            type=NodeType(data["type"]),
            label=data.get("label", ""),
            config=data.get("config", {}),
            position=(float(pos[0]), float(pos[1])),
            inputs=data.get("inputs", []),
            outputs=data.get("outputs", []),
            approval_title=data.get("approval_title", ""),
            approval_description=data.get("approval_description", ""),
            condition_expression=data.get("condition_expression", ""),
            script_content=data.get("script_content", ""),
        )


@dataclass
class WorkflowEdge:
    """工作流边（连线）"""
    id: str
    source: str   # 源节点 ID
    target: str   # 目标节点 ID
    label: str = ""
    condition: str = ""  # "true" | "false" | "" (无条件)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "source": self.source,
            "target": self.target,
            "label": self.label,
            "condition": self.condition,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "WorkflowEdge":
        return cls(
            id=data["id"],
            source=data["source"],
            target=data["target"],
            label=data.get("label", ""),
            condition=data.get("condition", ""),
        )


@dataclass
class WorkflowDAG:
    """工作流有向无环图"""
    id: str
    name: str
    version: int = 1
    description: str = ""
    nodes: list[WorkflowNode] = field(default_factory=list)
    edges: list[WorkflowEdge] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    # === 序列化 ===

    def to_dict(self) -> dict:
        return {
            "dag_version": 2,
            "id": self.id,
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "nodes": [n.to_dict() for n in self.nodes],
            "edges": [e.to_dict() for e in self.edges],
            "metadata": self.metadata,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False)

    @classmethod
    def from_dict(cls, data: dict) -> "WorkflowDAG":
        return cls(
            id=data["id"],
            name=data["name"],
            version=data.get("version", 1),
            description=data.get("description", ""),
            nodes=[WorkflowNode.from_dict(n) for n in data.get("nodes", [])],
            edges=[WorkflowEdge.from_dict(e) for e in data.get("edges", [])],
            metadata=data.get("metadata", {}),
        )

    @classmethod
    def from_json(cls, json_str: str) -> "WorkflowDAG":
        return cls.from_dict(json.loads(json_str))

    # === 校验 ===

    def validate(self) -> list[str]:
        """静态校验 DAG，返回问题列表"""
        issues = []

        node_ids = {n.id for n in self.nodes}
        if not node_ids:
            issues.append("DAG has no nodes")
            return issues

        # 1. 起点节点：必须有一个 Planner
        planners = [n for n in self.nodes if n.type == NodeType.PLANNER]
        if not planners:
            issues.append("DAG must have at least one Planner node")
        if len(planners) > 1:
            issues.append("DAG should have only one Planner entry node")

        # 2. 终点节点：必须有一个 Summarizer 或 Integrator
        terminals = [n for n in self.nodes if n.type in (NodeType.SUMMARIZER, NodeType.INTEGRATOR)]
        if not terminals:
            issues.append("DAG must have a Summarizer or Integrator terminal node")

        # 3. 循环依赖检测（拓扑排序）
        has_cycle, cycle_nodes = self._detect_cycle()
        if has_cycle:
            issues.append(f"Circular dependency detected: {' → '.join(cycle_nodes)}")

        # 4. 孤立节点检测
        connected = set()
        for edge in self.edges:
            connected.add(edge.source)
            connected.add(edge.target)
        orphans = node_ids - connected
        if orphans:
            issues.append(f"Orphan nodes (no connections): {', '.join(sorted(orphans))}")

        # 5. 边引用校验
        for edge in self.edges:
            if edge.source not in node_ids:
                issues.append(f"Edge {edge.id}: source node '{edge.source}' not found")
            if edge.target not in node_ids:
                issues.append(f"Edge {edge.id}: target node '{edge.target}' not found")

        # 6. 条件节点必须有 true/false 分支
        for node in self.nodes:
            if node.type == NodeType.CONDITION:
                out_edges = [e for e in self.edges if e.source == node.id]
                true_edges = [e for e in out_edges if e.condition == "true"]
                false_edges = [e for e in out_edges if e.condition == "false"]
                if not true_edges:
                    issues.append(f"Condition node '{node.label}' missing true branch")
                if not false_edges:
                    issues.append(f"Condition node '{node.label}' missing false branch")

        # 7. 必填参数检查
        for node in self.nodes:
            for inp in node.inputs:
                # 检查是否有上游节点输出同名参数
                in_edges = [e for e in self.edges if e.target == node.id]
                supplied = False
                for e in in_edges:
                    src_node = self._get_node(e.source)
                    if src_node and inp in src_node.outputs:
                        supplied = True
                        break
                if not supplied and not in_edges:
                    pass  # 起点节点不需要上游
                elif not supplied and in_edges:
                    issues.append(f"Node '{node.label}': required input '{inp}' not supplied by upstream")

        return issues

    def _detect_cycle(self) -> tuple[bool, list[str]]:
        """DFS 检测环"""
        node_ids = {n.id for n in self.nodes}
        adj: dict[str, list[str]] = {nid: [] for nid in node_ids}
        for edge in self.edges:
            if edge.source in adj:
                adj[edge.source].append(edge.target)

        WHITE, GRAY, BLACK = 0, 1, 2
        color = {nid: WHITE for nid in node_ids}
        path: list[str] = []

        def dfs(u: str) -> bool:
            color[u] = GRAY
            path.append(u)
            for v in adj.get(u, []):
                if color.get(v) == GRAY:
                    path.append(v)
                    return True
                if color.get(v) == WHITE:
                    if dfs(v):
                        return True
            color[u] = BLACK
            path.pop()
            return False

        for nid in node_ids:
            if color[nid] == WHITE:
                if dfs(nid):
                    return True, path

        return False, []

    def _get_node(self, node_id: str) -> Optional[WorkflowNode]:
        for n in self.nodes:
            if n.id == node_id:
                return n
        return None

    # === 拓扑排序 ===

    def topological_order(self) -> list[str]:
        """返回节点的拓扑排序"""
        node_ids = {n.id for n in self.nodes}
        in_degree = {nid: 0 for nid in node_ids}
        adj = {nid: [] for nid in node_ids}

        for edge in self.edges:
            if edge.source in adj and edge.target in in_degree:
                adj[edge.source].append(edge.target)
                in_degree[edge.target] += 1

        queue = [nid for nid, deg in in_degree.items() if deg == 0]
        order = []

        while queue:
            u = queue.pop(0)
            order.append(u)
            for v in adj.get(u, []):
                in_degree[v] -= 1
                if in_degree[v] == 0:
                    queue.append(v)

        return order

    # === 节点操作 ===

    def add_node(self, node: WorkflowNode):
        self.nodes.append(node)

    def remove_node(self, node_id: str):
        self.nodes = [n for n in self.nodes if n.id != node_id]
        self.edges = [e for e in self.edges if e.source != node_id and e.target != node_id]

    def add_edge(self, edge: WorkflowEdge):
        self.edges.append(edge)

    def remove_edge(self, edge_id: str):
        self.edges = [e for e in self.edges if e.id != edge_id]

    def bump_version(self):
        self.version += 1


# ============================================================================
# 回滚转换引擎 — 自定义 DAG → 等效固定 Loop 配置
# ============================================================================

class WorkflowToLoopConverter:
    """将自定义工作流 DAG 转换为等效的固定 Loop 配置（V1.1→V1.0 回滚预案）"""

    @staticmethod
    def convert(dag: WorkflowDAG) -> dict:
        """将 DAG 转换为固定 Loop 的节点序列"""
        order = dag.topological_order()
        fixed_sequence = []

        for node_id in order:
            node = dag._get_node(node_id)
            if node is None:
                continue

            # 跳过审批节点（固定 Loop 不支持）
            if node.type == NodeType.APPROVAL:
                continue

            # 条件节点展平为 Reflector 判断
            if node.type == NodeType.CONDITION:
                fixed_sequence.append({
                    "type": "reflector",
                    "config": {"condition": node.condition_expression},
                })
                continue

            fixed_sequence.append({
                "type": node.type.value,
                "config": node.config,
            })

        return {
            "workflow_id": dag.id,
            "workflow_name": dag.name,
            "workflow_version": dag.version,
            "converted_at": "",  # 运行时填充
            "fixed_loop_sequence": fixed_sequence,
            "note": "Converted from custom DAG. Approval nodes and branches have been simplified.",
        }


# ============================================================================
# 3 个官方预设模板
# ============================================================================

def make_template_standard() -> WorkflowDAG:
    """模板 1: 标准开发流 Plan→Code→Test→Reflect→Integrate→Summary"""
    dag = WorkflowDAG(
        id="template-standard",
        name="标准开发流",
        version=1,
        description="经典的 Plan→Code→Test→Reflect→Integrate→Summary 流程，适合日常开发任务",
    )
    nodes = [
        WorkflowNode(id="plan", type=NodeType.PLANNER, label="规划", position=(200, 50)),
        WorkflowNode(id="code", type=NodeType.CODER, label="编码", position=(200, 170)),
        WorkflowNode(id="test", type=NodeType.TESTER, label="测试", position=(200, 290)),
        WorkflowNode(id="reflect", type=NodeType.REFLECTOR, label="反思修复", position=(420, 290)),
        WorkflowNode(id="integrate", type=NodeType.INTEGRATOR, label="集成提交", position=(200, 410)),
        WorkflowNode(id="summary", type=NodeType.SUMMARIZER, label="生成报告", position=(200, 530)),
    ]
    edges = [
        WorkflowEdge(id="e1", source="plan", target="code"),
        WorkflowEdge(id="e2", source="code", target="test"),
        WorkflowEdge(id="e3", source="test", target="reflect", condition="false"),
        WorkflowEdge(id="e4", source="test", target="integrate", condition="true"),
        WorkflowEdge(id="e5", source="reflect", target="code"),
        WorkflowEdge(id="e6", source="integrate", target="summary"),
    ]
    for n in nodes:
        dag.add_node(n)
    for e in edges:
        dag.add_edge(e)
    return dag


def make_template_test_fix() -> WorkflowDAG:
    """模板 2: 纯测试修复流 Test→Reflect→Code→Test（循环直到通过）"""
    dag = WorkflowDAG(
        id="template-test-fix",
        name="纯测试修复流",
        version=1,
        description="专注测试修复的循环流程，适合修复失败的测试用例",
    )
    nodes = [
        WorkflowNode(id="test", type=NodeType.TESTER, label="运行测试", position=(200, 50)),
        WorkflowNode(id="reflect", type=NodeType.REFLECTOR, label="分析失败", position=(200, 170)),
        WorkflowNode(id="code", type=NodeType.CODER, label="修复代码", position=(200, 290)),
        WorkflowNode(id="integrate", type=NodeType.INTEGRATOR, label="提交修复", position=(200, 410)),
    ]
    edges = [
        WorkflowEdge(id="e1", source="test", target="reflect"),
        WorkflowEdge(id="e2", source="reflect", target="code"),
        WorkflowEdge(id="e3", source="code", target="test"),
        WorkflowEdge(id="e4", source="test", target="integrate"),
    ]
    for n in nodes:
        dag.add_node(n)
    for e in edges:
        dag.add_edge(e)
    return dag


def make_template_refactor() -> WorkflowDAG:
    """模板 3: 代码重构流 Plan→Code→Test→Review→Summary（带审查）"""
    dag = WorkflowDAG(
        id="template-refactor",
        name="代码重构流",
        version=1,
        description="带架构审查的代码重构流程，适合大规模重构任务",
    )
    nodes = [
        WorkflowNode(id="plan", type=NodeType.PLANNER, label="重构规划", position=(200, 50)),
        WorkflowNode(id="code", type=NodeType.CODER, label="执行重构", position=(200, 170)),
        WorkflowNode(id="test", type=NodeType.TESTER, label="回归测试", position=(200, 290)),
        WorkflowNode(id="review", type=NodeType.REVIEWER, label="架构审查", position=(200, 410)),
        WorkflowNode(id="approval", type=NodeType.APPROVAL, label="人工审批", position=(420, 410),
                    approval_title="重构审查", approval_description="请确认重构代码符合架构规范"),
        WorkflowNode(id="reflect", type=NodeType.REFLECTOR, label="修正", position=(420, 530)),
        WorkflowNode(id="summary", type=NodeType.SUMMARIZER, label="生成重构报告", position=(200, 600)),
    ]
    edges = [
        WorkflowEdge(id="e1", source="plan", target="code"),
        WorkflowEdge(id="e2", source="code", target="test"),
        WorkflowEdge(id="e3", source="test", target="review"),
        WorkflowEdge(id="e4", source="review", target="approval", condition="true"),
        WorkflowEdge(id="e5", source="review", target="reflect", condition="false"),
        WorkflowEdge(id="e6", source="approval", target="summary"),
        WorkflowEdge(id="e7", source="reflect", target="code"),
    ]
    for n in nodes:
        dag.add_node(n)
    for e in edges:
        dag.add_edge(e)
    return dag


OFFICIAL_TEMPLATES = {
    "standard": make_template_standard,
    "test-fix": make_template_test_fix,
    "refactor": make_template_refactor,
}


def get_template(template_id: str) -> Optional[WorkflowDAG]:
    """获取官方模板"""
    factory = OFFICIAL_TEMPLATES.get(template_id)
    if factory:
        return factory()
    return None


def list_templates() -> list[dict]:
    """列出所有官方模板"""
    return [
        {"id": "standard", "name": "标准开发流", "desc": "Plan→Code→Test→Reflect→Integrate→Summary"},
        {"id": "test-fix", "name": "纯测试修复流", "desc": "Test→Reflect→Code 循环直到通过"},
        {"id": "refactor", "name": "代码重构流", "desc": "带架构审查和人工审批的重构流程"},
    ]
