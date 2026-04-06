"""Shared pytest fixtures for API and service-level tests."""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.main import create_app


@pytest.fixture
def sample_request_payload() -> dict:
    """Baseline valid payload used across tests."""

    return {
        "cluster_id": "hyperscaler-west-01",
        "segment": "hyperscaler",
        "node_count": 64,
        "gpu_nodes_expected": 16,
        "required_firmware_version": "2.3.1",
        "required_k8s_version": "1.30.0",
        "max_pod_startup_latency_ms": 5000,
        "required_services": ["scheduler", "monitoring-agent", "storage-plugin"],
    }


@pytest.fixture
def balanced_request_payload() -> dict:
    """Low-risk payload that should pass all simulated checks."""

    return {
        "cluster_id": "enterprise-east-02",
        "segment": "enterprise",
        "node_count": 24,
        "gpu_nodes_expected": 2,
        "required_firmware_version": "2.3.0",
        "required_k8s_version": "1.29.1",
        "max_pod_startup_latency_ms": 4500,
        "required_services": ["scheduler", "monitoring-agent", "storage-plugin"],
    }


@pytest.fixture
def failing_request_payload() -> dict:
    """High-risk payload that should fail multiple simulated checks."""

    return {
        "cluster_id": "hyperscaler-canary-99",
        "segment": "hyperscaler",
        "node_count": 80,
        "gpu_nodes_expected": 24,
        "required_firmware_version": "2.1.0",
        "required_k8s_version": "1.28.0",
        "max_pod_startup_latency_ms": 2500,
        "required_services": ["scheduler"],
    }


@pytest.fixture
def client() -> TestClient:
    """HTTP client for API tests."""

    return TestClient(create_app())
