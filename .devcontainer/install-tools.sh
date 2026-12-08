#!/usr/bin/env bash
set -euo pipefail

if [[ ${CODESPACES:-} != true || $(uname -sm) != 'Linux x86_64' ]]; then
  echo 'Run this installer only inside the approved Linux/amd64 GitHub Codespace.' >&2
  exit 1
fi

umask 077
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$work"

fetch() {
  curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' \
    --retry 2 --max-time 120 -o "$2" "$1"
  printf '%s  %s\n' "$3" "$2" | sha256sum --check --strict -
}

fetch https://github.com/kubernetes-sigs/kind/releases/download/v0.33.0/kind-linux-amd64 \
  kind aee6151561422756b764a4ae28e7f44cda5af5a9eead3cc9985112b1de8d8e0d
fetch https://dl.k8s.io/release/v1.36.4/bin/linux/amd64/kubectl \
  kubectl 8b8f088da2dab964f853b38464033b1be15ede2839eca751482357c45abdd05a
fetch https://get.helm.sh/helm-v4.3.3-linux-amd64.tar.gz \
  helm.tar.gz 6cdf79e68da335e67f615c89c9ff090ff4733dbfef5ee8fd5f93ffbdd7460656
tar -xzf helm.tar.gz -- linux-amd64/helm

# Keep trial binaries separate from tools shipped by the devcontainer image.
bin="$HOME/.local/akm-codespaces/bin"
install -d -m 0700 "$bin"
install -m 0755 kind kubectl linux-amd64/helm "$bin/"
"$bin/kind" version
"$bin/kubectl" version --client
"$bin/helm" version --short
