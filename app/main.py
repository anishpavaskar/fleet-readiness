"""FastAPI entrypoint for the fleet readiness validation service."""

from __future__ import annotations

import logging
from time import perf_counter

from fastapi import FastAPI
from fastapi.responses import JSONResponse, Response

from app.models.schemas import ClusterValidationRequest, ClusterValidationResponse, ValidationStatus
from app.services.validation_runner import run_cluster_validation
from app.utils.logging import configure_logging, log_event
from app.utils.metrics import (
    CLUSTER_VALIDATION_DURATION_SECONDS,
    CLUSTER_VALIDATION_REQUESTS_TOTAL,
    CLUSTER_VALIDATION_RESULTS_TOTAL,
    render_metrics,
)


logger = configure_logging()

APP_TITLE = "Hyperscaler Fleet Readiness Validator"
APP_VERSION = "0.1.0"
APP_DESCRIPTION = "Minimal post-provisioning validation gate for cluster rollouts."


def create_app() -> FastAPI:
    """Create and configure the FastAPI application.

    Keeping the app factory small makes startup explicit and easy to discuss in
    interviews while still supporting direct imports in tests and production.
    """

    app = FastAPI(
        title=APP_TITLE,
        version=APP_VERSION,
        description=APP_DESCRIPTION,
    )
    register_routes(app)
    return app


def register_routes(app: FastAPI) -> None:
    """Attach API routes to the application instance."""

    @app.get("/health", tags=["system"])
    def health() -> JSONResponse:
        """Basic health endpoint for local runs and Kubernetes probes."""

        return JSONResponse({"status": "ok"})

    @app.get("/metrics", include_in_schema=False)
    def metrics() -> Response:
        """Expose Prometheus-compatible metrics."""

        content, content_type = render_metrics()
        return Response(content=content, media_type=content_type)

    @app.post(
        "/validate-cluster",
        response_model=ClusterValidationResponse,
        response_model_exclude_none=True,
    )
    def validate_cluster(request: ClusterValidationRequest) -> ClusterValidationResponse:
        """Run all readiness checks for a cluster rollout request."""

        CLUSTER_VALIDATION_REQUESTS_TOTAL.inc()
        start_time = perf_counter()
        log_event(
            logger,
            level=logging.INFO,
            event="cluster_validation.started",
            cluster_id=request.cluster_id,
            segment=request.segment.value,
            node_count=request.node_count,
            gpu_nodes_expected=request.gpu_nodes_expected,
            required_services_count=len(request.required_services),
        )

        response = run_cluster_validation(request)

        duration_seconds = perf_counter() - start_time
        CLUSTER_VALIDATION_DURATION_SECONDS.observe(duration_seconds)
        CLUSTER_VALIDATION_RESULTS_TOTAL.labels(
            overall_status=response.overall_status.value
        ).inc()

        for check in response.checks:
            if check.status == ValidationStatus.PASS:
                continue
            log_event(
                logger,
                level=logging.WARNING if check.status == ValidationStatus.HOLD else logging.ERROR,
                event="cluster_validation.check_flagged",
                cluster_id=request.cluster_id,
                check_name=check.name.value,
                check_status=check.status.value,
                severity=check.severity.value,
            )

        log_event(
            logger,
            level=logging.INFO,
            event="cluster_validation.completed",
            cluster_id=request.cluster_id,
            overall_status=response.overall_status.value,
            risk_score=response.risk_score,
            risk_level=response.risk_level.value,
            passed_checks=response.summary.passed_checks,
            held_checks=response.summary.held_checks,
            failed_checks=response.summary.failed_checks,
            duration_seconds=round(duration_seconds, 4),
        )
        return response


app = create_app()


def main() -> None:
    """Run the API with uvicorn for local development."""

    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=False)


if __name__ == "__main__":
    main()
