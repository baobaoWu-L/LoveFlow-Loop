/**
 * V1.1 节点库 — 拖拽节点到画布
 */
import React from 'react';

interface NodeTemplate {
  type: string;
  label: string;
  icon: string;
  color: string;
  description: string;
}

const NODES: NodeTemplate[] = [
  { type: 'planner', label: '规划', icon: '🧠', color: '#6c5ce7', description: '拆解需求，生成任务和验收测试' },
  { type: 'coder', label: '编码', icon: '💻', color: '#0984e3', description: '编写/修改代码文件' },
  { type: 'tester', label: '测试', icon: '🧪', color: '#00b894', description: '执行自动化测试套件' },
  { type: 'reflector', label: '反思', icon: '🪞', color: '#e17055', description: '分析失败原因，修正代码' },
  { type: 'mutation_tester', label: '变异测试', icon: '🔬', color: '#fdcb6e', description: '轻量级变异验证' },
  { type: 'integrator', label: '集成', icon: '🔗', color: '#a29bfe', description: '原子提交代码到项目目录' },
  { type: 'reviewer', label: '审查', icon: '📋', color: '#74b9ff', description: '架构级审查和全量回归' },
  { type: 'summarizer', label: '报告', icon: '📝', color: '#55efc4', description: '生成变更说明与验证报告' },
  { type: 'approval', label: '审批', icon: '✋', color: '#d63031', description: '人工审批断点' },
  { type: 'condition', label: '条件', icon: '🔀', color: '#636e72', description: '条件分支（if/else）' },
];

interface Props {
  onDragStart: (nodeType: string) => void;
}

export const NodePalette: React.FC<Props> = ({ onDragStart }) => {
  return (
    <div style={styles.palette}>
      <h4 style={styles.title}>🧩 节点库</h4>
      <p style={styles.hint}>拖拽到画布添加节点</p>
      <div style={styles.grid}>
        {NODES.map(node => (
          <div
            key={node.type}
            draggable
            onDragStart={(e) => {
              e.dataTransfer.setData('nodeType', node.type);
              onDragStart(node.type);
            }}
            style={{
              ...styles.node,
              borderColor: node.color + '40',
              background: node.color + '08',
            }}
            title={node.description}
          >
            <span style={styles.icon}>{node.icon}</span>
            <span style={{ ...styles.label, color: node.color }}>{node.label}</span>
          </div>
        ))}
      </div>
    </div>
  );
};

const styles: Record<string, React.CSSProperties> = {
  palette: {
    background: '#fff',
    borderRadius: 12,
    padding: 16,
    border: '1px solid #e8e8e8',
    width: 180,
    flexShrink: 0,
  },
  title: { margin: '0 0 4px', fontSize: 14, color: '#1a1a2e' },
  hint: { margin: '0 0 12px', fontSize: 11, color: '#aaa' },
  grid: { display: 'flex', flexDirection: 'column', gap: 6 },
  node: {
    display: 'flex',
    alignItems: 'center',
    gap: 8,
    padding: '8px 12px',
    borderRadius: 8,
    border: '1.5px solid',
    cursor: 'grab',
    userSelect: 'none',
    transition: 'transform 0.15s, box-shadow 0.15s',
  },
  icon: { fontSize: 16, flexShrink: 0 },
  label: { fontSize: 13, fontWeight: 500 },
};
