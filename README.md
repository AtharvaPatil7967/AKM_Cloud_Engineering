# Calculator service discovery on Kubernetes

Four FastAPI Calculator instances run across two namespaces. Each exposes `/add`, `/multiply` and `/metrics`. Successful calculations wait a random 1–60 seconds before responding. GitHub Actions ran all 44 tests, built the Linux/amd64 image and published it to private GHCR. [Sanitized acceptance evidence](docs/LIVE_ACCEPTANCE.md)

| Namespace | Deployment and ClusterIP Service pairs |
| --- | --- |
| team-a | calculator-a1, calculator-a2 |
| team-b | calculator-b1, calculator-b2 |
| monitoring | Prometheus Operator, Prometheus, Grafana, Alertmanager and one Calculator ServiceMonitor |

Each Deployment manages its Pod through a ReplicaSet. Its Service selects that instance's ready endpoints and routes port 8000. The Helm release selects the ServiceMonitor labeled `release: akm-monitoring`. The ServiceMonitor selects Services labeled `app.kubernetes.io/name: calculator` in `team-a` and `team-b`. It specifies the named `http` port and `/metrics`. The Operator translates that specification into Prometheus Kubernetes discovery. Prometheus scrapes the Pod endpoints, Grafana queries Prometheus, and Alertmanager handles alerts sent by Prometheus.

ServiceMonitor reuses the Service labels and named ports already present for routing. A new matching Service with a ready Calculator endpoint becomes eligible automatically, and deleting the Service or its endpoints removes the active target. This workflow uses no static Calculator targets.

## 1. Create the Kubernetes cluster

Tested on GitHub Codespaces with Ubuntu 24.04.3 LTS (Linux/amd64), Docker Engine 29.10.1, Kind v0.33.0, Kubernetes and kubectl v1.36.4, Helm v4.3.3 and kube-prometheus-stack 94.5.0. The tested machine had 4 cores, 16 GiB RAM and 32 GiB nominal storage. The Calculator image includes Python 3.12.16. The remote commands use Bash, curl, jq, OpenSSL and coreutils.

In the private repository, select the branch containing this README and choose **Code → Codespaces → New with options**, the repository devcontainer and a 4-core, 16-GiB machine. Confirm billing, included allowance and spending protection before creating a Codespace. Reuse an existing approved instance where available. From host PowerShell, list it and connect using its actual name:

```powershell
gh codespace list -R AtharvaPatil7967/AKM_Cloud_Engineering
$cs = Read-Host 'Paste the Codespace name from the Name column'
gh codespace ssh -c $cs
```

In remote Bash at the repository root, install the pinned tools and create the cluster once. For an existing cluster, restore the exports and run the context and node checks. Stop if a guard or preflight fails.

```bash
bash .devcontainer/install-tools.sh
export PATH="$HOME/.local/akm-codespaces/bin:$PATH"
unset DOCKER_CONTEXT DOCKER_TLS_VERIFY DOCKER_CERT_PATH
export DOCKER_HOST=unix:///var/run/docker.sock KIND_EXPERIMENTAL_PROVIDER=docker
export KUBECONFIG="$HOME/.config/akm-codespaces/kubeconfig"
umask 077
bash .devcontainer/preflight.sh host
mkdir -p "$(dirname "$KUBECONFIG")"
kind create cluster --name akm-cloud-trial --config .devcontainer/kind.yaml \
  --kubeconfig "$KUBECONFIG" --wait 3m
```

```bash
test "$(kubectl config current-context)" = kind-akm-cloud-trial
kubectl version | grep -Fx 'Server Version: v1.36.4'
bash .devcontainer/preflight.sh node
kubectl -n kube-system rollout status deployment/coredns --timeout=90s
```

Preflight checks the tested storage thresholds of approximately 19 GiB before Kind, 15 GiB before workloads and 5 GiB during operation, plus inode use and node disk pressure. Keep the loopback API and kubeconfig private. [Runtime prerequisites and troubleshooting](.devcontainer/README.md)

## 2. Deploy the Calculators

Run on the verified `kind-akm-cloud-trial` context in remote Bash:

```bash
kubectl apply --server-side -f k8s/namespaces/
kubectl create namespace monitoring --dry-run=client -o yaml | kubectl apply --server-side -f -
kubectl apply --server-side --dry-run=server --validate=strict -k k8s
```

The Deployments pin `ghcr.io/atharvapatil7967/akm_cloud_engineering@sha256:f3946b657d01a4d96b5d714b4758716f7dafeea46c58fda8b093a4f10009cbd5`. Use your own GitHub account with access to the package and a time-bounded classic PAT with `read:packages`. Complete SSO authorization if applicable. Repository and package access can differ. [GitHub registry authentication](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry)

Use the hidden prompts in an interactive SSH terminal. The batch creates only missing Secrets and passes credentials to Kubernetes on standard input:

```bash
(
set +x
set -euo pipefail
test "$(kubectl config current-context)" = kind-akm-cloud-trial
read -rsp 'GitHub package reader username: ' user </dev/tty; echo
read -rsp 'GHCR read-only token: ' token </dev/tty; echo
test -n "$user" && test -n "$token" || exit 1
auth=$(printf '%s:%s' "$user" "$token" | base64 -w0)
config=$(printf '{"auths":{"ghcr.io":{"auth":"%s"}}}' "$auth" | base64 -w0)
for ns in team-a team-b; do
  existing=$(kubectl -n "$ns" get secret ghcr-pull-secret --ignore-not-found -o name)
  [[ -z "$existing" ]] || continue
  printf '{"apiVersion":"v1","kind":"Secret","metadata":{"name":"ghcr-pull-secret","namespace":"%s"},"type":"kubernetes.io/dockerconfigjson","data":{".dockerconfigjson":"%s"}}\n' \
    "$ns" "$config" | kubectl create -f -
done
kubectl apply --server-side -k k8s
)
```

### Source-build alternative

If package access is unavailable, build the Linux/amd64 image from this checkout and load it into your own approved Kind cluster. The local build has its own image identity. The commands change only the Deployment objects sent to your cluster.

```bash
(
set -euo pipefail
test "$(kubectl config current-context)" = kind-akm-cloud-trial
if docker buildx version >/dev/null 2>&1; then
  docker buildx build --load --platform linux/amd64 -t akm-calculator:review .
else
  DOCKER_BUILDKIT=0 docker build --platform linux/amd64 -t akm-calculator:review .
fi
kind load docker-image akm-calculator:review --name akm-cloud-trial
kubectl apply --server-side -f k8s/services/
for file in k8s/deployments/*.yaml; do
  kubectl create --dry-run=client -f "$file" -o json |
    jq '.spec.template.spec |= (del(.imagePullSecrets) |
         .containers[0].image = "akm-calculator:review" |
         .containers[0].imagePullPolicy = "Never")' |
    kubectl apply --server-side -f -
done
)
```

For either path, verify all four rollout objects and their endpoints:

```bash
for ns in team-a team-b; do
  kubectl -n "$ns" wait --for=condition=Available deployments \
    -l app.kubernetes.io/name=calculator --timeout=180s
  kubectl -n "$ns" get deploy,pods,svc,endpointslices
done
bash .devcontainer/preflight.sh steady
```

## 3. Install the monitoring stack and ServiceMonitor

The Grafana chart reads two keys from `monitoring/akm-grafana-admin`. Run the following remote Bash batch once. It generates a password, sends it directly to Kubernetes, verifies the locked Helm archive, and waits for the bundled CRD before applying the ServiceMonitor.

```bash
(
set +x
set -euo pipefail
test "$(kubectl config current-context)" = kind-akm-cloud-trial
if [[ -z "$(kubectl -n monitoring get secret akm-grafana-admin --ignore-not-found -o name)" ]]; then
  password=$(openssl rand -hex 24)
  printf '{"apiVersion":"v1","kind":"Secret","metadata":{"name":"akm-grafana-admin","namespace":"monitoring"},"type":"Opaque","data":{"admin-user":"YWRtaW4=","admin-password":"%s"}}\n' \
    "$(printf '%s' "$password" | base64 -w0)" | kubectl create -f -
  unset password
fi
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
archive="$work/kube-prometheus-stack-94.5.0.tgz"
url=$(sed -n 's/^archive=//p' monitoring/chart-version.txt)
sha=$(sed -n 's/^sha256=//p' monitoring/chart-version.txt)
curl -fsSL --max-time 120 -o "$archive" "$url"
printf '%s  %s\n' "$sha" "$archive" | sha256sum --check --strict -
helm upgrade --install akm-monitoring "$archive" --kube-context kind-akm-cloud-trial \
  --namespace monitoring --values monitoring/values.yaml --wait --timeout 8m
kubectl wait --for=condition=Established crd/servicemonitors.monitoring.coreos.com --timeout=120s
kubectl apply --server-side --dry-run=server --validate=strict -f monitoring/calculator-servicemonitor.yaml
kubectl apply --server-side -f monitoring/calculator-servicemonitor.yaml
)
kubectl -n monitoring get pods,svc,servicemonitor
bash .devcontainer/preflight.sh steady
```

The monitoring Services use ClusterIP. The test setup uses ephemeral monitoring storage and six-hour Prometheus retention. For UI access, forward only to loopback through an authenticated private tunnel. [Private port forwarding](https://docs.github.com/en/codespaces/reference/security-in-github-codespaces)

## 4. Verify arithmetic and scraping

The following remote Bash batch uses Python already in the Calculator container. It reaches each workload through its Service DNS.

```bash
kubectl -n team-a exec -i deploy/calculator-a1 -- python3 - <<'PY'
from concurrent.futures import ThreadPoolExecutor
from json import load
from urllib.request import urlopen

services = [("team-a", "calculator-a1"), ("team-a", "calculator-a2"),
            ("team-b", "calculator-b1"), ("team-b", "calculator-b2")]

def check(job):
    ns, svc, route, expected = job
    base = f"http://{svc}.{ns}.svc.cluster.local:8000"
    with urlopen(base + route, timeout=75) as response:
        assert response.status == 200, job
        if expected is None:
            metrics = response.read().decode()
            assert "# TYPE calculator_operations_count_total counter" in metrics, job
            assert "# TYPE calculator_operations_processing_seconds_total histogram" in metrics, job
        else:
            assert load(response)["result"] == expected, job
    print(ns, svc, route, "HTTP 200")

with ThreadPoolExecutor(max_workers=8) as executor:
    list(executor.map(check, [(ns, svc, path, value) for ns, svc in services
                             for path, value in (("/add?a=6&b=7", 13),
                                                 ("/multiply?a=6&b=7", 42),
                                                 ("/metrics", None))]))
PY
```

The private Kubernetes service proxy exposes the following Prometheus checks without a public listener. Allow a scrape interval (15 seconds) after the requests. Expect four healthy active Calculator targets with empty error fields and eight series for each query. Counter and Histogram counts agree after successful operations are scraped.

```bash
bash scripts/verify-discovery.sh baseline
```

The script groups each query by `namespace`, `service` and `operation`. The four queries are:

```promql
sum by (namespace, service, operation) (calculator_operations_count_total)
sum by (namespace, service, operation) (calculator_operations_processing_seconds_total_count)
sum by (namespace, service, operation) (calculator_operations_processing_seconds_total_sum)
sum by (namespace, service, operation) (calculator_operations_processing_seconds_total_bucket{le="+Inf"})
```

## 5. Verify automatic addition and removal

Run with permission to create and delete a disposable Deployment and Service in `team-a`. The batch copies the working image and security settings, uses a unique instance selector, verifies four → five → four healthy targets, and cleans up the resources it owns. The monitoring configuration is kept fixed.

```bash
bash scripts/verify-discovery.sh dynamic
bash .devcontainer/preflight.sh steady
```

On Windows, stop the approved Codespace when finished and confirm `Shutdown`:

```powershell
gh codespace stop -c $cs
gh codespace list -R AtharvaPatil7967/AKM_Cloud_Engineering
```

## Local application tests

From a Linux checkout with Python 3.12:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

The tests run in-process. The [CI workflow](.github/workflows/ci.yml) builds the Linux image and gates publishing on an explicitly requested run with successful tests and build.

