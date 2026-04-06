"""API tests for the FastAPI service."""

from app.models.schemas import RiskLevel, ValidationCheckName


def test_health_endpoint(client) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_validate_cluster_endpoint(client, sample_request_payload) -> None:
    response = client.post("/validate-cluster", json=sample_request_payload)

    assert response.status_code == 200
    payload = response.json()
    assert payload["cluster_id"] == sample_request_payload["cluster_id"]
    assert payload["segment"] == sample_request_payload["segment"]
    assert payload["overall_status"] == "hold"
    assert payload["risk_score"] == 0.35
    assert payload["risk_level"] == RiskLevel.MODERATE.value
    assert payload["recommendation"] == "Investigate GPU node registration before rollout."
    assert len(payload["checks"]) == 5
    assert payload["risk_breakdown"]["raw_score"] == 0.35
    assert payload["risk_breakdown"]["score_capped"] is False
    assert payload["summary"] == {
        "total_checks": 5,
        "passed_checks": 4,
        "held_checks": 1,
        "failed_checks": 0,
    }
    assert payload["decision_basis"] == [
        "gpu_workload_readiness: GPU node registration is still converging toward the requested target."
    ]
    assert payload["checks"][0]["name"] == ValidationCheckName.PROVISIONING_CONSISTENCY.value
    assert payload["checks"][2]["name"] == ValidationCheckName.GPU_WORKLOAD_READINESS.value
    assert payload["checks"][2]["details"]["registered_gpu_nodes"] == 13


def test_metrics_endpoint_exposes_prometheus_metrics(client) -> None:
    response = client.get("/metrics")

    assert response.status_code == 200
    assert "fleet_validator_validation_requests_total" in response.text
    assert "fleet_validator_validation_results_total" in response.text


def test_validate_cluster_failure_response(client, failing_request_payload) -> None:
    response = client.post("/validate-cluster", json=failing_request_payload)

    assert response.status_code == 200
    payload = response.json()
    assert payload["overall_status"] == "fail"
    assert payload["risk_score"] == 1.0
    assert payload["risk_level"] == RiskLevel.CRITICAL.value
    assert payload["risk_breakdown"]["raw_score"] > 1.0
    assert payload["risk_breakdown"]["score_capped"] is True
    assert payload["summary"]["failed_checks"] >= 3
    assert payload["recommendation"] == "Align the firmware baseline with the segment standard before rollout."
    assert any("provisioning_consistency" in reason for reason in payload["decision_basis"])
