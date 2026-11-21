# CI cost and delivery

Keep necessary verification and ship useful changes. Reduce redundant candidates
and repeated work; a smaller bill is not evidence of adequate QA.

## Repository workflow

Follow `docs/engineering/PLAYIDE-DELIVERY.md`: small coherent direct-to-`main` increments, one integrating writer, targeted checks and `nox -t fast` before committing. Respect active hooks and batch into the next passing full-tier push when required.

## Choose checks by the changed risk

| Change | First check | Required follow-through |
| --- | --- | --- |
| Iteration | Affected tests, then `nox -t fast` | Keep all configured fast sessions and negative controls. |
| Full acceptance | `nox -t full` at the existing full/release boundary or when an installed hook requires it | The manual hosted full tier complements rather than replaces required local hooks. |
| Changed implementation | `python scripts/verify_release.py` | Report SOURCE_REVIEW_REQUIRED separately; agents must never restamp trusted source to pass. |

Focused checks shorten diagnosis. They do not replace existing merge, release,
security, compatibility, coverage or acceptance requirements. Shared runtime,
dependency, test-runner or workflow changes need the broader applicable gates.

## Publish a coherent candidate

1. Inspect current branches and open PRs. Assign one integrating writer for shared
   CI, configuration and lockfiles; preserve other agents' work.
2. Finish one reviewable increment, run its focused checks and required local gate,
   then publish together. Keep ownership claims timely where the repository requires them.
3. Read the actual remote result for that commit. On failure, capture the first
   relevant error, diagnose locally where possible, and retry the smallest failed
   job set only when a fix or transient-failure explanation warrants it.
4. Request a preview or manual heavy run when someone needs that result. Reuse
   valid evidence for an unchanged candidate; do not poll by dispatching workflows.
5. Record commit/PR, check scope, commands, outcomes, run links and retry reason in
   the existing handoff or change record. Keep blocked and unrun checks explicit.

## CI/CD warnings

> [!WARNING]
> Hosted fast checks already run for PRs and pushes to main; the full tier and release smoke workflow are manual. Do not recreate nightly/full-per-push checks or dispatch release evidence for prose-only changes.

GitHub can repeat dependent jobs when a failed job is rerun. A cancelled or
previously green run is not proof about a changed candidate. Do not add `[skip ci]`,
disable required jobs, lower thresholds or use forced green results as a cost control.
Path-filter changes require coverage proof and compatible required-check behaviour.

This guide does not grant model-owner approval, credential access, paid provider calls, migration or production deployment authority. Keep NOT_RUN, source review, functional evidence and release readiness separate.

## Measure the outcome

Use the existing run/deployment records: accepted change, commit, run attempt, job
duration, outcome and retry reason. Compare runner minutes, elapsed delivery time
and failed/repeated work per accepted change. Keep provider CPU usage, credits and
actual invoices separate; job counts and elapsed wall time alone are not billed cost.
This guidance adds no schedule, workflow, dependency or paid service.

References: [GitHub job reruns](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs)
and [skipped workflow checks](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/skip-workflow-runs).
