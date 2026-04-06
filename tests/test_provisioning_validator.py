"""Unit tests for the provisioning validator module."""

from app.models.schemas import (
    ClusterValidationRequest,
    ValidationCheckName,
    ValidationStatus,
)
from app.validators import provisioning_validator


def test_provisioning_validator_passes_for_standard_cluster(sample_request_payload) -> None:
    request = ClusterValidationRequest(**sample_request_payload)

    result = provisioning_validator.validate(request)

    assert result.status == ValidationStatus.PASS
    assert result.name == ValidationCheckName.PROVISIONING_CONSISTENCY


def test_provisioning_validator_fails_when_firmware_baseline_is_outdated(
    failing_request_payload,
) -> None:
    request = ClusterValidationRequest(**failing_request_payload)

    result = provisioning_validator.validate(request)

    assert result.status == ValidationStatus.FAIL
    assert result.details["minimum_firmware_version"] == "2.3.0"
