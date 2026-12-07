# Self-Hosted Calculator with Kubernetes Service Discovery

This Cloud Engineering internship project explores how Prometheus can keep monitoring Calculator instances as they are added to or removed from a Kubernetes cluster. The goal is to build a reproducible local setup and be able to explain how labels, selectors and discovery connect the workloads to monitoring.

## Proposed architecture

GitHub Actions would run Pytest, build a Linux container image and publish it to GitHub Container Registry (GHCR). A local Minikube cluster would run several Python/FastAPI Calculator deployments behind Kubernetes Services. A ServiceMonitor is the proposed link between labeled Services and Prometheus, which would scrape the Calculator metrics. The assignment requires the kube-prometheus-stack Helm chart with Prometheus, Grafana and Alertmanager. PromQL would show metrics across deployments.

The diagram shows the proposed paths for delivering the image, serving requests, and collecting metrics. Discovery uses Kubernetes metadata to find endpoints. Prometheus then connects to those endpoints to scrape them.

```mermaid
flowchart LR
    Host["Windows · PowerShell · VS Code · Codex"] --> WSL["WSL2"]
    WSL --> Engine["Docker Engine inside Ubuntu"]
    Engine --> K8s["Proposed single-node Minikube"]
    Source["Python · FastAPI · prometheus-client"] --> CI["GitHub Actions · Pytest · image build"]
    CI --> Registry["GHCR"]
    Registry --> K8s
    K8s --> Pods["Calculator Pods · team-a and team-b"]
    Client["Calculator requests"] --> Services["Kubernetes Services"]
    Services --> Pods
    Helm["Helm · kube-prometheus-stack"] --> Operator["Prometheus Operator"]
    Monitor["ServiceMonitor selectors"] --> Operator
    Operator --> Prom["Prometheus"]
    Services -. "labels and EndpointSlices" .-> Prom
    Prom -->|"scrape /metrics"| Pods
    Grafana["Grafana"] -->|"PromQL queries"| Prom
    Prom -->|"firing alerts"| Alertmanager["Alertmanager"]
```

PowerShell manages the Windows workflow and WSL2 provides Linux compatibility. Docker packages the app and its dependencies. GitHub Actions runs Pytest and builds the image before authorized publication to GHCR. Kubernetes Deployments reconcile replica counts and rollouts. Each Service selects the intended Pods, while EndpointSlices expose the changing endpoints.

Helm installs the required stack. The Operator turns selected monitoring resources into Prometheus configuration. The proposed ServiceMonitor selects eligible Services using labels, namespace scope, a named port, and the metrics path. Prometheus scrapes the resulting Pod endpoints, Grafana queries the resulting series, and Alertmanager routes alerts evaluated by Prometheus.

## Assignment scope

The PDF requires the Helm monitoring stack, the delayed object-oriented Calculator with both metric types, CI unit tests and image publishing, four independent workloads reachable through Services, and automatic Kubernetes-native discovery with live targets and PromQL evidence. Submission requires reproducible files, README deployment and verification steps, a discovery design explanation, and a private repository shared with the named reviewer.

The PDF describes two namespaces and four named deployments as minimums, permits any Kubernetes distribution and several native discovery mechanisms, and allows CI/CD other than GitHub Actions. The optional dashboard displays data from all Calculator instances, and the optional alert is demonstrated in Prometheus or Alertmanager. Windows, FastAPI, Minikube and GHCR are project choices. Evaluation stresses correctness, native discovery, simplicity, documentation, and the ability to explain design decisions.

## Development approach

Use PowerShell as the primary host shell and Ubuntu WSL2 for Linux development. Docker Engine in Ubuntu has been verified. The Minikube profile is stopped pending resource isolation and capacity acceptance.

Work phase by phase, verify behavior as each component is introduced, then demonstrate how discovery reacts to deployment changes.

## Run the Calculator locally

The app was verified with Python 3.12.3 on Ubuntu and Python 3.12.16 in the runtime image. From your checkout directory in Ubuntu Bash, use an existing project virtual environment with pip or create one with a Python installation that includes venv and ensurepip. Choose an available loopback port.

```bash
python3 -m venv "$HOME/.venvs/akm-calculator"
source "$HOME/.venvs/akm-calculator/bin/activate"
python -m pip install -r requirements.txt
ss -ltn '( sport = :8000 )'
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

In a second Ubuntu terminal, try these requests.

```bash
curl --max-time 75 'http://127.0.0.1:8000/add?a=10&b=5'
curl --max-time 75 'http://127.0.0.1:8000/multiply?a=10&b=5'
curl --max-time 5 'http://127.0.0.1:8000/metrics'
```

The results are `{"result":15.0}` and `{"result":50.0}`. Each success waits a random integer from 1 to 60 seconds. Each route accepts one finite `a` and one finite `b`. An invalid, duplicate, extra, or missing query parameter or an overflowing result returns HTTP 422. OpenAPI is available at `/openapi.json` and interactive documentation at `/docs`. Use Ctrl+C in the server terminal to stop.

`/metrics` exposes the success Counter `calculator_operations_count_total` and the classic Histogram `calculator_operations_processing_seconds_total` with its bucket, count and sum samples. Both expose `operation="add"` and `operation="multiply"`. The Histogram includes the asynchronous delay.

## Run automated tests

From the workspace root in Ubuntu Bash, activate the project virtual environment and install the pinned test dependencies.

```bash
source "$HOME/.venvs/akm-calculator/bin/activate"
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m pytest -q --cov=app --cov-branch --cov-report=term-missing
```

The suite exercises the application in-process without opening a port.

## Build and run with Docker

The verified Linux/amd64 image uses one non-root Uvicorn worker and serves container port 8000. Run from the checkout directory on a local Docker Engine. Choose an unused host port.

```bash
docker buildx build --load --platform linux/amd64 -t akm-calculator:local .
docker run --rm --publish 127.0.0.1:8000:8000 --cpus 0.5 --memory 128m \
  --pids-limit 64 --security-opt no-new-privileges:true --cap-drop ALL akm-calculator:local
```

## CI and private image publishing

The [Calculator CI workflow](.github/workflows/ci.yml) runs the tests before building the image. Publishing requires an approved manual run with **Publish** enabled on a private repository's default branch. The publishing job writes the tested commit and the actual registry digest to its job summary. Hosted execution and publication are pending.
