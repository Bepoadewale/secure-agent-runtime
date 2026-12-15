# Roadmap

- [x] Local-first core: hardened Docker task execution, bounded fixture modification, artifacts, policy/capabilities, prompt-injection containment, and scoped synthetic secrets.
- [x] Local recovery: durable SQLite task/audit/artifact state, API restart recovery, active cancellation, and project-labelled orphan reaping.
- [x] Local observability: Prometheus metrics plus a `sandbox.execute` trace exported through an OTel Collector to Jaeger; the project Compose stack includes Grafana.
- [x] Local Kubernetes validation: kind bootstrap, hardened control-plane Helm deployment, and readiness smoke check. The kind pod does not execute Docker sandboxes.
- [x] Documentation/adapters: gVisor, Firecracker, SPIFFE/Vault, OPA sidecar, MCP, and broader production deployment patterns.
- [ ] Production validation: dedicated hardened Docker host; gVisor or Firecracker execution; enterprise OIDC/JWKS; OPA sidecar; Redis/PostgreSQL queue; Vault/SPIRE; egress proxy; cluster-wide admission policy; distributed worker/Kubernetes sandbox backend; and production Grafana/SLO operations.

## Proposed execution-guided optimiser

This is future work built on the existing sandbox boundary, not an executed optimisation result. Start with Python functions; SQL is a separate later extension.

1. Define a baseline task contract, representative training inputs and separate hidden holdout cases.
2. Execute untrusted candidate programs in bounded sandboxes with time, memory and output limits; the model cannot choose its isolation or access credentials.
3. Reject wrong results, errors, timeouts, resource violations and harness tampering. Protect the evaluator, measurement inputs and holdout cases from candidate code.
4. Compare repeated baseline and candidate timings under a recorded environment; retain candidate, baseline, outcomes, regressions and failure classifications.
5. Run a target of at least 100 controlled trials and publish the observed correctness and performance results, including failures and inconclusive experiments. Add SQL only after Python evaluation is reliable.

Existing Docker isolation is not VM-equivalent; stronger isolation remains a separate unverified adapter. No safety or performance claim follows from the roadmap alone.
