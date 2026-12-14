#!/usr/bin/env bash
set -euo pipefail

mode=${1:-baseline}
case "$mode" in baseline|dynamic) ;; *) echo 'Usage: bash scripts/verify-discovery.sh [baseline|dynamic]' >&2; exit 2 ;; esac
context=kind-akm-cloud-trial
test "$(kubectl config current-context)" = "$context"
k=(kubectl --context "$context" --request-timeout=15s)
ns=team-a
port=$("${k[@]}" -n monitoring get svc akm-monitoring-prometheus -o json |
  jq -er '.spec.ports[] | select(.port == 9090) | .name')
prom="/api/v1/namespaces/monitoring/services/http:akm-monitoring-prometheus:$port/proxy"
expected='[["team-a","calculator-a1"],["team-a","calculator-a2"],["team-b","calculator-b1"],["team-b","calculator-b2"]]'

wait_for_targets() {
  local stage=$1 pairs=$2 data end=$((SECONDS + 75))
  while (( SECONDS < end )); do
    if data=$("${k[@]}" get --raw "$prom/api/v1/targets?state=active" |
      jq -ce 'select(.status == "success") |
        [.data.activeTargets[] | select(.scrapePool | startswith("serviceMonitor/monitoring/calculator/")) |
          [.labels.namespace,.labels.service,.health,.lastError]] | sort') &&
      jq -e --argjson pairs "$pairs" '. == ($pairs | map(. + ["up", ""]) | sort)' <<< "$data" >/dev/null; then
      printf '%s %s\n' "$stage" "$data"
      return
    fi
    sleep 5
  done
  printf '%s target check timed out; last result %s\n' "$stage" "${data:-unavailable}" >&2
  return 1
}

wait_for_targets baseline "$expected"
if [[ "$mode" == baseline ]]; then
  expected_series=$(jq -c '[.[] | . as $pair | ("add", "multiply") | $pair + [.]] | sort' <<< "$expected")
  for metric in calculator_operations_count_total \
    calculator_operations_processing_seconds_total_count \
    calculator_operations_processing_seconds_total_sum \
    'calculator_operations_processing_seconds_total_bucket{le="+Inf"}'; do
    query=$(jq -rn --arg q "sum by (namespace, service, operation) ($metric)" '$q|@uri')
    rows=$("${k[@]}" get --raw "$prom/api/v1/query?query=$query" |
      jq -ce 'select(.status == "success") | [.data.result[] |
        [.metric.namespace,.metric.service,.metric.operation,(.value[1] | tonumber)]] | sort')
    jq -e --argjson series "$expected_series" \
      'map(.[0:3]) == $series and all(.[]; .[3] > 0)' <<< "$rows" >/dev/null
    printf '%s %s\n' "$metric" "$rows"
    case "$metric" in
      calculator_operations_count_total) counter=$rows ;;
      *_count|*_bucket*) test "$rows" = "$counter" ;;
    esac
  done
  exit 0
fi

name="calculator-discovery-$(openssl rand -hex 4)"
created=()
cleanup() {
  if ((${#created[@]})); then
    kubectl --context "$context" -n "$ns" delete "${created[@]}" --timeout=85s
    created=()
  fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

for kind in deployment service; do
  "${k[@]}" -n "$ns" get "$kind" calculator-a1 -o json |
    jq --arg name "$name" '
      .metadata = {name:$name, namespace:.metadata.namespace, labels:.metadata.labels} |
      del(.status) | "app.kubernetes.io/instance" as $instance |
      .metadata.labels[$instance]=$name |
      if .kind == "Deployment" then
        .spec.selector.matchLabels[$instance]=$name | .spec.template.metadata.labels[$instance]=$name
      else
        del(.spec.clusterIP, .spec.clusterIPs, .spec.ipFamilies, .spec.ipFamilyPolicy) |
        .spec.selector[$instance]=$name
      end' |
    "${k[@]}" create --validate=strict -f -
  created+=("$kind/$name")
done
kubectl --context "$context" -n "$ns" wait --for=condition=Available "deployment/$name" --timeout=120s
five=$(jq -c --arg ns "$ns" --arg name "$name" '. + [[$ns,$name]]' <<< "$expected")
wait_for_targets discovered "$five"
cleanup
wait_for_targets restored "$expected"
