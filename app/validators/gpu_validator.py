"""GPU validator for accelerator capacity and registration readiness."""

from app.models.schemas import (
    ClusterValidationRequest,
    Severity,
    ValidationCheckName,
    ValidationCheckResult,
    ValidationStatus,
)


def validate(request: ClusterValidationRequest) -> ValidationCheckResult:
    """Validate GPU readiness using deterministic registration heuristics."""

    if request.gpu_nodes_expected == 0:
        return ValidationCheckResult(
            name=ValidationCheckName.GPU_WORKLOAD_READINESS,
            status=ValidationStatus.PASS,
            severity=Severity.LOW,
            message="No GPU nodes were requested for this rollout.",
            details={
                "expected_gpu_nodes": 0,
                "registered_gpu_nodes": 0,
                "missing_gpu_nodes": 0,
                "gpu_registration_ratio": 1.0,
            },
        )

    gpu_density = request.gpu_nodes_expected / request.node_count
    registration_gap = 0
    if gpu_density >= 0.20:
        registration_gap += 1
    if gpu_density >= 0.25:
        registration_gap += 1
    if request.node_count >= 64:
        registration_gap += 1
    if request.max_pod_startup_latency_ms < 3000:
        registration_gap += 1

    registered_gpu_nodes = max(request.gpu_nodes_expected - registration_gap, 0)
    missing_gpu_nodes = request.gpu_nodes_expected - registered_gpu_nodes
    gpu_registration_ratio = round(registered_gpu_nodes / request.gpu_nodes_expected, 2)

    if missing_gpu_nodes >= max(4, request.gpu_nodes_expected // 3):
        return ValidationCheckResult(
            name=ValidationCheckName.GPU_WORKLOAD_READINESS,
            status=ValidationStatus.FAIL,
            severity=Severity.HIGH,
            message="Simulated GPU node registration is too incomplete for workload rollout.",
            details={
                "expected_gpu_nodes": request.gpu_nodes_expected,
                "registered_gpu_nodes": registered_gpu_nodes,
                "missing_gpu_nodes": missing_gpu_nodes,
                "gpu_registration_ratio": gpu_registration_ratio,
            },
        )

    if missing_gpu_nodes > 0:
        return ValidationCheckResult(
            name=ValidationCheckName.GPU_WORKLOAD_READINESS,
            status=ValidationStatus.HOLD,
            severity=Severity.HIGH,
            message="GPU node registration is still converging toward the requested target.",
            details={
                "expected_gpu_nodes": request.gpu_nodes_expected,
                "registered_gpu_nodes": registered_gpu_nodes,
                "missing_gpu_nodes": missing_gpu_nodes,
                "gpu_registration_ratio": gpu_registration_ratio,
            },
        )

    # TODO: Add checks for drivers, device plugin status, and canary workloads.
    return ValidationCheckResult(
        name=ValidationCheckName.GPU_WORKLOAD_READINESS,
        status=ValidationStatus.PASS,
        severity=Severity.LOW,
        message="GPU node capacity is aligned with the rollout request.",
        details={
            "expected_gpu_nodes": request.gpu_nodes_expected,
            "registered_gpu_nodes": request.gpu_nodes_expected,
            "missing_gpu_nodes": 0,
            "gpu_registration_ratio": 1.0,
        },
    )
