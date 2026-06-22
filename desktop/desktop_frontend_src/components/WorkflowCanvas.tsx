/**
 * V1.1 可视化工作流画布编辑器
 * 拖拽节点 → 连线 → DAG 校验 → 一键导入/导出
 */
import React, { useState, useCallback, useRef, useEffect } from 'react';
import { NodePalette } from './NodePalette';
import { ApprovalModal } from './ApprovalModal';

interface CanvasNode {
  id: string;
  type: string;
  label: string;
  x: number;
  y: number;
  config: Record<string, any>;
}

interface CanvasEdge {
  id: string;
  source: string;
  target: string;
  label: string;
  condition: string;
}

interface ValidationResult {
  valid: boolean;
  issues: string[];
}

interface Props {
  onSave: (workflow: { nodes: CanvasNode[]; edges: CanvasEdge[]; name: string; version: number }) => void;
  onExport: () => void;
  initialWorkflow?: { nodes: CanvasNode[]; edges: CanvasEdge[]; name: string; version: number } | null;
}

const NODE_COLORS: Record<string, string> = {
  planner: '#6c5ce7', coder: '#0984e3', tester: '#00b894',
  reflector: '#e17055', mutation_tester: '#fdcb6e', integrator: '#a29bfe',
  reviewer: '#74b9ff', summarizer: '#55efc4', approval: '#d63031',
  condition: '#636e72', custom_script: '#b2bec3',
};

const NODE_ICONS: Record<string, string> = {
  planner: '🧠', coder: '💻', tester: '🧪', reflector: '🪞',
  mutation_tester: '🔬', integrator: '🔗', reviewer: '📋',
  summarizer: '📝', approval: '✋', condition: '🔀',
};

export const WorkflowCanvas: React.FC<Props> = ({ onSave, onExport, initialWorkflow }) => {
  const canvasRef = useRef<HTMLDivElement>(null);
  const [nodes, setNodes] = useState<CanvasNode[]>(initialWorkflow?.nodes || []);
  const [edges, setEdges] = useState<CanvasEdge[]>(initialWorkflow?.edges || []);
  const [name, setName] = useState(initialWorkflow?.name || 'my-workflow');
  const [version, setVersion] = useState(initialWorkflow?.version || 1);
  const [selectedNode, setSelectedNode] = useState<string | null>(null);
  const [connecting, setConnecting] = useState<string | null>(null);
  const [dragging, setDragging] = useState<string | null>(null);
  const [dragOffset, setDragOffset] = useState({ x: 0, y: 0 });
  const [validation, setValidation] = useState<ValidationResult>({ valid: true, issues: [] });
  const [showTemplates, setShowTemplates] = useState(false);
  const [approvalOpen, setApprovalOpen] = useState(false);

  // 拖拽放下 → 创建节点
  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    const nodeType = e.dataTransfer.getData('nodeType');
    if (!nodeType || !canvasRef.current) return;

    const rect = canvasRef.current.getBoundingClientRect();
    const x = e.clientX - rect.left - 40;
    const y = e.clientY - rect.top - 20;

    const id = `node_${Date.now()}`;
    setNodes(prev => [...prev, {
      id, type: nodeType,
      label: nodeType.replace('_', ' '),
      x: Math.max(0, x), y: Math.max(0, y),
      config: {},
    }]);
  }, []);

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
  }, []);

  // 节点拖拽
  const handleNodeMouseDown = useCallback((nodeId: string, e: React.MouseEvent) => {
    if (e.button !== 0) return;
    setSelectedNode(nodeId);
    setDragging(nodeId);
    setDragOffset({ x: e.clientX, y: e.clientY });
  }, []);

  useEffect(() => {
    if (!dragging) return;
    const handleMove = (e: MouseEvent) => {
      setNodes(prev => prev.map(n => {
        if (n.id !== dragging) return n;
        const dx = e.clientX - dragOffset.x;
        const dy = e.clientY - dragOffset.y;
        setDragOffset({ x: e.clientX, y: e.clientY });
        return { ...n, x: Math.max(0, n.x + dx), y: Math.max(0, n.y + dy) };
      }));
    };
    const handleUp = () => setDragging(null);
    window.addEventListener('mousemove', handleMove);
    window.addEventListener('mouseup', handleUp);
    return () => {
      window.removeEventListener('mousemove', handleMove);
      window.removeEventListener('mouseup', handleUp);
    };
  }, [dragging, dragOffset]);

  // 节点连线
  const handleNodeDoubleClick = useCallback((nodeId: string) => {
    if (connecting === null) {
      setConnecting(nodeId);
    } else if (connecting !== nodeId) {
      const id = `edge_${Date.now()}`;
      setEdges(prev => [...prev, { id, source: connecting, target: nodeId, label: '', condition: '' }]);
      setConnecting(null);
    } else {
      setConnecting(null);
    }
  }, [connecting]);

  // 删除选中
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Delete' || e.key === 'Backspace') {
        if (selectedNode && (e.target as HTMLElement)?.tagName !== 'INPUT') {
          setNodes(prev => prev.filter(n => n.id !== selectedNode));
          setEdges(prev => prev.filter(edge => edge.source !== selectedNode && edge.target !== selectedNode));
          setSelectedNode(null);
        }
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [selectedNode]);

  // 校验
  const handleValidate = useCallback(() => {
    const issues: string[] = [];
    const nodeIds = new Set(nodes.map(n => n.id));

    if (nodes.length === 0) {
      issues.push('画布为空');
    }
    if (!nodes.some(n => n.type === 'planner')) {
      issues.push('缺少 Planner 入口节点');
    }
    if (!nodes.some(n => n.type === 'summarizer' || n.type === 'integrator')) {
      issues.push('缺少 Summarizer 或 Integrator 终端节点');
    }

    // 孤点检测
    const connected = new Set<string>();
    edges.forEach(e => { connected.add(e.source); connected.add(e.target); });
    nodes.forEach(n => {
      if (!connected.has(n.id)) issues.push(`孤立节点: ${n.label}`);
    });

    // 简单环检测（边是否形成自回环）
    edges.forEach(e => {
      if (e.source === e.target) issues.push(`自环边: ${e.source} → ${e.target}`);
    });

    setValidation({ valid: issues.length === 0, issues });
  }, [nodes, edges]);

  // 模板导入
  const handleTemplateImport = useCallback((templateId: string) => {
    const templates: Record<string, { nodes: CanvasNode[]; edges: CanvasEdge[]; name: string }> = {
      standard: {
        name: '标准开发流',
        nodes: [
          { id: 'plan', type: 'planner', label: '规划', x: 150, y: 20, config: {} },
          { id: 'code', type: 'coder', label: '编码', x: 150, y: 120, config: {} },
          { id: 'test', type: 'tester', label: '测试', x: 150, y: 220, config: {} },
          { id: 'reflect', type: 'reflector', label: '反思', x: 400, y: 220, config: {} },
          { id: 'integrate', type: 'integrator', label: '集成', x: 150, y: 340, config: {} },
          { id: 'summary', type: 'summarizer', label: '报告', x: 150, y: 460, config: {} },
        ],
        edges: [
          { id: 'e1', source: 'plan', target: 'code', label: '', condition: '' },
          { id: 'e2', source: 'code', target: 'test', label: '', condition: '' },
          { id: 'e3', source: 'test', target: 'reflect', label: '失败', condition: 'false' },
          { id: 'e4', source: 'test', target: 'integrate', label: '通过', condition: 'true' },
          { id: 'e5', source: 'reflect', target: 'code', label: '', condition: '' },
          { id: 'e6', source: 'integrate', target: 'summary', label: '', condition: '' },
        ],
      },
      'test-fix': {
        name: '纯测试修复流',
        nodes: [
          { id: 'test', type: 'tester', label: '测试', x: 150, y: 20, config: {} },
          { id: 'reflect', type: 'reflector', label: '反思', x: 150, y: 140, config: {} },
          { id: 'code', type: 'coder', label: '修复', x: 150, y: 260, config: {} },
          { id: 'integrate', type: 'integrator', label: '提交', x: 400, y: 140, config: {} },
        ],
        edges: [
          { id: 'e1', source: 'test', target: 'reflect', label: '', condition: '' },
          { id: 'e2', source: 'reflect', target: 'code', label: '', condition: '' },
          { id: 'e3', source: 'code', target: 'test', label: '', condition: '' },
          { id: 'e4', source: 'test', target: 'integrate', label: '通过', condition: 'true' },
        ],
      },
      refactor: {
        name: '代码重构流',
        nodes: [
          { id: 'plan', type: 'planner', label: '规划', x: 150, y: 20, config: {} },
          { id: 'code', type: 'coder', label: '重构', x: 150, y: 120, config: {} },
          { id: 'test', type: 'tester', label: '回归测试', x: 150, y: 220, config: {} },
          { id: 'review', type: 'reviewer', label: '审查', x: 150, y: 340, config: {} },
          { id: 'approval', type: 'approval', label: '审批', x: 400, y: 340, config: {} },
          { id: 'reflect', type: 'reflector', label: '修正', x: 400, y: 460, config: {} },
          { id: 'summary', type: 'summarizer', label: '报告', x: 150, y: 500, config: {} },
        ],
        edges: [
          { id: 'e1', source: 'plan', target: 'code', label: '', condition: '' },
          { id: 'e2', source: 'code', target: 'test', label: '', condition: '' },
          { id: 'e3', source: 'test', target: 'review', label: '通过', condition: 'true' },
          { id: 'e4', source: 'test', target: 'reflect', label: '失败', condition: 'false' },
          { id: 'e5', source: 'review', target: 'approval', label: '', condition: '' },
          { id: 'e6', source: 'approval', target: 'summary', label: '', condition: '' },
          { id: 'e7', source: 'reflect', target: 'code', label: '', condition: '' },
        ],
      },
    };

    const tmpl = templates[templateId];
    if (tmpl) {
      setNodes(tmpl.nodes);
      setEdges(tmpl.edges);
      setName(tmpl.name);
      setVersion(1);
      setShowTemplates(false);
    }
  }, []);

  // 保存
  const handleSave = useCallback(() => {
    handleValidate();
    onSave({ nodes, edges, name, version: version + 1 });
    setVersion(v => v + 1);
  }, [nodes, edges, name, version, onSave, handleValidate]);

  return (
    <div style={styles.container}>
      {/* 顶栏 */}
      <div style={styles.toolbar}>
        <input
          value={name}
          onChange={e => setName(e.target.value)}
          style={styles.nameInput}
          placeholder="工作流名称"
        />
        <span style={styles.version}>v{version}</span>

        <button onClick={() => setShowTemplates(!showTemplates)} style={styles.toolBtn}>📦 模板</button>
        <button onClick={handleValidate} style={styles.toolBtn}>✅ 校验</button>
        <button onClick={handleSave} style={{ ...styles.toolBtn, background: '#6c5ce7', color: '#fff' }}>💾 保存</button>
        <button onClick={onExport} style={styles.toolBtn}>📤 导出</button>
      </div>

      {/* 模板选择 */}
      {showTemplates && (
        <div style={styles.templatePanel}>
          <div onClick={() => handleTemplateImport('standard')} style={styles.templateItem}>
            <strong>标准开发流</strong>
            <span style={styles.templateDesc}>Plan→Code→Test→Reflect→Integrate→Summary</span>
          </div>
          <div onClick={() => handleTemplateImport('test-fix')} style={styles.templateItem}>
            <strong>纯测试修复流</strong>
            <span style={styles.templateDesc}>Test→Reflect→Code 循环</span>
          </div>
          <div onClick={() => handleTemplateImport('refactor')} style={styles.templateItem}>
            <strong>代码重构流</strong>
            <span style={styles.templateDesc}>带审查和审批的重构流程</span>
          </div>
        </div>
      )}

      {/* 校验结果 */}
      {!validation.valid && (
        <div style={styles.validationPanel}>
          <div style={styles.validationTitle}>⚠️ DAG 校验问题 ({validation.issues.length})</div>
          {validation.issues.map((issue, i) => (
            <div key={i} style={styles.validationIssue}>• {issue}</div>
          ))}
        </div>
      )}

      {/* 主区域 */}
      <div style={styles.main}>
        <NodePalette onDragStart={() => {}} />

        <div
          ref={canvasRef}
          style={{
            ...styles.canvas,
            cursor: connecting ? 'crosshair' : 'default',
          }}
          onDrop={handleDrop}
          onDragOver={handleDragOver}
        >
          {/* 网格背景 */}
          <svg style={styles.svgLayer}>
            {edges.map(edge => {
              const src = nodes.find(n => n.id === edge.source);
              const tgt = nodes.find(n => n.id === edge.target);
              if (!src || !tgt) return null;
              const sx = src.x + 70, sy = src.y + 25;
              const tx = tgt.x + 70, ty = tgt.y + 25;
              const mx = (sx + tx) / 2;
              return (
                <g key={edge.id}>
                  <line x1={sx} y1={sy} x2={tx} y2={ty} stroke="#999" strokeWidth="2" markerEnd="url(#arrow)" />
                  {edge.label && (
                    <text x={mx} y={(sy+ty)/2 - 6} textAnchor="middle" fontSize="10" fill="#666">{edge.label}</text>
                  )}
                </g>
              );
            })}
            <defs>
              <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto">
                <path d="M 0 0 L 10 5 L 0 10 z" fill="#999" />
              </marker>
            </defs>
          </svg>

          {/* 节点 */}
          {nodes.map(node => (
            <div
              key={node.id}
              style={{
                ...styles.node,
                left: node.x, top: node.y,
                borderColor: connecting === node.id ? '#6c5ce7' : (NODE_COLORS[node.type] || '#999') + '60',
                background: selectedNode === node.id ? (NODE_COLORS[node.type] || '#999') + '15' : '#fff',
                boxShadow: selectedNode === node.id ? `0 0 0 2px ${NODE_COLORS[node.type] || '#999'}40` : 'none',
              }}
              onMouseDown={e => handleNodeMouseDown(node.id, e)}
              onDoubleClick={() => handleNodeDoubleClick(node.id)}
            >
              <span style={styles.nodeIcon}>{NODE_ICONS[node.type] || '⚙️'}</span>
              <span style={{ ...styles.nodeLabel, color: NODE_COLORS[node.type] || '#333' }}>
                {node.label}
              </span>
              <span style={styles.nodeType}>{node.type}</span>
            </div>
          ))}

          {nodes.length === 0 && (
            <div style={styles.empty}>
              拖拽左侧节点到此处，或从模板导入
            </div>
          )}
        </div>
      </div>

      <ApprovalModal
        isOpen={approvalOpen}
        request={null}
        onApprove={() => setApprovalOpen(false)}
        onReject={() => setApprovalOpen(false)}
      />
    </div>
  );
};

const styles: Record<string, React.CSSProperties> = {
  container: { display: 'flex', flexDirection: 'column', height: '100%' },
  toolbar: {
    display: 'flex',
    alignItems: 'center',
    gap: 8,
    padding: '10px 16px',
    background: '#fff',
    borderBottom: '1px solid #e8e8e8',
  },
  nameInput: {
    padding: '6px 10px',
    border: '1px solid #ddd',
    borderRadius: 6,
    fontSize: 14,
    fontWeight: 600,
    width: 180,
    outline: 'none',
  },
  version: {
    fontSize: 11,
    color: '#aaa',
    background: '#f0f0f0',
    padding: '2px 8px',
    borderRadius: 10,
  },
  toolBtn: {
    padding: '6px 14px',
    border: '1px solid #ddd',
    borderRadius: 6,
    background: '#f8f8f8',
    cursor: 'pointer',
    fontSize: 13,
  },
  templatePanel: {
    padding: '8px 16px',
    background: '#f8f9fa',
    borderBottom: '1px solid #eee',
    display: 'flex',
    gap: 10,
  },
  templateItem: {
    padding: '8px 14px',
    background: '#fff',
    borderRadius: 8,
    border: '1px solid #e0e0e0',
    cursor: 'pointer',
    display: 'flex',
    flexDirection: 'column',
    gap: 2,
  },
  templateDesc: { fontSize: 11, color: '#888' },
  validationPanel: {
    padding: '8px 16px',
    background: '#fff5f5',
    borderBottom: '1px solid #fed7d7',
  },
  validationTitle: { fontSize: 12, fontWeight: 600, color: '#d63031', marginBottom: 4 },
  validationIssue: { fontSize: 11, color: '#555', marginBottom: 2 },
  main: { display: 'flex', flex: 1, overflow: 'hidden' },
  canvas: {
    flex: 1,
    position: 'relative',
    background: '#fafbfc',
    backgroundImage: 'radial-gradient(#e0e0e0 1px, transparent 1px)',
    backgroundSize: '20px 20px',
    overflow: 'auto',
    minHeight: 500,
  },
  svgLayer: {
    position: 'absolute',
    inset: 0,
    width: '100%',
    height: '100%',
    pointerEvents: 'none',
  },
  node: {
    position: 'absolute',
    width: 140,
    height: 50,
    borderRadius: 10,
    border: '1.5px solid',
    display: 'flex',
    alignItems: 'center',
    padding: '0 10px',
    gap: 6,
    cursor: 'move',
    userSelect: 'none',
    zIndex: 10,
    transition: 'box-shadow 0.15s',
  },
  nodeIcon: { fontSize: 16, flexShrink: 0 },
  nodeLabel: { fontSize: 12, fontWeight: 600, flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' },
  nodeType: { fontSize: 9, color: '#bbb', flexShrink: 0 },
  empty: {
    position: 'absolute',
    inset: 0,
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    color: '#ccc',
    fontSize: 16,
  },
};
