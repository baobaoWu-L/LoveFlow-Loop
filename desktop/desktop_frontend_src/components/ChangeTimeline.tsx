/**
 * V1.0 变更时间轴 — 可视化文件变更历史，支持一键回退到任意中间态
 */
import React, { useState } from 'react';

interface FileChange {
  patch_id: string;
  file_path: string;
  operation: 'create' | 'modify' | 'delete';
  timestamp: number;
  task_id?: string;
}

interface Props {
  changes: FileChange[];
  onRollback: (patchId: string) => void;
  onRollbackAll: () => void;
}

const OP_ICONS: Record<string, string> = {
  create: '➕',
  modify: '✏️',
  delete: '🗑',
};

const OP_COLORS: Record<string, string> = {
  create: '#00b894',
  modify: '#6c5ce7',
  delete: '#d63031',
};

export const ChangeTimeline: React.FC<Props> = ({ changes, onRollback, onRollbackAll }) => {
  const [confirming, setConfirming] = useState<string | null>(null);

  if (changes.length === 0) {
    return (
      <div style={styles.card}>
        <h3 style={styles.title}>📝 变更时间轴</h3>
        <p style={styles.empty}>暂无变更记录。运行 Loop 后变更将显示在这里。</p>
      </div>
    );
  }

  const sorted = [...changes].sort((a, b) => b.timestamp - a.timestamp);

  return (
    <div style={styles.card}>
      <div style={styles.header}>
        <h3 style={styles.title}>📝 变更时间轴</h3>
        {changes.length > 0 && (
          <button onClick={onRollbackAll} style={styles.rollbackAllBtn}>
            回滚全部 ({changes.length})
          </button>
        )}
      </div>

      <div style={styles.timeline}>
        {sorted.map((change, i) => (
          <div key={change.patch_id || i} style={styles.entry}>
            <div style={styles.line}>
              <div style={{ ...styles.dot, background: OP_COLORS[change.operation] }} />
              {i < sorted.length - 1 && <div style={styles.connector} />}
            </div>

            <div style={styles.content}>
              <div style={styles.opRow}>
                <span style={{ ...styles.opBadge, background: OP_COLORS[change.operation] + '18', color: OP_COLORS[change.operation] }}>
                  {OP_ICONS[change.operation]} {change.operation}
                </span>
                <span style={styles.time}>
                  {new Date(change.timestamp * 1000).toLocaleTimeString()}
                </span>
              </div>

              <div style={styles.filePath}>{change.file_path}</div>

              {confirming === change.patch_id ? (
                <div style={styles.confirm}>
                  <span style={styles.confirmText}>确认回滚？</span>
                  <button onClick={() => { onRollback(change.patch_id); setConfirming(null); }} style={styles.confirmYes}>是</button>
                  <button onClick={() => setConfirming(null)} style={styles.confirmNo}>否</button>
                </div>
              ) : (
                <button onClick={() => setConfirming(change.patch_id)} style={styles.rollbackBtn}>
                  回滚至此
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};

const styles: Record<string, React.CSSProperties> = {
  card: {
    background: '#fff',
    borderRadius: 12,
    padding: 20,
    border: '1px solid #e8e8e8',
    marginBottom: 16,
  },
  header: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 },
  title: { margin: 0, fontSize: 16, color: '#1a1a2e' },
  empty: { color: '#999', fontSize: 13, textAlign: 'center', padding: '20px 0' },
  rollbackAllBtn: {
    padding: '4px 12px',
    background: '#fff5f5',
    border: '1px solid #fed7d7',
    borderRadius: 6,
    color: '#d63031',
    cursor: 'pointer',
    fontSize: 12,
  },
  timeline: { position: 'relative' as const },
  entry: { display: 'flex', gap: 12, marginBottom: 4 },
  line: { display: 'flex', flexDirection: 'column' as const, alignItems: 'center', width: 24, flexShrink: 0 },
  dot: { width: 10, height: 10, borderRadius: 5, flexShrink: 0 },
  connector: { width: 2, flex: 1, background: '#e0e0e0', minHeight: 20 },
  content: { flex: 1, paddingBottom: 12 },
  opRow: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 },
  opBadge: {
    fontSize: 11,
    padding: '2px 8px',
    borderRadius: 10,
    fontWeight: 500,
  },
  time: { fontSize: 11, color: '#aaa' },
  filePath: { fontSize: 13, color: '#333', fontFamily: 'monospace', marginBottom: 4 },
  rollbackBtn: {
    fontSize: 11,
    padding: '2px 8px',
    border: '1px solid #ddd',
    borderRadius: 4,
    background: '#f8f8f8',
    cursor: 'pointer',
    color: '#888',
  },
  confirm: { display: 'flex', alignItems: 'center', gap: 6, marginTop: 4 },
  confirmText: { fontSize: 12, color: '#d63031' },
  confirmYes: {
    padding: '2px 10px',
    border: 'none',
    borderRadius: 4,
    background: '#d63031',
    color: '#fff',
    cursor: 'pointer',
    fontSize: 11,
  },
  confirmNo: {
    padding: '2px 10px',
    border: '1px solid #ddd',
    borderRadius: 4,
    background: '#fff',
    cursor: 'pointer',
    fontSize: 11,
  },
};
