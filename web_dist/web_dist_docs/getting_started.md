# LoveFlow Loop 2.0 — 快速开始

## 1. 安装

```bash
# 安装依赖
pip install pydantic pydantic-settings httpx openai anthropic typer rich --break-system-packages

# 进入项目目录
cd LoveFlow_Loop
```

## 2. 配置模型接入

三种方式任选：

### 方式 A: 环境变量
```bash
export ANTHROPIC_API_KEY="sk-ant-..."
export ANTHROPIC_BASE_URL="https://api.deepseek.com/v1"
export LOVEFLOW_MODEL="deepseek-v4-pro"
```

### 方式 B: .env 文件
```bash
cp configs/configs_env_example.py .env
# 编辑 .env 填入你的 api_key + base_url + model
```

### 方式 C: 交互式配置
```bash
python cli/cli_main.py config
```

## 3. 初始化项目

```bash
python cli/cli_main.py init

# 输出:
#   Project Type: cli
#   Languages: python
#   Files Indexed: 45
#   ✅ Initialization complete
```

## 4. 执行第一个 Loop

```bash
python cli/cli_main.py run "创建 hello.py，包含 greet(name) 函数"
```

等待 10-30 秒，LoveFlow 会自动完成：
1. 🧠 分析需求 → 生成代码
2. 💻 写入文件到暂存区
3. 🧪 执行验证
4. 🔗 原子提交到项目目录
5. 📝 生成变更报告

## 5. 查看结果

```bash
# 查看 Loop 状态
python cli/cli_main.py status

# 查看项目记忆
python cli/cli_main.py memory

# 运行测试
python cli/cli_main.py test

# 回滚变更
python cli/cli_main.py rollback --all
```

## 6. 完整测试套件

```bash
# 一键运行所有测试
python tests/run_all_tests.py

# 单独测试
python tests/run_all_tests.py gateway      # API 连通性
python tests/run_all_tests.py checkpoint   # 崩溃恢复
python tests/run_all_tests.py stress       # 写入压力
python tests/run_all_tests.py sandbox      # 沙箱安全
```
