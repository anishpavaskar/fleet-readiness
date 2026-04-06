"""Prometheus metric definitions shared by the API entrypoint."""

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest


CLUSTER_VALIDATION_REQUESTS_TOTAL = Counter(
    "fleet_validator_validation_requests_total",
    "Total number of cluster validation requests processed.",
)
CLUSTER_VALIDATION_RESULTS_TOTAL = Counter(
    "fleet_validator_validation_results_total",
    "Total number of validation requests by final rollout decision.",
    labelnames=("overall_status",),
)
CLUSTER_VALIDATION_DURATION_SECONDS = Histogram(
    "fleet_validator_validation_duration_seconds",
    "Duration of cluster validation requests in seconds.",
)


def render_metrics() -> tuple[bytes, str]:
    """Return Prometheus metrics payload and content type."""

    return generate_latest(), CONTENT_TYPE_LATEST
