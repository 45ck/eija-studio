# ADR-0228: Hosted CI on pull requests, nightly full tier and auto-merge

* Status: accepted
* Date: 2026-11-11
* Lane: quality / delivery

## Context and problem statement

ADR-0017 kept the GitHub workflows on manual `workflow_dispatch` because hosted CI was not available. The repository is now public, and GitHub's standard hosted runners are free for public repositories. With every check run by hand inside an agent session, finished pull requests waited for someone to run the gates: #210 and #212 sat green-but-unchecked from 8 to 11 November 2026 because the sessions that opened them were paused. Merge evidence lived in session transcripts rather than on the pull request.

This record supersedes only the "manual dispatch until hosted CI is enabled" part of ADR-0017. Its nox sessions, tiers and noslop hooks stand.

## Decision drivers

* Lead time: a pull request gets a result in minutes without a human or agent having to run anything.
* Cost: $0 a month. Only standard Linux runners; larger and macOS runners are billed even for public repositories.
* One definition of a gate: the hosted job runs the same `nox -t fast` / `nox -t full` a contributor runs locally.
* No weaker gates: nothing is skipped, quarantined or relaxed to get a hosted run green.

## Considered options

* GitHub Actions on standard runners, triggered on pull requests, pushes to main and a nightly schedule (chosen).
* Keep manual dispatch and rely on local runs (rejected: the stall described above).
* A third-party CI service (rejected: a second configuration to keep in step, no cost advantage for a public repository).
* Self-hosted runners (rejected: a machine to maintain, and a security risk for pull requests from forks).

## Decision outcome

`.github/workflows/quality.yml`:

* `fast` job: every pull request to `main` and every push to `main` runs `nox -t fast` on Python 3.12 (about 2 minutes of tests on 4 cores, under 15 minutes cap).
* `full` job: nightly at 15:17 UTC, and on manual dispatch, runs `nox -t full` (about 13 minutes, 30-minute cap; amended 14 November 2026: 43 minutes measured after the 11 to 14 November gates, 60-minute cap, see [the second tests and gates inspection](../quality/inspections/2026-11-14-tests-gates-docs-deeper.md#r1-the-full-tier)). The nightly run skips itself when `main` has not changed for 26 hours. A failed nightly run opens one issue, "Nightly full tier failed on main", or comments on it if it is already open.
* Docs-only changes are **not** excluded with `paths-ignore`. The fast tier contains docs gates (`docs_links`, `adr_index`, `community_files`), and a required check that never starts leaves a pull request blocked.
* Concurrency groups cancel a superseded run on the same ref; pip caching is keyed on `pyproject.toml`.

`.github/workflows/guardrails.yml` now runs automatically on pull requests that touch `.githooks/**`, `.claude/settings.json` or `.claude/hooks/**`, and again when labels change, requiring the `noslop-approved` label. Manual dispatch with a PR number remains.

`test.yml` (release verification and HTTP smoke on Python 3.11 and 3.13) stays manual: it is release evidence, not a per-change gate.

Merging: the `fast` check is to be a required status on `main`, with GitHub's native auto-merge allowed, so a pull request merges itself when green. Both are repository settings that only the owner can change; until they are set, the check is advisory and merges stay manual.

### Consequences

* Good: every pull request carries its own gate result; paused agent sessions no longer stall merges.
* Good: a nightly full tier catches the slow gates (`formal_tla`, `coverage`, mutation-adjacent sessions) without slowing pull requests.
* Bad: browser tests (`EIJA_BROWSER_TESTS=1`) and `audit` network checks are not in the hosted fast tier; they stay local or in the full tier as before.
* Bad: hosted results are Linux-only; the Windows reference PC remains the place where Windows-specific behaviour is checked.
* Revisit when: the fast job exceeds 10 minutes, the repository becomes private (standard runners then bill per minute), or GitHub changes public-repository runner pricing.

## OSS check (required for any custom module)

No custom module. GitHub Actions and the existing nox sessions only.

## Amendment, 13 November 2026: a skipped gate is not a green gate

A Fagan inspection of the gates ([log](../quality/inspections/2026-11-13-tests-gates-docs.md)) found three gaps in this record:

* **The hosted jobs installed fewer extras than a local run.** Without `graph`, `graph-formal`, `okf`, `interop-api`, `smt` and `mutation`, the graph tests, `formal_smt` and `mutation_quick` skip, and nox exits 0 for a skipped session, so a hosted run could be green with gates that never ran. Both jobs now install those extras.
* **The workflow read only nox's exit code.** Both jobs now write `nox --report` and run `python -m quality.tools.nox_report`. In the fast tier any skipped session fails the job (`--fail-on-skip`). The nightly full tier lists every NOT_RUN session in the job summary, because some of its gates need Docker or Java that a standard runner may lack.
* **"Browser tests stay local or in the full tier as before" was not true.** No tier selected the `slow` or `browser` tests outside `tests/metrics` and `tests/test_syntax_validator.py`. The new release session `browser_suite` (`quality/sessions/browser.py`) runs them; it is not in the hosted tiers.

## Amendment, 17 November 2026: the billing lock is gone; a CI budget test

* **Hosted jobs start.** Until 15 November 2026 every job was refused with "account is locked due to a billing issue". The nightly of 16 November got a runner (and skipped itself, as `main` had not changed). Over the 30 days to 17 November: 100 runs, 0 billable minutes.
* **Node 24 actions, pinned image.** `actions/checkout` v6.1.0 and `actions/setup-python` v6.3.0 (SHA-pinned) replace the v4/v5 pins, which GitHub was forcing onto Node 24 with a deprecation warning. Jobs run on `ubuntu-24.04` instead of `ubuntu-latest`, which GitHub is moving to Ubuntu 26: an image migration should be a reviewed change, not a red `main` overnight.
* **A budget test.** `tests/test_ci_budget.py` (fast tier) fails when a workflow uses a runner other than the pinned standard image, a job has no timeout or one over 60 minutes, a workflow has no `concurrency` with `cancel-in-progress`, an action is not pinned to a commit SHA, or a schedule runs more than once a day. Each rule has a negative control. `guardrails.yml` gained the concurrency group it lacked.
* **Found by the first hosted runs and a full local pass, same day.** The runner image has no ffmpeg, so one demo test silently skipped (fixed in #273: the jobs install it). `okf` was red on `main` from that same amendment, which left its OKF page stale; `okf` (11 s) now runs in the fast tier. `test_a_request_that_never_sends_its_body_is_answered_and_its_thread_freed` read the 408 answer with one `recv`, which on a hosted runner returned only the head; it now reads to the close. The SARIF schema check, skipped everywhere, runs in `graph_formal_full`.

## Amendment, 17 November 2026: no nightly run

The owner dropped the nightly full tier ("dont need a nightly run"). `quality.yml` keeps the fast tier on every pull request and push to `main`, and the `full` job now runs only on `workflow_dispatch` (any ref, 60-minute cap). The schedule, the skip-if-`main`-unchanged step and the "Nightly full tier failed on main" issue step are gone, and the workflow no longer needs `issues: write`.

* **What only the nightly saw.** The SARIF example's check against the official OASIS schema ran only in `graph_formal_full`. The hosted fast job now fetches the pinned schema (`python -m quality.tools.pinned_jars sarif`) before nox, so the `tests` session runs the check on every pull request; a failed fetch leaves it skipped, which the skip ledger already allows. The other full-only gates (`formal_tla`, `formal_smt`, `coverage`, `mutation_quick`, `conformance_divergence`, `hci`, `metrics` and the rest) run when someone dispatches the full tier, before a release, or locally with `nox -t full`.
* **Budget test.** `tests/test_ci_budget.py` now fails any workflow with a `schedule` trigger, instead of allowing one a day, with negative controls for a daily and a half-hourly cron.
* **Cost.** Standard runners on a public repository stay at $0; dropping the nightly removes about 40 runner-minutes on each day `main` changed.

## Amendment, 1 December 2026: every job on Ubicloud

The owner moved all Actions jobs to Ubicloud and ruled out GitHub-hosted runners ("never use github runners for actions again"). Every job names a pinned Ubicloud x64 standard runner: `quality.yml` fast on `ubicloud-standard-4-ubuntu-2404` (the same 4 vCPU as the GitHub runner it replaces), full on `ubicloud-standard-8-ubuntu-2404`, `test.yml` on `ubicloud-standard-4-ubuntu-2404`, `guardrails.yml` and `archive-branches.yml` on `ubicloud-standard-2-ubuntu-2404`. The opt-in `FAST_RUNNER`/`FULL_RUNNER` variables of 29 November are gone.

* **Budget test.** `tests/test_ci_budget.py` now accepts only those three labels, and refuses GitHub-hosted labels, an unpinned `ubicloud-standard-N`, bigger runners and variable expressions, each with a negative control. Timeouts, concurrency, SHA pins and the no-schedule rule are unchanged, and now bound real spend.
* **Cost.** Ubicloud bills per minute after a $2.50 monthly credit (1,250 standard minutes); premium runners, which Ubicloud enables by default, cost 1.6x standard (2 vCPU $0.00125 vs $0.002 per minute, 4 vCPU $0.0025 vs $0.004, 8 vCPU $0.005 vs $0.008, ubicloud.com pricing, read 1 December 2026). The last GitHub-hosted full tier took 39 minutes on 4 vCPU at $0 (run 46575558622).

## Amendment, 7 December 2026: a sharded full tier, uv installs and no repeated check on `main`

The owner asked for cheaper and faster CI that stays on Ubicloud. Measured before: the fast tier took about 5 minutes on 4 vCPU (run 47694973601: 28 s of it a pip install), and the full tier 41 min 43 s on one 8 vCPU runner (run 46614241616, about $0.21), running about 45 nox sessions one after another with most cores idle.

* **The full tier runs in four shards.** `quality.yml` job `full` is a matrix of four `ubicloud-standard-4-ubuntu-2404` jobs; `full-metrics` then runs `metrics` over their merged `reports/` (it aggregates the lanes' reports, LANE-01). `quality/tools/ci_shards.py` plans the shards from the live `nox -t full --list --json`, longest session first onto the least-loaded shard by measured seconds, so a new full-tier session lands in a shard without a workflow edit; `tests/tools/test_ci_shards.py` checks that every session but `metrics` runs exactly once, with a planted dropped session as negative control. A dispatch with `sessions` still runs just those, in its own job.
* **Lane tests stay single.** In one serial run, lane sessions leave their pytest files to `coverage` (`quality/tools/suite.py`). Shards without `coverage` set `EIJA_SUITE_ELSEWHERE=1` for the same effect. The first sharded run (47790662626) set it on the coverage shard too; its pytest children inherited it and five tests of that switch failed. Now only the other shards get it, and `tests/conftest.py` removes it for every test.
* **Pinned jars in every shard.** In one serial run `graph_formal_full` and `interop_plantuml` fetched the Alloy and PlantUML jars and the SARIF schema before `coverage` reached the tests that need them. In shards they ran elsewhere, so the coverage shard of run 47794163892 skipped five more tests than the serial run (four Alloy checks and the SARIF schema check), found by the Codex review of #289. Every shard now runs `python -m quality.tools.pinned_jars alloy plantuml sarif` before nox; `tests/tools/test_ci_shards.py` checks it.
* **uv installs.** Every quality job installs with a pinned `uv` (0.11.32): 7 s instead of 28 s (run 47790767472).
* **No repeated fast tier on `main`.** A new job `tested` (standard-2, push only) looks for a green pull-request run whose head has the same git tree as the pushed commit. A squash merge of an up-to-date pull request has exactly that tree, so the push skips the 5-minute repeat. A different tree, or an API failure, runs the fast tier as before.
* **Measured after.** Green sharded run 47794163892 (after the rebalance): shards 9 min 59 s, 9 min 53 s, 11 min 7 s, 11 min 17 s, then `metrics` 1 min 27 s; 13 min 48 s wall end to end, against 41 min 43 s. The same 44 sessions ran, with the same single NOT_RUN (`formal_bend_quick`, no Bend image) as the serial run. Billed time (each job rounded up to the minute, standard 4 vCPU at $0.0025 a minute): 46 minutes, about $0.12, against about $0.21. The pull-request fast tier on the same commit took 4 min 7 s (run 47794178171).
* **Premium runners.** The jobs report `VM Family: standard`, so the 1.6x premium rate is not in use.
* **Not done, and why.** No path filters: the fast tier holds the docs gates, and a required check that never starts blocks a pull request (above). The fast tier stays on 4 vCPU: 8 vCPU would save about 1.5 minutes per run at about 40 % more cost.
