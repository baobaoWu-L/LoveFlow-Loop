"""
变异测试、Summary生成、工具调用修复 配置
"""

from pydantic import BaseModel, Field
from enum import Enum


class MutationLevel(str, Enum):
    OFF = "off"
    LIGHT = "light"
    STRICT = "strict"


class MutationConfig(BaseModel):
    level: MutationLevel = MutationLevel.LIGHT
    trigger_reflector_failures: int = Field(default=2, ge=1, le=10)
    trigger_coverage_threshold: float = Field(default=0.60, ge=0.0, le=1.0)
    max_duration_seconds: int = Field(default=30, ge=10, le=120)
    light_mutation_operators: list[str] = Field(default_factory=lambda: [
        "negate_conditional", "boundary_shift", "return_null", "swap_operator",
    ])
    max_mutation_points: int = Field(default=10, ge=1, le=50)


class SummaryConfig(BaseModel):
    token_budget: int = Field(default=2000, ge=500, le=8000)
    auto_compress_input: bool = True
    minimal_report_fields: list[str] = Field(default_factory=lambda: [
        "task_id", "duration_seconds", "test_pass_rate", "error_code", "files_changed_count",
    ])


class RepairConfig(BaseModel):
    prompt_max_tokens: int = Field(default=300, ge=100, le=1000)
    max_retries: int = Field(default=2, ge=0, le=5)
    target_success_rate: float = Field(default=0.98, ge=0.9, le=1.0)
    json_repair_enabled: bool = True
    schema_validation_enabled: bool = True


DEFAULT_MUTATION_CONFIG = MutationConfig()
DEFAULT_SUMMARY_CONFIG = SummaryConfig()
DEFAULT_REPAIR_CONFIG = RepairConfig()
