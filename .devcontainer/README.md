# AKM Codespaces runtime trial

For a reviewer deployment from the submission branch, use the [project README](../README.md). The historical trial below used `akm-codespaces-runtime` and its own approved session limit.

Run these steps after snapshot transfer and separate authorization for one trial. The pinned Ubuntu container provides OpenSSH for GitHub's managed tunnel and uses the existing Docker-in-Docker daemon. Tool installation runs explicitly after access is verified.

## Before starting Kind

1. Open GitHub **Settings → Billing & licensing → Usage** and check remaining included compute and storage. Under **Budgets and alerts**, verify Codespaces overage is blocked. Zero billable usage so far does not establish a spending lock. Stop here if the billing owner, allowance or spending protection is unclear.
2. Open the private repository and select the approved tip of `akm-codespaces-runtime`. Click **Code → Codespaces → … → New with options**. Choose `.devcontainer/devcontainer.json` and **4 cores / 16 GiB RAM / 32 GiB storage** (`standardLinux32gb`). Confirm the billing owner. Click **Create codespace** once and start the 60-minute wall-clock timer.
3. In the web editor open **Terminal → New Terminal**. On Windows, list the new instance with `gh codespace list -R AtharvaPatil7967/AKM_Cloud_Engineering` and confirm SSH with `gh codespace ssh -c <new-name> -- whoami` (expected `vscode`). If the editor hangs, try that SSH path and capture sanitized creation or browser Console/Network errors. If both paths fail, stop that instance and preserve the evidence.
4. From the repository root in the browser terminal or the SSH session, confirm `git rev-parse HEAD` matches the approved commit. Run the commands below. The installer should report valid checksums and the pinned tool versions. Preflight prints measured capacity, disk/inodes, cgroups and registry reachability. Stop on a failed check.

```bash
bash .devcontainer/install-tools.sh
bash .devcontainer/preflight.sh host
```

Disk reserve per relevant filesystem is the greater of **5 GiB** or **15% of measured capacity**, with inode usage below 90%. The host needs the reserve plus **14 GiB** projected growth after tool installation. The node gate uses **10 GiB** remaining growth before deploying workloads. Run `bash .devcontainer/preflight.sh steady` during and after live verification to check the reserve and `DiskPressure=False`. On a 32 GiB filesystem the thresholds are 19, 15 and 5 GiB. A larger underlying filesystem can produce a higher reserve. Treat the mounts independently without adding their reported free sizes.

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

Verify private service access using an assignment workload during the mandatory rollout. Bind kubectl forwarding to `127.0.0.1`, add the port manually in the Codespaces Ports panel, and verify **Private** before opening it in the authenticated browser. Keep the API, Docker socket and kubeconfig private. [Private port forwarding](https://docs.github.com/en/codespaces/reference/security-in-github-codespaces)

Provision a namespace-local `ghcr-pull-secret` in each Calculator namespace with approved package-read access. Use hidden input and direct Secret submission. Provision the separate Grafana admin Secret through the authorized workflow. Capture sanitized evidence. Before the time cap, run `gh codespace stop -c <new-name>` from Windows or use **github.com/codespaces → … → Stop codespace**, then verify `Shutdown` with `gh codespace list`. Stopped instances still consume storage allowance. [Codespace lifecycle](https://docs.github.com/en/codespaces/about-codespaces/understanding-the-codespace-lifecycle)
