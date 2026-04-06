"""Bootstrap validator for control-plane and node readiness signals."""

from app.models.schemas import (
    ClusterValidationRequest,
    Segment,
    Severity,
    ValidationCheckName,
    ValidationCheckResult,
    ValidationStatus,
)
from app.utils.versioning import format_version, parse_version


MIN_K8S_BY_SEGMENT = {
    Segment.HYPERSCALER: (1, 29, 0),
    Segment.ENTERPRISE: (1, 28, 0),
    Segment.LAB: (1, 27, 0),
}


def validate(request: ClusterValidationRequest) -> ValidationCheckResult:
    """Validate simulated bootstrap readiness using version and latency gates."""

    required_version = parse_version(request.required_k8s_version)
    minimum_supported_version = MIN_K8S_BY_SEGMENT[request.segment]
    control_plane_quorum_size = 3 if request.node_count >= 12 else 1
    estimated_pod_startup_p95_ms = (
        1200
        + (request.node_count * 35)
        + (max(request.gpu_nodes_expected - 8, 0) * 60)
    )

    if required_version < minimum_supported_version:
        return ValidationCheckResult(
            name=ValidationCheckName.KUBERNETES_BOOTSTRAP_READINESS,
            status=ValidationStatus.FAIL,
            severity=Severity.HIGH,
            message="Requested Kubernetes version is behind the simulated segment baseline.",
            details={
                "required_k8s_version": request.required_k8s_version,
                "minimum_supported_k8s_version": format_version(minimum_supported_version),
                "control_plane_quorum_size": control_plane_quorum_size,
                "estimated_pod_startup_p95_ms": estimated_pod_startup_p95_ms,
            },
        )

    if estimated_pod_startup_p95_ms > int(request.max_pod_startup_latency_ms * 1.2):
        return ValidationCheckResult(
            name=ValidationCheckName.KUBERNETES_BOOTSTRAP_READINESS,
            status=ValidationStatus.FAIL,
            severity=Severity.HIGH,
            message="Simulated pod startup latency exceeds the rollout gate by more than 20 percent.",
            details={
                "required_k8s_version": request.required_k8s_version,
                "control_plane_quorum_size": control_plane_quorum_size,
                "estimated_pod_startup_p95_ms": estimated_pod_startup_p95_ms,
                "startup_latency_budget_ms": request.max_pod_startup_latency_ms,
            },
        )

    if estimated_pod_startup_p95_ms > request.max_pod_startup_latency_ms:
        return ValidationCheckResult(
            name=ValidationCheckName.KUBERNETES_BOOTSTRAP_READINESS,
            status=ValidationStatus.HOLD,
            severity=Severity.MEDIUM,
            message="Simulated pod startup latency is above the requested rollout target.",
            details={
                "required_k8s_version": request.required_k8s_version,
                "control_plane_quorum_size": control_plane_quorum_size,
                "estimated_pod_startup_p95_ms": estimated_pod_startup_p95_ms,
                "startup_latency_budget_ms": request.max_pod_startup_latency_ms,
            },
        )

    # TODO: Replace this with real bootstrap checks against the control plane.
    return ValidationCheckResult(
        name=ValidationCheckName.KUBERNETES_BOOTSTRAP_READINESS,
        status=ValidationStatus.PASS,
        severity=Severity.LOW,
        message="Control plane quorum and startup latency are simulated as healthy.",
        details={
            "required_k8s_version": request.required_k8s_version,
            "control_plane_quorum_size": control_plane_quorum_size,
            "estimated_pod_startup_p95_ms": estimated_pod_startup_p95_ms,
            "startup_latency_budget_ms": request.max_pod_startup_latency_ms,
        },
    )
