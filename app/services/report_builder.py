"""Response assembly helpers that keep API formatting out of validator code."""

from __future__ import annotations

from datetime import UTC, datetime

from app.models.schemas import (
    ClusterValidationResponse,
    RiskAssessment,
    Segment,
    ValidationCheckName,
    ValidationCheckResult,
    ValidationSummary,
    ValidationStatus,
)


CHECK_RECOMMENDATIONS = {
    ValidationCheckName.GPU_WORKLOAD_READINESS: "Investigate GPU node registration before rollout.",
    ValidationCheckName.CONFIGURATION_DRIFT: "Reconcile desired services with the rollout baseline before proceeding.",
    ValidationCheckName.OBSERVABILITY_READINESS: "Restore monitoring coverage before exposing the cluster to production workloads.",
    ValidationCheckName.KUBERNETES_BOOTSTRAP_READINESS: "Relax the rollout gate or improve bootstrap startup performance before proceeding.",
    ValidationCheckName.PROVISIONING_CONSISTENCY: "Align the firmware baseline with the segment standard before rollout.",
}


def determine_overall_status(checks: list[ValidationCheckResult]) -> ValidationStatus:
    """Collapse per-check statuses into a single rollout decision."""

    if any(check.status == ValidationStatus.FAIL for check in checks):
        return ValidationStatus.FAIL
    if any(check.status == ValidationStatus.HOLD for check in checks):
        return ValidationStatus.HOLD
    return ValidationStatus.PASS


def build_summary(checks: list[ValidationCheckResult]) -> ValidationSummary:
    """Summarize readiness outcomes for operators and logs."""

    passed_checks = sum(check.status == ValidationStatus.PASS for check in checks)
    held_checks = sum(check.status == ValidationStatus.HOLD for check in checks)
    failed_checks = sum(check.status == ValidationStatus.FAIL for check in checks)
    return ValidationSummary(
        total_checks=len(checks),
        passed_checks=passed_checks,
        held_checks=held_checks,
        failed_checks=failed_checks,
    )


def build_decision_basis(checks: list[ValidationCheckResult]) -> list[str]:
    """Surface the non-passing checks that drove the rollout decision."""

    decision_basis = [
        f"{check.name.value}: {check.message}"
        for check in checks
        if check.status != ValidationStatus.PASS
    ]
    if decision_basis:
        return decision_basis
    return ["All simulated readiness gates passed."]


def build_recommendation(checks: list[ValidationCheckResult]) -> str:
    """Create a concise recommendation for operators."""

    failing_checks = [check.name for check in checks if check.status == ValidationStatus.FAIL]
    hold_checks = [check.name for check in checks if check.status == ValidationStatus.HOLD]

    if failing_checks:
        first_failure = failing_checks[0]
        return CHECK_RECOMMENDATIONS.get(
            first_failure,
            f"Address failing checks before rollout: {', '.join(check.value for check in failing_checks)}.",
        )
    if hold_checks:
        first_hold = hold_checks[0]
        return CHECK_RECOMMENDATIONS.get(
            first_hold,
            f"Review non-blocking readiness concerns: {', '.join(check.value for check in hold_checks)}.",
        )
    return "Cluster is ready to proceed with rollout."


def build_validation_response(
    cluster_id: str,
    segment: Segment,
    checks: list[ValidationCheckResult],
    risk_assessment: RiskAssessment,
) -> ClusterValidationResponse:
    """Create the final API response."""

    return ClusterValidationResponse(
        cluster_id=cluster_id,
        segment=segment,
        overall_status=determine_overall_status(checks),
        risk_score=risk_assessment.score,
        risk_level=risk_assessment.level,
        risk_breakdown=risk_assessment.breakdown,
        summary=build_summary(checks),
        checks=checks,
        decision_basis=build_decision_basis(checks),
        recommendation=build_recommendation(checks),
        timestamp=datetime.now(UTC),
    )
