# Hyperscaler Fleet Readiness Validator

Small interview-demo service that simulates a post-provisioning validation gate for hyperscaler-style Kubernetes cluster rollouts.

It is intentionally concise, but it is structured like a believable platform service:

- FastAPI for a thin API surface
- Pydantic models for clear contracts
- one validator per readiness domain
- deterministic scoring and recommendations
- JSON logging and Prometheus metrics for operational visibility

## What The Service Does

`POST /validate-cluster` accepts a rollout request and evaluates five readiness domains:

- provisioning consistency
- Kubernetes bootstrap readiness
- GPU workload readiness
- configuration drift
- observability readiness

The service returns:

- final rollout decision: `pass`, `hold`, or `fail`
- per-check results with severity and supporting details
- a deterministic risk score and risk band
- an applied risk breakdown plus uncapped raw score
- a concise decision basis
- an operator recommendation

The validators are still simulated, but they now behave more like a real rollout gate by returning concrete, explainable signals such as projected pod startup latency, GPU registration ratio, missing baseline services, and telemetry coverage.

## Architecture

### Request Flow

1. FastAPI receives the request in [app/main.py](app/main.py).
2. Pydantic validates the payload using [app/models/schemas.py](app/models/schemas.py).
3. The validation runner executes the readiness suite.
4. The report builder assembles a structured response for the caller.

### Validator Orchestration

[app/services/validation_runner.py](app/services/validation_runner.py) runs validators in a fixed order:

1. provisioning
2. bootstrap
3. GPU readiness
4. configuration drift
5. observability

Each validator is isolated in [app/validators/](app/validators/) and returns one `ValidationCheckResult`. That keeps the demo simple while still showing how a platform team might separate ownership across readiness domains.

### Scoring

[app/services/risk_scorer.py](app/services/risk_scorer.py) uses an additive model:

- base rollout risk
- status penalties for `hold` and `fail`
- severity penalties
- GPU capacity penalty based on missing registration ratio
- configuration drift penalty
- observability penalty when telemetry readiness is incomplete

This model is intentionally transparent. You can explain every point of the score in an interview without pretending there is ML or historical prediction involved.

When the raw additive score would exceed `1.0`, the service caps the final `risk_score` at `1.0` and marks `risk_breakdown.score_capped=true`. The per-component breakdown then reflects the applied contribution to the capped final score, while `raw_score` shows the uncapped pressure behind the decision.

### Observability Hooks

- Structured JSON logs are defined in [app/utils/logging.py](app/utils/logging.py)
- Prometheus metrics are defined in [app/utils/metrics.py](app/utils/metrics.py)
- The API emits request, flagged-check, and completion events
- The metrics endpoint exposes request count, decision count, and request duration

## Deterministic Validation Rules

The current heuristics are simulated but realistic enough for a demo:

- provisioning compares the requested firmware version with a segment baseline and reports sampled-node consistency
- bootstrap estimates p95 pod startup latency and checks the requested Kubernetes version against a supported segment baseline
- GPU readiness estimates how many GPU nodes have registered based on cluster size, GPU density, and rollout pressure
- configuration drift compares requested services against a segment service baseline
- observability checks for telemetry prerequisites and projects a simple telemetry coverage ratio

These rules are deterministic, so the same request always returns the same result.

## Example Request

```json
{
  "cluster_id": "hyperscaler-west-01",
  "segment": "hyperscaler",
  "node_count": 64,
  "gpu_nodes_expected": 16,
  "required_firmware_version": "2.3.1",
  "required_k8s_version": "1.30.0",
  "max_pod_startup_latency_ms": 5000,
  "required_services": ["scheduler", "monitoring-agent", "storage-plugin"]
}
```

## Example Response

```json
{
  "cluster_id": "hyperscaler-west-01",
  "segment": "hyperscaler",
  "overall_status": "hold",
  "risk_score": 0.35,
  "risk_level": "moderate",
  "risk_breakdown": {
    "base_score": 0.08,
    "status_penalty": 0.12,
    "severity_penalty": 0.1,
    "gpu_capacity_penalty": 0.05,
    "configuration_drift_penalty": 0.0,
    "observability_penalty": 0.0,
    "raw_score": 0.35,
    "score_capped": false
  },
  "summary": {
    "total_checks": 5,
    "passed_checks": 4,
    "held_checks": 1,
    "failed_checks": 0
  },
  "checks": [
    {
      "name": "gpu_workload_readiness",
      "status": "hold",
      "severity": "high",
      "message": "GPU node registration is still converging toward the requested target.",
      "details": {
        "expected_gpu_nodes": 16,
        "registered_gpu_nodes": 13,
        "missing_gpu_nodes": 3,
        "gpu_registration_ratio": 0.81
      }
    }
  ],
  "decision_basis": [
    "gpu_workload_readiness: GPU node registration is still converging toward the requested target."
  ],
  "recommendation": "Investigate GPU node registration before rollout.",
  "timestamp": "2026-04-01T00:00:00Z"
}
```

## Repo Structure

```text
hyperscaler-fleet-validator/
  app/
    main.py
    models/
      schemas.py
    validators/
      provisioning_validator.py
      bootstrap_validator.py
      gpu_validator.py
      drift_validator.py
      observability_validator.py
    services/
      validation_runner.py
      report_builder.py
      risk_scorer.py
    utils/
      logging.py
      metrics.py
      versioning.py
  tests/
    conftest.py
    test_api.py
    test_validation_runner.py
    test_provisioning_validator.py
  k8s/
    deployment.yaml
    service.yaml
    configmap.yaml
  .dockerignore
  .github/
    dependabot.yml
    workflows/
      ci.yml
      release.yml
      deploy.yml
  Dockerfile
  requirements.txt
  README.md
```

## Run Locally

```bash
cd hyperscaler-fleet-validator
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Alternative entrypoint:

```bash
python -m app.main
```

Health check:

```bash
curl http://127.0.0.1:8000/health
```

Validation request:

```bash
curl -X POST http://127.0.0.1:8000/validate-cluster \
  -H "Content-Type: application/json" \
  -d '{
    "cluster_id": "hyperscaler-west-01",
    "segment": "hyperscaler",
    "node_count": 64,
    "gpu_nodes_expected": 16,
    "required_firmware_version": "2.3.1",
    "required_k8s_version": "1.30.0",
    "max_pod_startup_latency_ms": 5000,
    "required_services": ["scheduler", "monitoring-agent", "storage-plugin"]
  }'
```

Metrics:

```bash
curl http://127.0.0.1:8000/metrics
```

## Run Tests

```bash
cd hyperscaler-fleet-validator
source .venv/bin/activate
pytest
```

## Build And Run Docker

```bash
cd hyperscaler-fleet-validator
docker build -t hyperscaler-fleet-validator .
docker run --rm -p 8000:8000 hyperscaler-fleet-validator
```

## CI/CD Story

The repo now has a pragmatic three-stage delivery path:

- `ci.yml` validates pull requests and branch pushes by compiling the Python source, running `pytest`, building the Docker image, and smoke-testing `/health` plus `/metrics`
- `release.yml` re-validates the service and publishes immutable container images to GHCR on `main` and semver tags using commit SHA tags, branch tags, and release tags
- `deploy.yml` promotes a specific immutable image tag to `staging` or `production`, applies the Kubernetes manifests, updates the Deployment image, and waits for rollout completion

This is intentionally separated into validation, artifact publication, and environment promotion. That gives you a cleaner interview story than a single workflow that tests, rebuilds, and deploys everything in one opaque job.

## Deployment Notes

The Kubernetes Deployment is opinionated enough to discuss like a real service:

- non-root container execution in both the image and the pod spec
- `RuntimeDefault` seccomp plus dropped Linux capabilities
- rolling updates with `maxUnavailable: 0`
- readiness and liveness probes on `/health`
- immutable image promotion handled by the deploy workflow instead of editing manifests by hand

## GitHub Setup

To use the workflows as written:

- protect `main` and require the `ci` workflow to pass before merge
- enable the GitHub Container Registry for the repo so `GITHUB_TOKEN` can push packages
- create `staging` and `production` GitHub Environments if you want manual approval gates
- store `KUBE_CONFIG_STAGING` and `KUBE_CONFIG_PRODUCTION` as base64-encoded kubeconfig secrets in the matching environments

Example deploy command from the Actions UI:

- choose `deploy`
- select `staging` or `production`
- enter an immutable tag such as `sha-1a2b3c4d`

## Tradeoffs And Future Improvements

Current tradeoffs:

- The validators are deterministic heuristics, not live integrations with inventory systems, Kubernetes APIs, or telemetry backends.
- The service uses a synchronous request path because the goal is a believable demo, not a distributed control plane.
- The score is intentionally additive and transparent, which makes it easy to explain but less nuanced than a historical or policy-driven model.

Future improvements:

- replace simulated inputs with real node inventory, kube-state, and device-plugin signals
- split blocking and advisory checks into separate policy tiers
- persist validation reports for audit history and trend analysis
- enrich metrics with labels for segment and validator status
- add targeted tests for edge cases such as outdated versions and partial telemetry coverage

## Demo Flow

Recommended live demo order:

1. Run the `pass` payload to show the happy path and low-risk output.
2. Run the `hold` payload to show a partial readiness concern without a hard block.
3. Run the `fail` payload to show multiple blocking signals and a capped critical score.

Short walkthrough script:

- "A caller submits the expected cluster state after provisioning and bootstrap."
- "The service validates five readiness domains and returns one typed result per validator."
- "The runner rolls those into an overall decision, a risk band, and a recommendation."
- "The score is additive and transparent, and when it exceeds 1.0 the final score is capped while the raw pressure is still shown in the breakdown."
- "Metrics and structured logs make the service observable enough for a platform-style demo."
