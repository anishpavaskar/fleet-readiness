"""Provisioning validator for rollout inventory and firmware consistency."""

from app.models.schemas import (
    ClusterValidationRequest,
    Segment,
    Severity,
    ValidationCheckName,
    ValidationCheckResult,
    ValidationStatus,
)
from app.utils.versioning import format_version, parse_version


MIN_FIRMWARE_BY_SEGMENT = {
    Segment.HYPERSCALER: (2, 3, 0),
    Segment.ENTERPRISE: (2, 2, 0),
    Segment.LAB: (2, 1, 0),
}


def validate(request: ClusterValidationRequest) -> ValidationCheckResult:
    """Validate simulated provisioning consistency and firmware alignment."""

    sampled_nodes = min(max(8, request.node_count // 4), 24)
    minimum_supported_version = MIN_FIRMWARE_BY_SEGMENT[request.segment]
    requested_version = parse_version(request.required_firmware_version)

    if request.node_count < 8:
        return ValidationCheckResult(
            name=ValidationCheckName.PROVISIONING_CONSISTENCY,
            status=ValidationStatus.HOLD,
            severity=Severity.MEDIUM,
            message="Small rollout size limits provisioning confidence in the simulated sample.",
            details={
                "sampled_nodes": sampled_nodes,
                "consistent_node_ratio": 0.88,
                "minimum_firmware_version": format_version(minimum_supported_version),
            },
        )

    if requested_version < minimum_supported_version:
        minor_version_gap = minimum_supported_version[1] - requested_version[1]
        status = ValidationStatus.FAIL if minor_version_gap >= 2 else ValidationStatus.HOLD
        severity = Severity.HIGH if status == ValidationStatus.FAIL else Severity.MEDIUM
        return ValidationCheckResult(
            name=ValidationCheckName.PROVISIONING_CONSISTENCY,
            status=status,
            severity=severity,
            message="Requested firmware baseline is behind the simulated fleet standard.",
            details={
                "sampled_nodes": sampled_nodes,
                "consistent_node_ratio": 0.91 if status == ValidationStatus.HOLD else 0.84,
                "minimum_firmware_version": format_version(minimum_supported_version),
                "requested_firmware_version": request.required_firmware_version,
            },
        )

    # TODO: Compare real node inventory and per-node firmware versions.
    return ValidationCheckResult(
        name=ValidationCheckName.PROVISIONING_CONSISTENCY,
        status=ValidationStatus.PASS,
        severity=Severity.LOW,
        message="Firmware versions are consistent across the simulated node sample.",
        details={
            "sampled_nodes": sampled_nodes,
            "consistent_node_ratio": 1.0,
            "required_firmware_version": request.required_firmware_version,
        },
    )
