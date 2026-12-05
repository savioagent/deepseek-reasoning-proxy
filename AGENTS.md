# Repository agent directives: SavioCluster-only CI

**Effective intent:** no GitHub-hosted Actions. GitHub is source control, PR review, and commit-status readback, not the compute runner. Do not invoke `workflow_dispatch`, reruns, GitHub-hosted jobs, or a generic GitHub self-hosted shell executor. Existing hosted workflows are legacy evidence; disabling those triggers and changing required checks are separately reviewed repository-admin operations. Do not fabricate a green check because Actions credits are exhausted.

For any new or changed commit:
1. Determine the exact 40-character source SHA and the repository's numeric GitHub identity. If this project lacks an operator-enrolled ClusterMCP CI recipe and immutable offline image, report **CI_NOT_ENROLLED** and open a reviewed intake request. Never borrow another repository's image or job, use an HPC login node, or run untrusted repo code on the SavioCluster host.
2. When enrolled, use authenticated ClusterMCP `runner_preflight`, `ci_start` at the exact SHA, `ci_status` / `ci_logs`, and `ci_publish_status` only after a durable terminal task verifies actual test results, matching exit codes and container cleanup. If a submission is ambiguous, reconcile the original request ID; never silently repeat it.
3. Keep GitHub changes on independently reviewed PRs. Do not self-approve, bypass protected release gates, force-push, or rewrite a failed/unexecuted status to green. Commit messages may request `[skip ci]` during migration, but that marker is **not proof** that hosted Actions have been disabled.
4. The full owner repository fleet is **discovery/intake**, not automatic permission. Each repo requires independently reviewed numeric ID, literal branch routes, fixed CI argv and hashed immutable runtime image, resource budget, and explicit site-policy enrollment. No wildcard access.
5. Researchstack Slurm scientific execution needs its own frozen and approved ledger plus a one-use ClusterMCP approval; existing project-specific approved scheduler rules remain applicable until explicitly reconciled. Repo membership never grants Slurm submission, host SSH or DeskVNC control. DeskVNC requires attended host enrollment, human-takeover protection and live acceptance.
6. The 84 advertised ClusterMCP tools are not automatically certified operational. Preserve scientific lineage, identities, negative controls, artifact checks and failures. Read both logical retained-workspace quota and physical ZFS dataset/pool headroom before parallel CI. Never purge referenced workspaces or disclose credentials.

Fleet ledger: https://github.com/saviochow/clustermcp/pull/141
Operator intake tracker: https://github.com/saviochow/clustermcp/issues/140

**This directive does not itself enroll a repo, start a CI job, activate Slurm/DeskVNC, or authorize production deployment.**
