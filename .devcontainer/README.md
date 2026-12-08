# AKM Codespaces runtime trial

Run the commands below only in the approved GitHub Codespace after the separate trial authorization. The devcontainer uses a pinned Ubuntu 24.04 image and a privileged Docker-in-Docker feature for its own Docker Engine. It downloads checksum-pinned CLI tools into a dedicated user-local directory. Startup does not create a Kubernetes cluster or configure application credentials.

## Before starting Kind

Use a 4-core, 16 GB machine. Check the private repository, remaining compute and storage, and confirm a 60-minute initial trial cap from provisioning. Keep paid usage disabled. The hosted Docker filesystem needs at least 40 GiB free after environment setup. Keep administrative port visibility Private. [Codespaces billing](https://docs.github.com/en/billing/concepts/product-billing/github-codespaces)

```bash
bash .devcontainer/preflight.sh host
```

Compare observed architecture, processor affinity and minimum finite ancestor CPU quota with the selected machine. For RAM, use the lower of system memory and finite ancestor `memory.max` values and subtract current usage when estimating headroom. Note the smallest finite PID limit. An entry of `max` is unlimited at that level. A private cgroup namespace can hide limits above its mount. Unresolved measurements leave acceptance pending. Registry HTTP 200 or 401 shows registry reachability. The node's successful pinned image pull and the separate private GHCR pull establish more.

## Phase 3C.2 after approval

```bash
export PATH="$HOME/.local/akm-codespaces/bin:$PATH"
unset DOCKER_CONTEXT DOCKER_TLS_VERIFY DOCKER_CERT_PATH
export DOCKER_HOST=unix:///var/run/docker.sock
export KIND_EXPERIMENTAL_PROVIDER=docker
umask 077
kube="$HOME/.config/akm-codespaces/kubeconfig"
mkdir -p "$(dirname "$kube")"
test ! -e "$kube" && test ! -L "$kube" || { echo 'Kubeconfig already exists'; exit 1; }
if kind get clusters | grep -Fxq akm-cloud-trial; then
  echo 'Trial cluster already exists'
  exit 1
fi
kind create cluster --name akm-cloud-trial --config .devcontainer/kind.yaml \
  --kubeconfig "$kube" --wait 3m
bash .devcontainer/preflight.sh node
```

Record the devcontainer and nested node cgroup results, engine node limits, Kubernetes server and allocatable resources, and system Pod readiness. Capacity should describe the effective CPU and RAM available to the node. Allocatable must remain within it after reservations. Investigate inconsistent results before workload deployment. Check the disk again after the image pull. The existing v1.36.7 offline evidence stays historical. Recheck version-sensitive manifests and CRDs with actual server-version schemas, then use strict server dry runs in their dependency order when authorized.

In Phase 3D, use an approved disposable internal Service for the first access check. Run `kubectl --kubeconfig "$kube" --context kind-akm-cloud-trial -n <practice-namespace> port-forward --address=127.0.0.1 svc/<practice-service> 18080:<service-port>` with the placeholders filled. Add port 18080 manually in the Codespaces Ports panel, verify **Private**, and open it through the authenticated browser. Later repeat this pattern for Prometheus and Grafana. Close forwarding when done. API, Docker socket and kubeconfig stay private. [Private port forwarding](https://docs.github.com/en/codespaces/reference/security-in-github-codespaces)

Provision a namespace-local `ghcr-pull-secret` in each Calculator namespace only in the authorized deployment phase. Use an approved package-read credential via hidden input and direct Secret submission. Provision the separate Grafana admin Secret through the authorized workflow. Capture only sanitized output outside credential files. At the time cap stop the Codespace via the Codespaces page, verify it is stopped, and retain approved work on the private branch or transfer it through an authorized private channel. Storage accrues while stopped. Delete the Codespace later only after verifying the evidence is preserved and cleanup is approved. [Codespace lifecycle](https://docs.github.com/en/codespaces/about-codespaces/understanding-the-codespace-lifecycle)
