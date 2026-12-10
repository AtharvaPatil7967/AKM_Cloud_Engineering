#!/usr/bin/env bash
set -euo pipefail

if [[ ${CODESPACES:-} != true || $(uname -sm) != 'Linux x86_64' ]]; then
  echo 'Run this preflight only inside the approved Linux/amd64 GitHub Codespace.' >&2
  exit 1
fi

bin="$HOME/.local/akm-codespaces/bin"
export PATH="$bin:$PATH"
unset DOCKER_CONTEXT DOCKER_TLS_VERIFY DOCKER_CERT_PATH
export DOCKER_HOST=unix:///var/run/docker.sock

# This probe walks the visible ancestor chain. A cgroup namespace can mask parents.
cgroup_probe=$(cat <<'EOF'
set -eu
printf 'architecture=%s online_cpus=%s affinity_cpus=%s\n' "$(uname -m)" "$(getconf _NPROCESSORS_ONLN)" "$(nproc)"
awk '/^(MemTotal|MemAvailable|SwapTotal|SwapFree):/ {print}' /proc/meminfo
grep '^Cpus_allowed_list:' /proc/self/status
test "$(stat -fc %T /sys/fs/cgroup)" = cgroup2fs
awk '$5=="/sys/fs/cgroup" {print "cgroup_mount_root=" $4}' /proc/self/mountinfo
relative=$(awk -F: '$1=="0" {print $3}' /proc/self/cgroup)
current="/sys/fs/cgroup${relative%/}"
test -d "$current"
while :; do
  echo "cgroup=${current#/sys/fs/cgroup}"
  for key in cgroup.controllers cpu.max cpuset.cpus.effective memory.max memory.current pids.max; do
    if [ -r "$current/$key" ]; then
      printf '%s=%s\n' "$key" "$(cat "$current/$key")"
    fi
  done
  [ "$current" != /sys/fs/cgroup ] || break
  current=${current%/*}
done
EOF
)

# Assess every backing path separately. Never sum free space across mounts.
check_disk() {
  local growth=$1 path size free inodes reserve
  shift
  local gib=$((1024 * 1024 * 1024))
  for path in "$@"; do
    findmnt -T "$path" -o SOURCE,FSTYPE,TARGET
    read -r size free inodes < <(df -B1 --output=size,avail,ipcent "$path" | tail -n 1)
    reserve=$(((size * 15 + 99) / 100))
    if ((reserve < 5 * gib)); then reserve=$((5 * gib)); fi
    printf 'path=%s bytes_total=%s bytes_free=%s inode_used=%s planned_growth_gib=%s minimum_free_bytes=%s\n' \
      "$path" "$size" "$free" "$inodes" "$growth" "$((reserve + growth * gib))"
    [[ $inodes =~ ^[0-9]+%$ ]] && (( ${inodes%%%} < 90 && free >= reserve + growth * gib )) ||
      { echo "Insufficient verified disk or inode headroom on $path" >&2; return 1; }
  done
}

docker_disk() {
  local root
  root=$(docker info --format '{{.DockerRootDir}}')
  local paths=("$root")
  if [[ -d /var/lib/containerd ]]; then paths+=(/var/lib/containerd); fi
  docker system df -v
  check_disk "$1" "${paths[@]}"
}

case "${1:-host}" in
  host)
    bash -c "$cgroup_probe"
    # Refuse a bind-mounted Docker socket or an engine outside this devcontainer.
    if mountpoint -q /var/run/docker.sock || ! pgrep -x dockerd >/dev/null; then
      echo 'Expected the dedicated in-container Docker daemon.' >&2
      exit 1
    fi
    kind version
    kubectl version --client
    helm version --short
    docker version --format 'Docker server={{.Server.Version}} {{.Server.Os}}/{{.Server.Arch}}'
    test "$(docker version --format '{{.Server.Version}}/{{.Server.Os}}/{{.Server.Arch}}')" = 29.10.1/linux/amd64
    docker info --format 'cgroup={{.CgroupVersion}} driver={{.CgroupDriver}} storage={{.Driver}} root={{.DockerRootDir}}'
    test "$(docker info --format '{{.CgroupVersion}}')" = 2
    df -h . "$bin" /tmp
    df -i . "$bin" /tmp
    docker_disk 14
    for endpoint in ghcr.io registry-1.docker.io; do
      status=$(curl --silent --show-error --connect-timeout 8 --max-time 15 -o /dev/null \
        -w '%{http_code}' "https://$endpoint/v2/")
      [[ $status == 200 || $status == 401 ]]
      printf 'registry=%s http=%s\n' "$endpoint" "$status"
    done
    ;;
  node|steady)
    node=akm-cloud-trial-control-plane
    growth=10
    if [[ $1 == steady ]]; then growth=0; fi
    kube="$HOME/.config/akm-codespaces/kubeconfig"
    test "$(kubectl --kubeconfig "$kube" config current-context)" = kind-akm-cloud-trial
    server=$(kubectl --kubeconfig "$kube" config view --minify -o 'jsonpath={.clusters[0].cluster.server}')
    [[ $server == https://127.0.0.1:* ]]
    docker_disk "$growth"
    docker exec "$node" bash -c "$(declare -f check_disk); check_disk \"\$@\"" bash "$growth" \
      /var/lib/containerd /var/lib/kubelet /var/log
    docker inspect --format 'node CPU quota/period={{.HostConfig.CpuQuota}}/{{.HostConfig.CpuPeriod}} nanoCPU={{.HostConfig.NanoCpus}} cpuset={{.HostConfig.CpusetCpus}} RAM bytes={{.HostConfig.Memory}} PIDs={{.HostConfig.PidsLimit}}' "$node"
    docker exec "$node" bash -c "$cgroup_probe"
    # Use the node's PID as seen by the nested daemon to reveal outer limits where visible.
    pid=$(docker inspect --format '{{.State.Pid}}' "$node")
    if [[ -r /proc/$pid/cgroup ]]; then
      relative=$(awk -F: '$1=="0" {print $3}' "/proc/$pid/cgroup")
      echo "node_from_devcontainer_cgroup=$relative"
      outer="/sys/fs/cgroup${relative%/}"
      while [[ -d $outer && $outer == /sys/fs/cgroup* ]]; do
        for field in cpu.max cpuset.cpus.effective memory.max memory.current pids.max; do
          if [[ -r $outer/$field ]]; then
            printf 'outer=%s %s=%s\n' "${outer#/sys/fs/cgroup}" "$field" "$(cat "$outer/$field")"
          fi
        done
        [[ $outer != /sys/fs/cgroup ]] || break
        outer=${outer%/*}
      done
    else
      echo 'Outer node cgroup is hidden. Obtain auditable limits before accepting the runtime.' >&2
    fi
    k=(kubectl --kubeconfig "$kube" --context kind-akm-cloud-trial --request-timeout=15s)
    "${k[@]}" version
    "${k[@]}" get --raw='/readyz'
    printf '\n'
    "${k[@]}" get nodes -o 'custom-columns=NAME:.metadata.name,ARCH:.status.nodeInfo.architecture,CPU:.status.capacity.cpu,ALLOC_CPU:.status.allocatable.cpu,RAM:.status.capacity.memory,ALLOC_RAM:.status.allocatable.memory,STORAGE:.status.allocatable.ephemeral-storage'
    "${k[@]}" wait --for=condition=Ready "node/$node" --timeout=60s
    test "$("${k[@]}" get "node/$node" -o 'jsonpath={.status.conditions[?(@.type=="DiskPressure")].status}')" = False
    "${k[@]}" -n kube-system get pods -o wide
    ;;
  *) echo "Usage: bash .devcontainer/preflight.sh [host|node|steady]" >&2; exit 2 ;;
esac
