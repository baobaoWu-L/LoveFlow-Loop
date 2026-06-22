/**
 * V1.1 审批弹窗 — Human-in-the-Loop 审批断点
 */
import React, { useState } from 'react';

interface ApprovalRequest {
  node_id: string;
  title: string;
  description: string;
  context: {
    files_changed?: string[];
    test_results?: string;
    code_diff?: string;
  };
}

interface Props {
  isOpen: boolean;
  request: ApprovalRequest | null;
  onApprove: (comment: string) => void;
  onReject: (reason: string) => void;
}

export const ApprovalModal: React.FC<Props> = ({ isOpen, request, onApprove, onReject }) => {
  const [comment, setComment] = useState('');

  if (!isOpen || !request) return null;

  return (
    <div style={styles.overlay}>
      <div style={styles.modal}>
        <div style={styles.header}>
          <h2 style={styles.title}>✋ 审批确认</h2>
          <span style={styles.badge}>暂停中</span>
        </div>

        <p style={styles.desc}>{request.title}</p>
        {request.description && (
          <p style={styles.detail}>{request.description}</p>
        )}

        {/* 上下文信息 */}
        {request.context.files_changed && (
          <div style={styles.context}>
            <div style={styles.contextTitle}>📁 变更文件</div>
            {request.context.files_changed.map((f, i) => (
              <div key={i} style={styles.fileItem}>• {f}</div>
            ))}
          </div>
        )}

        {request.context.code_diff && (
          <div style={styles.context}>
            <div style={styles.contextTitle}>📝 代码 Diff</div>
            <pre style={styles.diff}>{request.context.code_diff.slice(0, 500)}</pre>
          </div>
        )}

        {request.context.test_results && (
          <div style={styles.context}>
            <div style={styles.contextTitle}>🧪 测试结果</div>
            <pre style={styles.diff}>{request.context.test_results.slice(0, 300)}</pre>
          </div>
        )}

        {/* 备注 */}
        <textarea
          value={comment}
          onChange={e => setComment(e.target.value)}
          placeholder="添加备注（可选）"
          style={styles.textarea}
          rows={3}
        />

        {/* 按钮 */}
        <div style={styles.buttons}>
          <button onClick={() => { onReject(comment); setComment(''); }} style={styles.rejectBtn}>
            ❌ 拒绝
          </button>
          <button onClick={() => { onApprove(comment); setComment(''); }} style={styles.approveBtn}>
            ✅ 批准继续
          </button>
        </div>
      </div>
    </div>
  );
};

const styles: Record<string, React.CSSProperties> = {
  overlay: {
    position: 'fixed',
    inset: 0,
    background: 'rgba(0,0,0,0.5)',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    zIndex: 2000,
  },
  modal: {
    background: '#fff',
    borderRadius: 12,
    padding: 28,
    width: 480,
    maxWidth: '90vw',
    maxHeight: '80vh',
    overflowY: 'auto',
    boxShadow: '0 20px 60px rgba(0,0,0,0.2)',
  },
  header: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 },
  title: { margin: 0, fontSize: 18, color: '#1a1a2e' },
  badge: {
    fontSize: 11,
    padding: '2px 10px',
    background: '#ffeaa7',
    borderRadius: 10,
    color: '#d63031',
    fontWeight: 500,
  },
  desc: { fontSize: 14, color: '#333', marginBottom: 6 },
  detail: { fontSize: 13, color: '#888', marginBottom: 12 },
  context: {
    background: '#f8f9fa',
    borderRadius: 8,
    padding: 12,
    marginBottom: 12,
  },
  contextTitle: { fontSize: 12, fontWeight: 600, color: '#555', marginBottom: 6 },
  fileItem: { fontSize: 12, color: '#333', fontFamily: 'monospace', marginBottom: 2 },
  diff: {
    fontSize: 11,
    fontFamily: 'monospace',
    color: '#555',
    whiteSpace: 'pre-wrap',
    wordBreak: 'break-all',
    margin: 0,
  },
  textarea: {
    width: '100%',
    padding: 10,
    border: '1px solid #ddd',
    borderRadius: 8,
    fontSize: 13,
    fontFamily: 'inherit',
    resize: 'vertical',
    marginBottom: 16,
    boxSizing: 'border-box',
  },
  buttons: { display: 'flex', gap: 12, justifyContent: 'flex-end' },
  rejectBtn: {
    padding: '10px 20px',
    border: '1px solid #ddd',
    borderRadius: 8,
    background: '#fff',
    cursor: 'pointer',
    fontSize: 14,
    color: '#d63031',
  },
  approveBtn: {
    padding: '10px 24px',
    border: 'none',
    borderRadius: 8,
    background: '#00b894',
    color: '#fff',
    cursor: 'pointer',
    fontSize: 14,
    fontWeight: 500,
  },
};
