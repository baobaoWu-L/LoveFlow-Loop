/**
 * 实时执行视图 — 展示 Loop 当前正在做什么，类似终端输出流
 */
import React, { useEffect, useRef } from 'react';

interface LogEntry {
  timestamp: number;
  level: 'info' | 'success' | 'error' | 'warn';
  message: string;
}

interface Props {
  logs: LogEntry[];
  isRunning: boolean;
}

const LEVEL_ICONS: Record<string, string> = {
  info: 'ℹ️',
  success: '✅',
  error: '❌',
  warn: '⚠️',
};

const LEVEL_COLORS: Record<string, string> = {
  info: '#444',
  success: '#00b894',
  error: '#d63031',
  warn: '#e17055',
};

export const LiveExecutionView: React.FC<Props> = ({ logs, isRunning }) => {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [logs.length]);

  return (
    <div style={styles.card}>
      <div style={styles.header}>
        <h3 style={styles.title}>🖥 实时执行</h3>
        {isRunning && <span style={styles.runningBadge}>⚡ 运行中</span>}
      </div>

      <div style={styles.terminal}>
        {logs.length === 0 ? (
          <div style={styles.empty}>等待执行...</div>
        ) : (
          logs.map((log, i) => (
            <div key={i} style={styles.line}>
              <span style={styles.time}>
                {new Date(log.timestamp * 1000).toLocaleTimeString()}
              </span>
              <span style={styles.icon}>{LEVEL_ICONS[log.level]}</span>
              <span style={{ ...styles.msg, color: LEVEL_COLORS[log.level] }}>
                {log.message}
              </span>
            </div>
          ))
        )}
        <div ref={bottomRef} />
      </div>

      {isRunning && (
        <div style={styles.loading}>
          <div style={styles.spinner} />
          <span>执行中...</span>
        </div>
      )}
    </div>
  );
};

const styles: Record<string, React.CSSProperties> = {
  card: {
    background: '#1a1a2e',
    borderRadius: 12,
    padding: 0,
    border: '1px solid #2d2d44',
    marginBottom: 16,
    overflow: 'hidden',
  },
  header: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    padding: '14px 20px',
    borderBottom: '1px solid #2d2d44',
  },
  title: { margin: 0, fontSize: 15, color: '#e0e0e0' },
  runningBadge: {
    fontSize: 11,
    padding: '2px 10px',
    background: '#6c5ce720',
    borderRadius: 10,
    color: '#a29bfe',
  },
  terminal: {
    padding: 12,
    maxHeight: 300,
    overflowY: 'auto' as const,
    fontFamily: '"Fira Code", "Cascadia Code", monospace',
    fontSize: 12,
    lineHeight: '1.6',
  },
  empty: { color: '#555', textAlign: 'center', padding: '30px 0' },
  line: {
    display: 'flex',
    gap: 8,
    padding: '2px 0',
    borderBottom: '1px solid #1f1f35',
  },
  time: { color: '#555', flexShrink: 0, minWidth: 70 },
  icon: { flexShrink: 0, width: 20, textAlign: 'center' as const },
  msg: { wordBreak: 'break-all' as const },
  loading: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
    padding: '8px 12px',
    borderTop: '1px solid #2d2d44',
    color: '#888',
    fontSize: 12,
  },
  spinner: {
    width: 14,
    height: 14,
    border: '2px solid #2d2d44',
    borderTopColor: '#6c5ce7',
    borderRadius: '50%',
    animation: 'spin 0.8s linear infinite',
  },
};
