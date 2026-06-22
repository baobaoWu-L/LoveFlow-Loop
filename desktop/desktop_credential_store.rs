// LoveFlow Loop 2.0 — Desktop 配置存储
// 从 .loveflow/config.json 读取 LLM 配置（api_key + base_url + model）
// 不落明盘到系统钥匙串，保持与 CLI 一致的配置体验

use serde::{Deserialize, Serialize};
use std::path::PathBuf;

#[derive(Debug, Serialize, Deserialize, Clone)]
pub struct LLMConfig {
    pub api_key: String,
    #[serde(default = "default_model")]
    pub model: String,
    #[serde(default)]
    pub base_url: Option<String>,
}

fn default_model() -> String {
    "claude-sonnet-4-20250514".to_string()
}

#[derive(Debug, Serialize, Deserialize)]
struct LoveFlowConfig {
    llm: Option<LLMConfig>,
}

impl LLMConfig {
    /// 从 .loveflow/config.json 加载配置
    pub fn load(project_root: &PathBuf) -> Option<Self> {
        let config_path = project_root.join(".loveflow").join("config.json");
        if let Ok(content) = std::fs::read_to_string(&config_path) {
            if let Ok(cfg) = serde_json::from_str::<LoveFlowConfig>(&content) {
                return cfg.llm;
            }
        }
        // fallback: 全局配置
        let home = dirs::home_dir()?;
        let global_path = home.join(".loveflow").join("config.json");
        if let Ok(content) = std::fs::read_to_string(&global_path) {
            if let Ok(cfg) = serde_json::from_str::<LoveFlowConfig>(&content) {
                return cfg.llm;
            }
        }
        None
    }

    /// 保存配置到 .loveflow/config.json
    pub fn save(&self, project_root: &PathBuf, global: bool) -> std::io::Result<()> {
        let config_dir = if global {
            dirs::home_dir()
                .ok_or_else(|| std::io::Error::new(std::io::ErrorKind::NotFound, "no home dir"))?
                .join(".loveflow")
        } else {
            project_root.join(".loveflow")
        };
        std::fs::create_dir_all(&config_dir)?;

        let config_path = config_dir.join("config.json");
        let mut existing: LoveFlowConfig = if config_path.exists() {
            let content = std::fs::read_to_string(&config_path)?;
            serde_json::from_str(&content).unwrap_or(LoveFlowConfig { llm: None })
        } else {
            LoveFlowConfig { llm: None }
        };

        existing.llm = Some(self.clone());
        let content = serde_json::to_string_pretty(&existing)?;
        std::fs::write(&config_path, content)
    }
}
