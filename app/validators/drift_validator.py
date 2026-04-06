"""Configuration drift validator for desired rollout baselines."""

from app.models.schemas import (
    ClusterValidationRequest,
    Segment,
    Severity,
    ValidationCheckName,
    ValidationCheckResult,
    ValidationStatus,
)


SERVICE_BASELINE_BY_SEGMENT = {
    Segment.HYPERSCALER: {"scheduler", "monitoring-agent", "storage-plugin"},
    Segment.ENTERPRISE: {"scheduler", "monitoring-agent", "storage-plugin"},
    Segment.LAB: {"scheduler", "monitoring-agent"},
}


def validate(request: ClusterValidationRequest) -> ValidationCheckResult:
    """Validate whether the requested services match the segment baseline."""

    baseline_services = SERVICE_BASELINE_BY_SEGMENT[request.segment]
    missing_services = sorted(baseline_services - request.normalized_required_services)
    unexpected_services = sorted(request.normalized_required_services - baseline_services)

    if missing_services:
        return ValidationCheckResult(
            name=ValidationCheckName.CONFIGURATION_DRIFT,
            status=ValidationStatus.FAIL,
            severity=Severity.HIGH,
            message="Required baseline services are missing from the rollout specification.",
            details={
                "drift_detected": True,
                "missing_services": missing_services,
                "unexpected_services": unexpected_services,
            },
        )

    if unexpected_services:
        return ValidationCheckResult(
            name=ValidationCheckName.CONFIGURATION_DRIFT,
            status=ValidationStatus.HOLD,
            severity=Severity.MEDIUM,
            message="Requested services differ from the simulated segment baseline.",
            details={
                "drift_detected": True,
                "missing_services": [],
                "unexpected_services": unexpected_services,
            },
        )

    # TODO: Compare rendered manifests against an expected cluster baseline.
    return ValidationCheckResult(
        name=ValidationCheckName.CONFIGURATION_DRIFT,
        status=ValidationStatus.PASS,
        severity=Severity.LOW,
        message="Desired service baseline matches the simulated cluster profile.",
        details={
            "drift_detected": False,
            "missing_services": [],
            "unexpected_services": [],
        },
    )
