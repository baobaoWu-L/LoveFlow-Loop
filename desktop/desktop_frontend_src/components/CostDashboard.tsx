/**
 * 成本仪表盘 — API 调用统计、缓存命中、Token 估算
 */
import React from 'react';

interface CostStats {
  api_calls: number;
  cache_hits: number;
  total_input_tokens: number;
  total_output_tokens: number;
  repair_attempts: number;
  repair_successes: number;
}

interface Props {
  stats: CostStats;
}

export const CostDashboard: React.FC<Props> = ({ stats }) => {
  const cacheRate = stats.api_calls + stats.cache_hits > 0
    ? (stats.cache_hits / (stats.api_calls + stats.cache_hits) * 100).toFixed(0)
    : '0';

  const repairRate = stats.repair_attempts > 0
    ? (stats.repair_successes / stats.repair_attempts * 100).toFixed(0)
    : '-';

  return (
    <div style={styles.card}>
      <h3 style={styles.title}>📈 会话统计</h3>

      <div style={styles.grid}>
        <StatCard label="API 调用" value={String(stats.api_calls)} icon="🔌" color="#6c5ce7" />
        <StatCard label="缓存命中" value={String(stats.cache_hits)} icon="💾" color="#00b894" />
        <StatCard label="输入 Token" value={formatTokens(stats.total_input_tokens)} icon="📥" color="#0984e3" />
        <StatCard label="输出 Token" value={formatTokens(stats.total_output_tokens)} icon="📤" color="#e17055" />
      </div>

      <div style={styles.subStats}>
        <div style={styles.subStat}>
          <span style={styles.subLabel}>缓存命中率</span>
          <span style={styles.subValue}>{cacheRate}%</span>
        </div>
        <div style={styles.subStat}>
          <span style={styles.subLabel}>JSON 修复成功率</span>
          <span style={styles.subValue}>{repairRate}%</span>
        </div>
      </div>
    </div>
  );
};

const StatCard: React.FC<{ label: string; value: string; icon: string; color: string }> = ({ label, value, icon, color }) => (
  <div style={styles.statCard}>
    <div style={styles.statIcon}>{icon}</div>
    <div style={{ ...styles.statValue, color }}>{value}</div>
    <div style={styles.statLabel}>{label}</div>
  </div>
);

function formatTokens(n: number): string {
  if (n >= 1000000) return `${(n / 1000000).toFixed(1)}M`;
  if (n >= 1000) return `${(n / 1000).toFixed(1)}K`;
  return String(n);
}

const styles: Record<string, React.CSSProperties> = {
  card: {
    background: '#fff',
    borderRadius: 12,
    padding: 20,
    border: '1px solid #e8e8e8',
    marginBottom: 16,
  },
  title: { margin: '0 0 16px', fontSize: 16, color: '#1a1a2e' },
  grid: { display: 'grid', gridTemplateColumns: '1fr 1fr 1fr 1fr', gap: 10, marginBottom: 12 },
  statCard: {
    background: '#f8f9fa',
    borderRadius: 10,
    padding: '12px 10px',
    textAlign: 'center',
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    gap: 4,
  },
  statIcon: { fontSize: 20 },
  statValue: { fontSize: 20, fontWeight: 700 },
  statLabel: { fontSize: 11, color: '#888', textTransform: 'uppercase' },
  subStats: { display: 'flex', gap: 20 },
  subStat: { display: 'flex', gap: 6, fontSize: 12 },
  subLabel: { color: '#888' },
  subValue: { color: '#333', fontWeight: 600 },
};
