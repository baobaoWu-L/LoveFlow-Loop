/**
 * 测试报告面板 — 展示测试结果、失败详情、覆盖率
 */
import React from 'react';

interface TestCase {
  name: string;
  status: 'passed' | 'failed' | 'skipped';
  error_message?: string;
  duration_ms: number;
}

interface TestReport {
  language: string;
  test_runner: string;
  total_tests: number;
  passed: number;
  failed: number;
  skipped: number;
  pass_rate: number;
  coverage_percentage?: number;
  duration_ms: number;
  failed_tests: TestCase[];
}

interface Props {
  report: TestReport | null;
}

export const TestReportPanel: React.FC<Props> = ({ report }) => {
  if (!report) {
    return (
      <div style={styles.card}>
        <h3 style={styles.title}>🧪 测试报告</h3>
        <p style={styles.empty}>暂无测试结果。运行 Loop 后测试结果将显示在这里。</p>
      </div>
    );
  }

  const passColor = report.pass_rate >= 0.9 ? '#00b894' : report.pass_rate >= 0.6 ? '#e17055' : '#d63031';

  return (
    <div style={styles.card}>
      <h3 style={styles.title}>🧪 测试报告</h3>

      {/* 总览 */}
      <div style={styles.overview}>
        <div style={styles.passRing}>
          <svg width="60" height="60" viewBox="0 0 60 60">
            <circle cx="30" cy="30" r="26" fill="none" stroke="#eee" strokeWidth="4" />
            <circle cx="30" cy="30" r="26" fill="none" stroke={passColor} strokeWidth="4"
              strokeDasharray={`${report.pass_rate * 163} 163`} strokeLinecap="round"
              transform="rotate(-90 30 30)" />
            <text x="30" y="30" textAnchor="middle" dy="5" fontSize="14" fontWeight="700" fill={passColor}>
              {(report.pass_rate * 100).toFixed(0)}%
            </text>
          </svg>
        </div>
        <div style={styles.overviewStats}>
          <div style={styles.overviewRow}>
            <span style={{ ...styles.overviewDot, background: '#00b894' }} />
            <span>通过: {report.passed}</span>
          </div>
          <div style={styles.overviewRow}>
            <span style={{ ...styles.overviewDot, background: '#d63031' }} />
            <span>失败: {report.failed}</span>
          </div>
          <div style={styles.overviewRow}>
            <span style={{ ...styles.overviewDot, background: '#dfe6e9' }} />
            <span>跳过: {report.skipped}</span>
          </div>
        </div>
      </div>

      {/* 详情 */}
      <div style={styles.details}>
        <Detail label="框架" value={report.test_runner} />
        <Detail label="总数" value={String(report.total_tests)} />
        <Detail label="耗时" value={`${report.duration_ms.toFixed(0)}ms`} />
        {report.coverage_percentage !== undefined && (
          <Detail label="覆盖率" value={`${report.coverage_percentage.toFixed(1)}%`} />
        )}
      </div>

      {/* 失败测试 */}
      {report.failed_tests.length > 0 && (
        <div style={styles.failSection}>
          <div style={styles.failTitle}>❌ 失败测试 ({report.failed_tests.length})</div>
          {report.failed_tests.map((tc, i) => (
            <div key={i} style={styles.failItem}>
              <div style={styles.failName}>{tc.name}</div>
              {tc.error_message && (
                <div style={styles.failMsg}>{tc.error_message.slice(0, 200)}</div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

const Detail: React.FC<{ label: string; value: string }> = ({ label, value }) => (
  <div style={styles.detail}>
    <span style={styles.detailLabel}>{label}</span>
    <span style={styles.detailValue}>{value}</span>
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
  title: { margin: '0 0 16px', fontSize: 16, color: '#1a1a2e' },
  empty: { color: '#999', fontSize: 13, textAlign: 'center', padding: '20px 0' },
  overview: { display: 'flex', gap: 20, alignItems: 'center', marginBottom: 16 },
  passRing: { flexShrink: 0 },
  overviewStats: { display: 'flex', flexDirection: 'column', gap: 6 },
  overviewRow: { display: 'flex', alignItems: 'center', gap: 6, fontSize: 13, color: '#333' },
  overviewDot: { width: 8, height: 8, borderRadius: 4 },
  details: {
    display: 'grid',
    gridTemplateColumns: '1fr 1fr',
    gap: 8,
    marginBottom: 12,
  },
  detail: {
    display: 'flex',
    justifyContent: 'space-between',
    padding: '6px 10px',
    background: '#f8f9fa',
    borderRadius: 6,
    fontSize: 12,
  },
  detailLabel: { color: '#888' },
  detailValue: { color: '#333', fontWeight: 600 },
  failSection: {
    background: '#fff5f5',
    borderRadius: 8,
    padding: 12,
    border: '1px solid #fed7d7',
  },
  failTitle: { fontSize: 13, fontWeight: 600, color: '#d63031', marginBottom: 8 },
  failItem: { marginBottom: 8, padding: '6px 8px', background: '#fff', borderRadius: 4 },
  failName: { fontSize: 12, fontWeight: 600, color: '#333', fontFamily: 'monospace', marginBottom: 2 },
  failMsg: { fontSize: 11, color: '#888', wordBreak: 'break-all' },
};
