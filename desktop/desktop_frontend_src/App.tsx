/**
 * LoveFlow Loop 2.0 — Desktop V1.0 只读监控面板
 * 实时展示 Loop 状态、文件变更、测试报告、API 统计
 */
import React, { useState, useEffect, useCallback } from 'react';
import { ReadOnlyMonitorPanel } from './components/ReadOnlyMonitorPanel';
import { ChangeTimeline } from './components/ChangeTimeline';
import { LiveExecutionView } from './components/LiveExecutionView';
import { CostDashboard } from './components/CostDashboard';
import { TestReportPanel } from './components/TestReportPanel';
import { ModelConfigModal } from './components/ModelConfigModal';

interface AppState {
  status: 'idle' | 'running' | 'completed' | 'failed';
  current_step: string;
  step_count: number;
  test_pass_rate: number;
  duration_seconds: number;
  api_calls: number;
  errors: string[];
  logs: Array<{ timestamp: number; level: string; message: string }>;
  changes: Array<{ patch_id: string; file_path: string; operation: string; timestamp: number }>;
  cost_stats: {
    api_calls: number;
    cache_hits: number;
    total_input_tokens: number;
    total_output_tokens: number;
    repair_attempts: number;
    repair_successes: number;
  };
  test_report: any | null;
  model_configured: boolean;
}

const DEFAULT_STATE: AppState = {
  status: 'idle',
  current_step: '',
  step_count: 0,
  test_pass_rate: 0,
  duration_seconds: 0,
  api_calls: 0,
  errors: [],
  logs: [],
  changes: [],
  cost_stats: { api_calls: 0, cache_hits: 0, total_input_tokens: 0, total_output_tokens: 0, repair_attempts: 0, repair_successes: 0 },
  test_report: null,
  model_configured: false,
};

export const App: React.FC = () => {
  const [state, setState] = useState<AppState>(DEFAULT_STATE);
  const [configOpen, setConfigOpen] = useState(false);

  // SSE 事件监听
  useEffect(() => {
    // 通过 Tauri IPC 或后端 SSE 接收事件
    // 这里用轮询模拟（实际通过 window.__TAURI__ 或 EventSource）
    const checkConfig = async () => {
      try {
        // @ts-ignore
        if (window.__TAURI__) {
          // @ts-ignore
          const { invoke } = window.__TAURI__.tauri;
          const configured = await invoke('check_config');
          setState(s => ({ ...s, model_configured: configured }));
        }
      } catch {}
    };

    checkConfig();
    const interval = setInterval(checkConfig, 5000);
    return () => clearInterval(interval);
  }, []);

  const handleRefresh = useCallback(() => {
    // 手动刷新：从后端拉取最新状态
    // 实际通过 Tauri invoke 或 HTTP GET 实现
  }, []);

  const handleRollback = useCallback((patchId: string) => {
    // 调用后端回滚
    // invoke('rollback', { patchId })
  }, []);

  const handleRollbackAll = useCallback(() => {
    // invoke('rollback_all')
  }, []);

  // 公开方法给外部调用（通过 window 事件或 IPC）
  useEffect(() => {
    // @ts-ignore
    window.__loveflow_update = (newState: Partial<AppState>) => {
      setState(s => ({ ...s, ...newState }));
    };
    return () => {
      // @ts-ignore
      delete window.__loveflow_update;
    };
  }, []);

  if (!state.model_configured) {
    return (
      <div style={styles.container}>
        <div style={styles.emptyState}>
          <h2>🤖 LoveFlow Loop 2.0</h2>
          <p>请先配置模型接入</p>
          <button onClick={() => setConfigOpen(true)} style={styles.configBtn}>
            ⚙️ 配置模型
          </button>
          <ModelConfigModal
            isOpen={configOpen}
            onSave={(cfg) => {
              setConfigOpen(false);
              setState(s => ({ ...s, model_configured: true }));
            }}
            onClose={() => setConfigOpen(false)}
          />
        </div>
      </div>
    );
  }

  return (
    <div style={styles.container}>
      {/* 顶栏 */}
      <div style={styles.topBar}>
        <h2 style={styles.appTitle}>🤖 LoveFlow Loop 2.0</h2>
        <div style={styles.topActions}>
          <button onClick={() => setConfigOpen(true)} style={styles.topBtn}>⚙️ 配置</button>
          <button onClick={handleRefresh} style={styles.topBtn}>🔄 刷新</button>
        </div>
      </div>

      {/* 主体网格 */}
      <div style={styles.grid}>
        <div style={styles.leftCol}>
          <ReadOnlyMonitorPanel state={state} onRequestRefresh={handleRefresh} />
          <CostDashboard stats={state.cost_stats} />
          <TestReportPanel report={state.test_report} />
        </div>
        <div style={styles.rightCol}>
          <LiveExecutionView logs={state.logs} isRunning={state.status === 'running'} />
          <ChangeTimeline
            changes={state.changes}
            onRollback={handleRollback}
            onRollbackAll={handleRollbackAll}
          />
        </div>
      </div>

      <ModelConfigModal
        isOpen={configOpen}
        onSave={() => setConfigOpen(false)}
        onClose={() => setConfigOpen(false)}
      />
    </div>
  );
};

const styles: Record<string, React.CSSProperties> = {
  container: {
    maxWidth: 1200,
    margin: '0 auto',
    padding: 16,
    fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
    background: '#f5f6fa',
    minHeight: '100vh',
  },
  topBar: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 16,
    padding: '12px 0',
  },
  appTitle: { margin: 0, fontSize: 20, color: '#1a1a2e' },
  topActions: { display: 'flex', gap: 8 },
  topBtn: {
    padding: '6px 14px',
    border: '1px solid #ddd',
    borderRadius: 8,
    background: '#fff',
    cursor: 'pointer',
    fontSize: 13,
  },
  grid: {
    display: 'grid',
    gridTemplateColumns: '1fr 1fr',
    gap: 16,
  },
  leftCol: {},
  rightCol: {},
  emptyState: {
    textAlign: 'center',
    paddingTop: '20vh',
  },
  configBtn: {
    marginTop: 16,
    padding: '12px 32px',
    border: 'none',
    borderRadius: 10,
    background: '#6c5ce7',
    color: '#fff',
    fontSize: 16,
    cursor: 'pointer',
  },
};
