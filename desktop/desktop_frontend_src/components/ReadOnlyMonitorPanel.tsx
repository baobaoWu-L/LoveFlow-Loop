/**
 * V1.0 只读监控面板 — 实时展示 Loop 状态、步骤、文件变更
 */
import React from 'react';

interface LoopState {
  status: 'idle' | 'running' | 'completed' | 'failed';
  current_step: string;
  step_count: number;
  test_pass_rate: number;
  duration_seconds: number;
  api_calls: number;
  errors: string[];
}

interface Props {
  state: LoopState;
  onRequestRefresh: () => void;
}

const STATUS_COLORS: Record<string, string> = {
  idle: '#888',
  running: '#6c5ce7',
  completed: '#00b894',
  failed: '#d63031',
};

const STATUS_LABELS: Record<string, string> = {
  idle: '⏳ 等待中',
  running: '🔄 运行中',
  completed: '✅ 已完成',
  failed: '❌ 失败',
};

export const ReadOnlyMonitorPanel: React.FC<Props> = ({ state, onRequestRefresh }) => {
  return (
    <div style={styles.card}>
      <div style={styles.header}>
        <h3 style={styles.title}>📊 Loop 状态</h3>
        <button onClick={onRequestRefresh} style={styles.refreshBtn}>刷新</button>
      </div>

      {/* 状态指示 */}
      <div style={styles.statusRow}>
        <div style={{ ...styles.statusDot, background: STATUS_COLORS[state.status] }} />
        <span style={styles.statusLabel}>{STATUS_LABELS[state.status] || state.status}</span>
      </div>

      {/* 当前步骤 */}
      {state.status === 'running' && (
        <div style={styles.stepBanner}>
          ⚡ 当前: {state.current_step || '运行中...'}
        </div>
      )}

      {/* 指标 */}
      <div style={styles.metrics}>
        <Metric label="步骤数" value={String(state.step_count)} />
        <Metric label="测试通过率" value={`${(state.test_pass_rate * 100).toFixed(0)}%`} />
        <Metric label="耗时" value={`${state.duration_seconds.toFixed(1)}s`} />
        <Metric label="API 调用" value={String(state.api_calls)} />
      </div>

      {/* 决策轨迹 */}
      {state.errors.length > 0 && (
        <div style={styles.errorBox}>
          <div style={styles.errorTitle}>⚠️ 错误</div>
          {state.errors.map((e, i) => (
            <div key={i} style={styles.errorItem}>{e}</div>
          ))}
        </div>
      )}

      {/* 进度条 */}
      <div style={styles.progressBar}>
        <div style={{
          ...styles.progressFill,
          width: `${Math.min(100, (state.step_count / 15) * 100)}%`,
        }} />
      </div>
    </div>
  );
};

const Metric: React.FC<{ label: string; value: string }> = ({ label, value }) => (
  <div style={styles.metric}>
    <span style={styles.metricLabel}>{label}</span>
    <span style={styles.metricValue}>{value}</span>
  </div>
);

const styles: Record<string, React.CSSProperties> = {
  card: {
    background: '#fff',
    borderRadius: 12,
    padding: 20,
    border: '1px solid #e8e8e8',
    marginBottom: 16,
  },
  header: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 16,
  },
  title: { margin: 0, fontSize: 16, color: '#1a1a2e' },
  refreshBtn: {
    padding: '4px 12px',
    border: '1px solid #ddd',
    borderRadius: 6,
    background: '#f8f8f8',
    cursor: 'pointer',
    fontSize: 12,
  },
  statusRow: { display: 'flex', alignItems: 'center', gap: 10, marginBottom: 12 },
  statusDot: { width: 12, height: 12, borderRadius: 6 },
  statusLabel: { fontSize: 15, fontWeight: 600, color: '#333' },
  stepBanner: {
    background: '#f0edff',
    borderRadius: 8,
    padding: '8px 12px',
    fontSize: 13,
    color: '#6c5ce7',
    marginBottom: 12,
  },
  metrics: {
    display: 'grid',
    gridTemplateColumns: '1fr 1fr',
    gap: 10,
    marginBottom: 12,
  },
  metric: {
    background: '#f8f9fa',
    borderRadius: 8,
    padding: '10px 12px',
    display: 'flex',
    flexDirection: 'column' as const,
    gap: 4,
  },
  metricLabel: { fontSize: 11, color: '#888', textTransform: 'uppercase' as const },
  metricValue: { fontSize: 18, fontWeight: 700, color: '#1a1a2e' },
  errorBox: {
    background: '#fff5f5',
    borderRadius: 8,
    padding: 12,
    marginBottom: 12,
    border: '1px solid #fed7d7',
  },
  errorTitle: { fontSize: 13, fontWeight: 600, color: '#d63031', marginBottom: 6 },
  errorItem: { fontSize: 12, color: '#555', marginBottom: 3, wordBreak: 'break-all' as const },
  progressBar: {
    height: 4,
    background: '#eee',
    borderRadius: 2,
    overflow: 'hidden',
  },
  progressFill: {
    height: '100%',
    background: 'linear-gradient(90deg, #6c5ce7, #a29bfe)',
    borderRadius: 2,
    transition: 'width 0.3s',
  },
};
