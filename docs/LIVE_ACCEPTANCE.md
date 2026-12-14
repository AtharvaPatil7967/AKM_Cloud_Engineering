# Mandatory acceptance evidence

## Implemented and verified

| Requirements | Evidence |
| --- | --- |
| M-01 | Helm reported `akm-monitoring` revision 1 deployed from the checksum-verified kube-prometheus-stack 94.5.0 archive. Grafana and the Operator were 1/1 Ready, and Prometheus and Alertmanager were 2/2 Ready. Private HTTP readiness or health checks passed for all three monitoring services. |
| M-02–M-05 | The Linux/amd64 FastAPI image ran successfully. The OOP Calculator serves `/add` and `/multiply` with a random 1–60 second delay and exports an operation Counter and processing-time Histogram. Source, tests and recipe are included. |
| M-06–M-07 | Hosted CI passed 44 tests, built Linux/amd64 and published to private GHCR after its prerequisite jobs. The published digest was pulled and smoke-tested. [Hosted run](https://github.com/AtharvaPatil7967/AKM_Cloud_Engineering/actions/runs/47767337520) |
| M-08–M-09 | Four named Deployments across `team-a` and `team-b` rolled out. Four Pods pulled the pinned private image and were Ready with zero restarts. All four ClusterIP Services and EndpointSlices were verified. Both arithmetic requests succeeded on every instance (eight total). |
| M-10 | `calculator-a3` was created in `team-a`. Active Calculator targets changed from four healthy targets to five, then back to the original four after its Deployment and Service were deleted. Prometheus and ServiceMonitor specifications remained unchanged. |
| M-11–M-12 | All four baseline targets were UP with empty scrape errors. The operation Counter, Histogram count, sum and +Inf bucket each returned eight series, covering two operations on each of four Services. Counter and Histogram counts matched. |

Baseline target identity: `team-a/calculator-a1`, `team-a/calculator-a2`, `team-b/calculator-b1`, `team-b/calculator-b2`. The temporary fifth target was `team-a/calculator-a3`. Final steady preflight exited 0, with about 24.13 GiB free, 13.05 GiB memory available, 4% inode use, the node Ready and all monitoring Pods Ready.

The live Calculator results above summarize execution reported by the operator. The [README](../README.md) contains the reproduction commands and PromQL. It uses in-container Python for HTTP requests and Bash with jq for discovery and query verification.
