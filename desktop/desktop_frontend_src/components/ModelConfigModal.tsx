/**
 * LoveFlow Loop 2.0 — Desktop 模型配置界面
 * 像 Claude Code 一样，填写 api_key + base_url + model 即可接入任意兼容模型
 */
import React, { useState, useEffect } from 'react';

interface ModelConfig {
  api_key: string;
  model: string;
  base_url: string;
}

const PRESET_MODELS = [
  { label: 'Claude Sonnet 4', value: 'claude-sonnet-4-20250514', provider: 'Anthropic' },
  { label: 'Claude Opus 4', value: 'claude-opus-4-20250514', provider: 'Anthropic' },
  { label: 'Claude Haiku 3.5', value: 'claude-haiku-3-5-20241022', provider: 'Anthropic' },
  { label: 'GPT-4o', value: 'gpt-4o', provider: 'OpenAI' },
  { label: 'GPT-4o mini', value: 'gpt-4o-mini', provider: 'OpenAI' },
  { label: 'DeepSeek V3', value: 'deepseek-chat', provider: 'OpenAI Compatible' },
  { label: 'Gemini 2.0 Flash', value: 'gemini-2.0-flash', provider: 'OpenAI Compatible' },
];

const KNOWN_BASE_URLS: Record<string, string> = {
  'claude-sonnet-4-20250514': 'https://api.anthropic.com',
  'claude-opus-4-20250514': 'https://api.anthropic.com',
  'claude-haiku-3-5-20241022': 'https://api.anthropic.com',
  'gpt-4o': 'https://api.openai.com/v1',
  'gpt-4o-mini': 'https://api.openai.com/v1',
  'deepseek-chat': 'https://api.deepseek.com/v1',
  'deepseek-v4-pro': 'https://api.deepseek.com/v1',
};

interface Props {
  isOpen: boolean;
  onSave: (config: ModelConfig) => void;
  onClose: () => void;
  initialConfig?: Partial<ModelConfig>;
}

export const ModelConfigModal: React.FC<Props> = ({ isOpen, onSave, onClose, initialConfig }) => {
  const [apiKey, setApiKey] = useState(initialConfig?.api_key || '');
  const [model, setModel] = useState(initialConfig?.model || 'claude-sonnet-4-20250514');
  const [baseUrl, setBaseUrl] = useState(initialConfig?.base_url || '');
  const [useCustomModel, setUseCustomModel] = useState(false);
  const [showApiKey, setShowApiKey] = useState(false);

  useEffect(() => {
    // 选择预设模型时自动填充 base_url
    if (!useCustomModel && KNOWN_BASE_URLS[model]) {
      setBaseUrl(KNOWN_BASE_URLS[model]);
    }
  }, [model, useCustomModel]);

  const handleSave = () => {
    if (!apiKey.trim() || !baseUrl.trim()) return;
    onSave({
      api_key: apiKey.trim(),
      model: model.trim(),
      base_url: baseUrl.trim() || '',
    });
  };

  const selectedPreset = PRESET_MODELS.find(p => p.value === model);

  if (!isOpen) return null;

  return (
    <div style={styles.overlay}>
      <div style={styles.modal}>
        <h2 style={styles.title}>⚙️ 模型接入配置</h2>
        <p style={styles.subtitle}>配置 api_key + base_url + model 即可接入任意兼容模型</p>

        {/* API Key */}
        <div style={styles.field}>
          <label style={styles.label}>API Key *</label>
          <div style={styles.inputRow}>
            <input
              type={showApiKey ? 'text' : 'password'}
              value={apiKey}
              onChange={e => setApiKey(e.target.value)}
              placeholder="sk-..."
              style={styles.input}
            />
            <button
              onClick={() => setShowApiKey(!showApiKey)}
              style={styles.toggleBtn}
            >
              {showApiKey ? '🙈' : '👁'}
            </button>
          </div>
        </div>

        {/* 预设模型选择 */}
        <div style={styles.field}>
          <label style={styles.label}>模型</label>
          <select
            value={useCustomModel ? '__custom__' : model}
            onChange={e => {
              const v = e.target.value;
              if (v === '__custom__') {
                setUseCustomModel(true);
              } else {
                setUseCustomModel(false);
                setModel(v);
              }
            }}
            style={{ ...styles.input, ...styles.select }}
          >
            {PRESET_MODELS.map(m => (
              <option key={m.value} value={m.value}>
                {m.label} ({m.provider})
              </option>
            ))}
            <option value="__custom__">🖊 自定义模型名称...</option>
          </select>
        </div>

        {/* 自定义模型名 */}
        {useCustomModel && (
          <div style={styles.field}>
            <label style={styles.label}>自定义模型名称</label>
            <input
              type="text"
              value={model}
              onChange={e => setModel(e.target.value)}
              placeholder="your-model-name"
              style={styles.input}
            />
          </div>
        )}

        {/* Base URL */}
        <div style={styles.field}>
          <label style={styles.label}>
            Base URL *
            <span style={styles.hint}>（必填）</span>
          </label>
          <input
            type="text"
            value={baseUrl}
            onChange={e => setBaseUrl(e.target.value)}
            placeholder="https://api.anthropic.com"
            style={styles.input}
          />
          <div style={styles.urlHints}>
            <span style={styles.urlHint}>Anthropic: https://api.anthropic.com</span>
            <span style={styles.urlHint}>OpenAI: https://api.openai.com/v1</span>
            <span style={styles.urlHint}>DeepSeek: https://api.deepseek.com/v1</span>
            <span style={styles.urlHint}>中转/代理: https://your-proxy.com/v1</span>
            <span style={styles.urlHint}>本地 Ollama: http://localhost:11434/v1</span>
          </div>
        </div>

        {/* 当前配置预览 */}
        <div style={styles.preview}>
          <div style={styles.previewTitle}>当前配置</div>
          <code style={styles.previewCode}>
            {JSON.stringify({
              api_key: apiKey ? apiKey.slice(0, 12) + '***' : '(未设置)',
              model,
              base_url: baseUrl || '(auto-detect)',
            }, null, 2)}
          </code>
        </div>

        {/* 按钮 */}
        <div style={styles.buttons}>
          <button onClick={onClose} style={styles.cancelBtn}>
            取消
          </button>
          <button
            onClick={handleSave}
            disabled={!apiKey.trim()}
            style={{
              ...styles.saveBtn,
              opacity: apiKey.trim() ? 1 : 0.5,
            }}
          >
            ✅ 保存配置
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
    zIndex: 1000,
  },
  modal: {
    background: '#fff',
    borderRadius: 12,
    padding: 32,
    width: 520,
    maxWidth: '90vw',
    maxHeight: '90vh',
    overflowY: 'auto',
    boxShadow: '0 20px 60px rgba(0,0,0,0.2)',
  },
  title: {
    margin: 0,
    fontSize: 22,
    fontWeight: 600,
    color: '#1a1a2e',
  },
  subtitle: {
    margin: '8px 0 24px',
    fontSize: 13,
    color: '#888',
  },
  field: {
    marginBottom: 18,
  },
  label: {
    display: 'block',
    fontSize: 13,
    fontWeight: 500,
    color: '#333',
    marginBottom: 6,
  },
  hint: {
    fontSize: 11,
    color: '#999',
    fontWeight: 400,
    marginLeft: 6,
  },
  input: {
    width: '100%',
    padding: '10px 12px',
    fontSize: 14,
    border: '1px solid #ddd',
    borderRadius: 8,
    outline: 'none',
    boxSizing: 'border-box' as const,
    fontFamily: 'inherit',
  },
  select: {
    cursor: 'pointer',
    background: '#fff',
  },
  inputRow: {
    display: 'flex',
    gap: 8,
  },
  toggleBtn: {
    padding: '8px 12px',
    border: '1px solid #ddd',
    borderRadius: 8,
    background: '#f5f5f5',
    cursor: 'pointer',
    fontSize: 16,
  },
  urlHints: {
    marginTop: 6,
    display: 'flex',
    flexDirection: 'column' as const,
    gap: 2,
  },
  urlHint: {
    fontSize: 11,
    color: '#aaa',
  },
  preview: {
    background: '#f8f9fa',
    borderRadius: 8,
    padding: 12,
    marginBottom: 20,
  },
  previewTitle: {
    fontSize: 12,
    fontWeight: 600,
    color: '#555',
    marginBottom: 6,
  },
  previewCode: {
    fontSize: 12,
    color: '#333',
    fontFamily: 'monospace',
    whiteSpace: 'pre-wrap' as const,
  },
  buttons: {
    display: 'flex',
    gap: 12,
    justifyContent: 'flex-end',
  },
  cancelBtn: {
    padding: '10px 20px',
    border: '1px solid #ddd',
    borderRadius: 8,
    background: '#fff',
    cursor: 'pointer',
    fontSize: 14,
    color: '#666',
  },
  saveBtn: {
    padding: '10px 24px',
    border: 'none',
    borderRadius: 8,
    background: '#6c5ce7',
    color: '#fff',
    cursor: 'pointer',
    fontSize: 14,
    fontWeight: 500,
  },
};
