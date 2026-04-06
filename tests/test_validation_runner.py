"""Tests for validation orchestration."""

from app.models.schemas import (
    ClusterValidationRequest,
    RiskLevel,
    ValidationCheckName,
    ValidationStatus,
)
from app.services.validation_runner import run_cluster_validation


def test_validation_runner_returns_combined_response(sample_request_payload) -> None:
    request = ClusterValidationRequest(**sample_request_payload)

    response = run_cluster_validation(request)

    assert response.cluster_id == request.cluster_id
    assert response.segment == request.segment
    assert response.overall_status == ValidationStatus.HOLD
    assert response.risk_score == 0.35
    assert response.risk_level == RiskLevel.MODERATE
    assert response.risk_breakdown.raw_score == 0.35
    assert response.risk_breakdown.score_capped is False
    assert len(response.checks) == 5
    assert response.checks[2].name == ValidationCheckName.GPU_WORKLOAD_READINESS


def test_validation_runner_returns_pass_for_balanced_cluster(balanced_request_payload) -> None:
    request = ClusterValidationRequest(**balanced_request_payload)

    response = run_cluster_validation(request)

    assert response.overall_status == ValidationStatus.PASS
    assert response.risk_level == RiskLevel.LOW
    assert response.summary.passed_checks == 5
    assert response.decision_basis == ["All simulated readiness gates passed."]
