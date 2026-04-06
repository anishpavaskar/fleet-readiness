"""Shared API contracts for validation requests, checks, and reports."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator


class Segment(str, Enum):
    """Supported rollout segments."""

    HYPERSCALER = "hyperscaler"
    ENTERPRISE = "enterprise"
    LAB = "lab"


class ValidationStatus(str, Enum):
    """Status used for both individual checks and overall rollout decisions."""

    PASS = "pass"
    HOLD = "hold"
    FAIL = "fail"


class Severity(str, Enum):
    """Severity used to communicate operational impact."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class RiskLevel(str, Enum):
    """Human-friendly risk bands derived from the final score."""

    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"


class ValidationCheckName(str, Enum):
    """Canonical readiness check names used across validators and reports."""

    PROVISIONING_CONSISTENCY = "provisioning_consistency"
    KUBERNETES_BOOTSTRAP_READINESS = "kubernetes_bootstrap_readiness"
    GPU_WORKLOAD_READINESS = "gpu_workload_readiness"
    CONFIGURATION_DRIFT = "configuration_drift"
    OBSERVABILITY_READINESS = "observability_readiness"


class ClusterValidationRequest(BaseModel):
    """Input payload describing the desired rollout expectations."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    cluster_id: str = Field(..., min_length=3, examples=["hyperscaler-west-01"])
    segment: Segment = Field(..., examples=["hyperscaler"])
    node_count: int = Field(..., gt=0, examples=[64])
    gpu_nodes_expected: int = Field(..., ge=0, examples=[16])
    required_firmware_version: str = Field(..., min_length=3, examples=["2.3.1"])
    required_k8s_version: str = Field(..., min_length=3, examples=["1.30.0"])
    max_pod_startup_latency_ms: int = Field(..., gt=0, examples=[5000])
    required_services: list[str] = Field(..., min_length=1)

    @field_validator("required_services")
    @classmethod
    def ensure_required_services(cls, value: list[str]) -> list[str]:
        """Remove whitespace-only items while preserving user intent."""
        cleaned = [item.strip() for item in value if item.strip()]
        if not cleaned:
            raise ValueError("required_services must contain at least one service")
        return cleaned

    @field_validator("gpu_nodes_expected")
    @classmethod
    def validate_gpu_node_count(cls, value: int, info: ValidationInfo) -> int:
        """Ensure the requested GPU count does not exceed total nodes."""
        node_count = info.data.get("node_count")
        if node_count is not None and value > node_count:
            raise ValueError("gpu_nodes_expected cannot exceed node_count")
        return value

    @property
    def normalized_required_services(self) -> set[str]:
        """Return required services in a normalized form for validators."""

        return {service.lower() for service in self.required_services}


class ValidationCheckResult(BaseModel):
    """Single validator outcome."""

    model_config = ConfigDict(extra="forbid")

    name: ValidationCheckName
    status: ValidationStatus
    severity: Severity
    message: str
    details: dict[str, str | int | float | bool | list[str]] | None = None


class ValidationSummary(BaseModel):
    """Compact summary of the readiness check outcomes."""

    model_config = ConfigDict(extra="forbid")

    total_checks: int
    passed_checks: int
    held_checks: int
    failed_checks: int


class RiskBreakdown(BaseModel):
    """Score components used to build the final rollout risk score."""

    model_config = ConfigDict(extra="forbid")

    base_score: float = Field(..., ge=0.0)
    status_penalty: float = Field(..., ge=0.0)
    severity_penalty: float = Field(..., ge=0.0)
    gpu_capacity_penalty: float = Field(..., ge=0.0)
    configuration_drift_penalty: float = Field(..., ge=0.0)
    observability_penalty: float = Field(..., ge=0.0)
    raw_score: float = Field(..., ge=0.0)
    score_capped: bool


class RiskAssessment(BaseModel):
    """Internal scoring result returned by the risk scorer."""

    model_config = ConfigDict(extra="forbid")

    score: float = Field(..., ge=0.0, le=1.0)
    level: RiskLevel
    breakdown: RiskBreakdown


class ClusterValidationResponse(BaseModel):
    """Final validation report returned to callers."""

    model_config = ConfigDict(extra="forbid")

    cluster_id: str
    segment: Segment
    overall_status: ValidationStatus
    risk_score: float = Field(..., ge=0.0, le=1.0)
    risk_level: RiskLevel
    risk_breakdown: RiskBreakdown
    summary: ValidationSummary
    checks: list[ValidationCheckResult]
    decision_basis: list[str]
    recommendation: str
    timestamp: datetime
