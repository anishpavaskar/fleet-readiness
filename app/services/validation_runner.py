"""Validation orchestration that runs the fixed readiness suite in order."""

from collections.abc import Callable

from app.models.schemas import (
    ClusterValidationRequest,
    ClusterValidationResponse,
    ValidationCheckResult,
)
from app.services.report_builder import build_validation_response
from app.services.risk_scorer import compute_risk_assessment
from app.validators import (
    bootstrap_validator,
    drift_validator,
    gpu_validator,
    observability_validator,
    provisioning_validator,
)


Validator = Callable[[ClusterValidationRequest], ValidationCheckResult]

VALIDATORS: tuple[Validator, ...] = (
    provisioning_validator.validate,
    bootstrap_validator.validate,
    gpu_validator.validate,
    drift_validator.validate,
    observability_validator.validate,
)


def run_cluster_validation(
    request: ClusterValidationRequest,
) -> ClusterValidationResponse:
    """Run all validators and return a combined report."""

    checks = [validator(request) for validator in VALIDATORS]
    risk_assessment = compute_risk_assessment(request, checks)
    return build_validation_response(
        cluster_id=request.cluster_id,
        segment=request.segment,
        checks=checks,
        risk_assessment=risk_assessment,
    )
