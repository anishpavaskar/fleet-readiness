"""Observability validator for minimum telemetry coverage requirements."""

from app.models.schemas import (
    ClusterValidationRequest,
    Severity,
    ValidationCheckName,
    ValidationCheckResult,
    ValidationStatus,
)


def validate(request: ClusterValidationRequest) -> ValidationCheckResult:
    """Validate simulated telemetry coverage and log pipeline readiness."""

    if "monitoring-agent" not in request.normalized_required_services:
        return ValidationCheckResult(
            name=ValidationCheckName.OBSERVABILITY_READINESS,
            status=ValidationStatus.FAIL,
            severity=Severity.HIGH,
            message="Monitoring agent is missing, so rollout visibility would be incomplete.",
            details={
                "metrics_pipeline_ready": False,
                "log_pipeline_ready": False,
                "telemetry_coverage_ratio": 0.0,
            },
        )

    telemetry_coverage_ratio = 1.0
    if request.node_count >= 64:
        telemetry_coverage_ratio -= 0.03
    if request.gpu_nodes_expected > 0:
        telemetry_coverage_ratio -= 0.02
    if request.max_pod_startup_latency_ms < 2500:
        telemetry_coverage_ratio -= 0.02

    metrics_pipeline_ready = True
    log_pipeline_ready = "storage-plugin" in request.normalized_required_services
    telemetry_coverage_ratio = round(max(0.0, telemetry_coverage_ratio), 2)

    if not log_pipeline_ready:
        return ValidationCheckResult(
            name=ValidationCheckName.OBSERVABILITY_READINESS,
            status=ValidationStatus.HOLD,
            severity=Severity.MEDIUM,
            message="Metrics are present, but simulated log shipping coverage is incomplete.",
            details={
                "metrics_pipeline_ready": metrics_pipeline_ready,
                "log_pipeline_ready": log_pipeline_ready,
                "telemetry_coverage_ratio": telemetry_coverage_ratio,
            },
        )

    if telemetry_coverage_ratio < 0.94:
        return ValidationCheckResult(
            name=ValidationCheckName.OBSERVABILITY_READINESS,
            status=ValidationStatus.HOLD,
            severity=Severity.MEDIUM,
            message="Telemetry coverage is projected to be thin for this rollout size.",
            details={
                "metrics_pipeline_ready": metrics_pipeline_ready,
                "log_pipeline_ready": log_pipeline_ready,
                "telemetry_coverage_ratio": telemetry_coverage_ratio,
            },
        )

    # TODO: Add checks for alert delivery, log shipping, and tracing coverage.
    return ValidationCheckResult(
        name=ValidationCheckName.OBSERVABILITY_READINESS,
        status=ValidationStatus.PASS,
        severity=Severity.LOW,
        message="Monitoring and telemetry coverage are simulated as ready for rollout.",
        details={
            "metrics_pipeline_ready": metrics_pipeline_ready,
            "log_pipeline_ready": log_pipeline_ready,
            "telemetry_coverage_ratio": telemetry_coverage_ratio,
        },
    )
