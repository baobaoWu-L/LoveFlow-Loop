"""
默认配置常量 — 所有可调参数默认值
"""

# === LLM ===
DEFAULT_MODEL = "claude-sonnet-4-20250514"
MAX_CONCURRENT_LLM_CALLS = 4
LLM_REQUEST_TIMEOUT_SECONDS = 120

# === 流式工具调用 ===
REPAIR_PROMPT_MAX_TOKENS = 300
REPAIR_MAX_RETRIES = 2

# === Summary ===
SUMMARY_TOKEN_BUDGET = 2000

# === 变异测试 ===
MUTATION_TRIGGER_REFLECTOR_FAILURES = 2
MUTATION_TRIGGER_COVERAGE_THRESHOLD = 0.60
MUTATION_MAX_DURATION_SECONDS = 30

# === Loop 控制 ===
MAX_RETRY_PER_TASK = 3
MAX_CONSECUTIVE_TEST_FAILURES = 5
MAX_LOOP_STEPS = 50
MAX_TASK_QUEUE_SIZE = 20

# === 冷启动索引 ===
COLD_START_MAX_TOKENS = 5000
INDEX_EXCLUDE_PATTERNS = [
    "**/node_modules/**", "**/__pycache__/**", "**/.git/**",
    "**/.venv/**", "**/venv/**", "**/dist/**", "**/build/**",
    "**/.loveflow/**", "**/*.pyc", "**/*.pyo", "**/*.so", "**/*.dylib", "**/*.dll",
]

# === 沙箱 ===
SANDBOX_MODE_PRIORITY = ["docker", "subprocess"]
DOCKER_SANDBOX_IMAGE_PYTHON = "loveflow/sandbox-python:latest"
DOCKER_SANDBOX_IMAGE_JS_TS = "loveflow/sandbox-js-ts:latest"
SUBPROCESS_TIMEOUT_SECONDS = 300
SUBPROCESS_OUTPUT_TRUNCATE_CHARS = 10000
SANDBOX_BLOCK_RATE_TARGET = 0.95

# === SQLite ===
SQLITE_BUSY_TIMEOUT_MS = 3000
SQLITE_WRITE_QUEUE_MAX_SIZE = 100
SQLITE_WRITE_THREAD_POOL_SIZE = 1

# === 语义缓存 ===
SEMANTIC_CACHE_MAX_ENTRIES = 1000
SEMANTIC_CACHE_TTL_SECONDS = 3600

# === 语言支持（P0） ===
SUPPORTED_LANGUAGES = ["python", "typescript"]
TEST_FRAMEWORKS = {"python": "pytest", "typescript": "jest"}

# === 遥测 ===
TELEMETRY_DEFAULT_OPT_IN = False
TELEMETRY_FLUSH_INTERVAL_SECONDS = 60

# === 文件操作 ===
STAGING_DIR_NAME = ".agent/staging"
LOVEFLOW_DIR_NAME = ".loveflow"

# === Desktop ===
DESKTOP_PANEL_MAX_LATENCY_MS = 500
