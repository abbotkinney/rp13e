# HR adapter for R-LINK

HR means Hardware & Resource Relations. This port reuses the existing semantic registry and RPRL/RPFS dry-run primitives from experiment/machine-semantic-registry-v0.1.

HR may enumerate MCP tools and invoke only: list_nodes, list_metrics, get_metrics_details, query_metrics. It emits advertised, invoked, verified, blocked and failed evidence. A verified capability is eligible for review only; HR cannot enroll, authorize, issue keys, assign leases or enable relay. Unknown and state-changing tools are inventoried, never invoked unattended.

Oscar returns OK, DEFER or REFUSE (never APPROVE). Phonecian Supervisor remains the sole lease/quota/revocation authority. R-LINK enforces a separately issued signed scope grant. The copied RPFS/RPRL and semantic adapter remain dry-run. The experimental x256 key is not copied or used as production identity material.
