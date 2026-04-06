"""Explainable rollout risk scoring for the final readiness report."""

from app.models.schemas import (
    ClusterValidationRequest,
    RiskAssessment,
    RiskBreakdown,
    RiskLevel,
    Severity,
    ValidationCheckResult,
    ValidationStatus,
)


BASE_RISK = 0.08
FAIL_RISK = 0.24
HOLD_RISK = 0.12
HIGH_SEVERITY_RISK = 0.10
MEDIUM_SEVERITY_RISK = 0.05
GPU_GAP_RISK = 0.25
CONFIGURATION_DRIFT_RISK = 0.18
OBSERVABILITY_RISK = 0.10
OBSERVABILITY_WARNING_RISK = 0.04


def _determine_risk_level(score: float) -> RiskLevel:
    """Convert a numeric score into an interview-friendly risk band."""

    if score < 0.20:
        return RiskLevel.LOW
    if score < 0.45:
        return RiskLevel.MODERATE
    if score < 0.70:
        return RiskLevel.HIGH
    return RiskLevel.CRITICAL


def compute_risk_assessment(
    request: ClusterValidationRequest,
    checks: list[ValidationCheckResult],
) -> RiskAssessment:
    """Compute a deterministic risk score and expose the component breakdown."""

    fail_count = sum(check.status == ValidationStatus.FAIL for check in checks)
    hold_count = sum(check.status == ValidationStatus.HOLD for check in checks)
    high_severity_count = sum(check.severity == Severity.HIGH for check in checks)
    medium_severity_count = sum(check.severity == Severity.MEDIUM for check in checks)

    missing_gpu_nodes = 0
    drift_detected = False
    telemetry_coverage_ratio = 1.0
    metrics_pipeline_ready = True
    for check in checks:
        details = check.details or {}
        missing_gpu_nodes = max(missing_gpu_nodes, int(details.get("missing_gpu_nodes", 0)))
        drift_detected = drift_detected or bool(details.get("drift_detected", False))
        telemetry_coverage_ratio = min(
            telemetry_coverage_ratio,
            float(details.get("telemetry_coverage_ratio", 1.0)),
        )
        metrics_pipeline_ready = metrics_pipeline_ready and bool(
            details.get("metrics_pipeline_ready", True)
        )

    gpu_gap_ratio = 0.0
    if request.gpu_nodes_expected:
        gpu_gap_ratio = min(1.0, missing_gpu_nodes / request.gpu_nodes_expected)

    status_penalty = round((fail_count * FAIL_RISK) + (hold_count * HOLD_RISK), 2)
    severity_penalty = round(
        (high_severity_count * HIGH_SEVERITY_RISK)
        + (medium_severity_count * MEDIUM_SEVERITY_RISK),
        2,
    )
    gpu_capacity_penalty = round(gpu_gap_ratio * GPU_GAP_RISK, 2)
    configuration_drift_penalty = CONFIGURATION_DRIFT_RISK if drift_detected else 0.0
    observability_penalty = 0.0
    if not metrics_pipeline_ready:
        observability_penalty = OBSERVABILITY_RISK
    elif telemetry_coverage_ratio < 0.95:
        observability_penalty = OBSERVABILITY_WARNING_RISK

    raw_score = round(
        BASE_RISK
        + status_penalty
        + severity_penalty
        + gpu_capacity_penalty
        + configuration_drift_penalty
        + observability_penalty,
        2,
    )
    score = round(min(1.0, raw_score), 2)
    score_capped = raw_score > 1.0

    if score_capped:
        remaining_budget = max(0.0, 1.0 - BASE_RISK)
        raw_penalty_total = (
            status_penalty
            + severity_penalty
            + gpu_capacity_penalty
            + configuration_drift_penalty
            + observability_penalty
        )
        scale_factor = 0.0 if raw_penalty_total == 0 else remaining_budget / raw_penalty_total
        status_penalty = round(status_penalty * scale_factor, 2)
        severity_penalty = round(severity_penalty * scale_factor, 2)
        gpu_capacity_penalty = round(gpu_capacity_penalty * scale_factor, 2)
        configuration_drift_penalty = round(configuration_drift_penalty * scale_factor, 2)
        observability_penalty = round(observability_penalty * scale_factor, 2)

        adjusted_penalty_total = round(
            status_penalty
            + severity_penalty
            + gpu_capacity_penalty
            + configuration_drift_penalty
            + observability_penalty,
            2,
        )
        rounding_gap = round((1.0 - BASE_RISK) - adjusted_penalty_total, 2)
        if rounding_gap:
            status_penalty = round(status_penalty + rounding_gap, 2)

    breakdown = RiskBreakdown(
        base_score=BASE_RISK,
        status_penalty=status_penalty,
        severity_penalty=severity_penalty,
        gpu_capacity_penalty=gpu_capacity_penalty,
        configuration_drift_penalty=configuration_drift_penalty,
        observability_penalty=observability_penalty,
        raw_score=raw_score,
        score_capped=score_capped,
    )
    return RiskAssessment(
        score=score,
        level=_determine_risk_level(score),
        breakdown=breakdown,
    )
