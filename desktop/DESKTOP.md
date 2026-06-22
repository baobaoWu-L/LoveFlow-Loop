# LoveFlow Loop Desktop 版

## 技术栈
- **前端**: React + TypeScript + Vite
- **桌面框架**: Tauri 2.0 (Rust)
- **后端通信**: SSE 事件推送

## 安装方式

### 下载预构建包（推荐）

从 [GitHub Releases](https://github.com/LoveFlow/LoveFlow-Loop/releases) 下载：

- **Windows**: `LoveFlow-Loop-Setup-2.0.0.exe`
- **macOS**: `LoveFlow-Loop-2.0.0.dmg`
- **Linux**: `LoveFlow-Loop-2.0.0.AppImage`

### 从源码构建

```bash
# 1. 安装 Tauri 依赖
#    https://tauri.app/v1/guides/getting-started/prerequisites

# 2. 安装前端依赖
cd desktop/desktop_frontend_src
pnpm install

# 3. 构建 Desktop
cd ..
pnpm tauri build

# 输出在: src-tauri/target/release/
```

## 界面组件

| 组件 | 说明 |
|------|------|
| **只读监控面板** | 实时看 Loop 状态/步骤/指标 |
| **变更时间轴** | 文件变更历史 + 一键回退 |
| **实时执行视图** | 类终端的实时日志流 |
| **成本仪表盘** | API 调用/缓存/Token 统计 |
| **测试报告面板** | 环形图 + 失败详情 |
| **模型配置弹窗** | 图形化配置 api_key + base_url + model |
| **工作流画布 (V1.1)** | 拖拽节点 + 连线 + DAG 校验 + 模板导入 |

## Logo

桌面版使用 `images/LoveFlow.png` 作为应用图标和启动画面。
