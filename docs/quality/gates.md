# Quality gates

Every gate is a nox session in `quality/sessions/` ([ADR-0017](../adr/0017-local-quality-gates.md)) whose thresholds live in
`pyproject.toml` or a checked-in baseline, so tightening or loosening a threshold is one reviewable diff
([ADR-0035](../adr/0035-static-analysis-and-architecture-fitness-functions.md)). Since 2026-11-11 the same tiers also run on
GitHub's hosted runners ([ADR-0228](../adr/0228-hosted-ci-on-pull-requests.md)): the fast tier on every pull request and push to
`main`, the full tier on manual dispatch only (no nightly since 2026-11-17). A local green run shows that this checkout on this machine passed; a hosted run is Linux only.

```sh
nox -t fast       # pre-commit: about 2 minutes on the reference PC (most of it the test suite)
nox -t full       # pre-push and the PR gate
nox -t release    # maintainer release evidence (network, stamped fixture)
nox -s typecheck  # any single gate
```

**Ratchet rule.** A threshold may tighten and never loosen. Where the current code already violates a rule, the violation is
recorded as named debt (a per-file ignore, a baseline entry, a per-module override) with the reason next to it. Debt entries
are removed in the commit that fixes them. Nothing is silenced with a blanket ignore.

**Cost.** The fast tier includes the whole pytest suite; the foundation lane's `tests` session is tagged `fast` only, and `nox -t full`
runs the suite once, inside `coverage` (with `--cov`), so neither hook runs it twice.

**Session order.** nox runs the selected sessions in registration order, and `noxfile.py` registers `metrics` last because its
LANE-01 budget aggregates the reports the other lanes write. Before 2026-11-09 it ran before `property`, `formal_tla`, `bmc` and
`scxml_differential` and so judged the reports the previous run had left (#206).

**Hosted CI spend.** The repository is public, so GitHub's standard Linux runners cost nothing; larger and macOS runners
would be billed even here, and none are used. Measured on 2026-11-09 before triggers were added: 11 Actions runs ever, about 40
runner-minutes. Each job carries a `timeout-minutes` cap (a hung session would otherwise run to the 6-hour default), a
`concurrency` group that cancels a superseded run on the same ref, and pip caching keyed on `pyproject.toml`. There is no
scheduled run: the owner dropped the nightly on 2026-11-17, and the full tier runs when someone dispatches it. Docs-only changes still run the fast tier, because it holds the docs
gates and a required check that never starts blocks a pull request (ADR-0228).
`tests/test_ci_budget.py` holds these rules in the fast tier: every job on the pinned `ubuntu-24.04` image, a timeout of at
most 60 minutes, `concurrency` with `cancel-in-progress` on every workflow, every action pinned to a commit SHA, and no
`schedule` trigger at all. Measured on 2026-11-17: 100 runs since 2026-10-18, 0 billable minutes; until 2026-11-15 every job
was refused by an account billing lock, and the first job to get a runner was a scheduled run of 2026-11-16. To check spend again,
`gh api repos/45ck/eija-studio/actions/runs/<id>/timing` gives a run's billable milliseconds by runner OS, which must stay 0.
**Ubicloud switch (2026-11-29, off by default).** Both `quality.yml` jobs read their runner from a repository variable,
`FAST_RUNNER` and `FULL_RUNNER`, and fall back to the free `ubuntu-24.04` image when it is unset. Setting one to an
Ubicloud label (for example `ubicloud-standard-8` for the full tier) moves that job to Ubicloud once the owner has
installed the Ubicloud GitHub App and set up billing there; Ubicloud bills per minute after a small monthly credit, so
those minutes are no longer free. Deleting the variable falls back at once. The budget test accepts only this
variable form with the free image as its fallback, so the default can never become a billed runner.
`okf` (`python -m quality.okf check`, about 11 s) is in the fast tier since 2026-11-17: an ADR amendment merged on a green
fast run had left its OKF page stale, and only the full tier saw it. The SARIF example's check against the official OASIS
schema had skipped on every machine; `graph_formal_full` now fetches the schema (pinned sha256, `pinned_jars sarif`) and runs it, and since the nightly was dropped the hosted fast job fetches it too, so the check runs in the `tests` session on every pull request.

**Missing prerequisites report `NOT_RUN`, never PASS.** The only gate here that needs anything outside the venv is `audit`
(network). nox exits 0 for a skipped session, and an exit code cannot tell NOT_RUN from PASS, so `audit` **fails** offline with a
`NOT_RUN` message unless `EIJA_ALLOW_NOT_RUN=1` is set (then it skips, prints NOT_RUN, and the reader must not count it as PASS).
Any script that aggregates nox results must treat a skipped session as NOT_RUN. The hosted workflow does so with `python -m quality.tools.nox_report`, which reads `nox --report`: in the fast tier a skipped session fails the job, and the on-demand full tier lists every NOT_RUN session in the job summary. The hosted jobs install the same extras a local run uses (`graph`, `graph-formal`, `okf`, `interop-api`, `smt`, `mutation`, and since 2026-11-14 `metrics`, `hci` and `visual`), so a missing extra cannot quietly skip a gate. A skipped *test* inside a green session is checked too: the `tests` session writes junit and `python -m quality.tools.skip_ledger` fails on any skip that `quality/tools/skip_ledger.json` does not record (counted per file and reason, with every extra installed and no jar fetched). Fewer skips than the ledger is fine; accepting a new skip is a reviewed diff from `--update`. The full tier fetches its pinned Java tools itself (`python -m quality.tools.pinned_jars`, sha256-verified): before 2026-11-14 the Alloy and PlantUML jars had only a manual `curl` in a docstring, so `graph_formal_full` and `interop_plantuml` were NOT_RUN everywhere, the hosted full tier included. The reachability probe is a TCP connect to
`pypi.org:443`, so it does not prove the advisory API answers. Tests that need a `lint`-extra tool (radon, ruff, mypy,
import-linter) skip with a `NOT_RUN:` reason when it is missing; the baseline suite still runs with only `.[dev]`, but the gates
need `.[dev,lint]`.

## Gates

| Gate (nox session) | Tier | Tool (pinned in the `lint` extra) | Configuration | Threshold today | Ratchet |
|---|---|---|---|---|---|
| `lint` | fast, full | Ruff 0.16.9 `check`; `ruff format --check` on lane-owned files only | `[tool.ruff]` | Rules `E W F I B S SIM UP C4 PIE RUF PLE PLW PLC PERF T20`; zero findings after documented per-file debt | Remove a `per-file-ignores` entry when its file is next touched for a real change |
| `typecheck` | fast, full | mypy 2.3.1 with the pydantic plugin | `[tool.mypy]` | `eija_studio.domain` and `.application`: all `--strict` flags; whole package: `check_untyped_defs`, `warn_unused_ignores`, `strict_equality` | See "mypy ratchet plan" below |
| `architecture` | fast, full | import-linter 2.15 (grimp) | `[tool.importlinter]` | 3 contracts kept, 0 broken (see below) | New contracts may be added; a contract is never weakened without a superseding ADR |
| `complexity` | fast, full | xenon 0.9.3 (radon 6.0.1) plus `quality/gates/complexity_ratchet.py` | `quality/gates/complexity_baseline.json` | xenon: average rank A, no module worse than D. Per function (including methods of nested classes): cyclomatic complexity at most 10, except the recorded legacy functions (`complexity_baseline.json`) pinned at today's value. Roots: `src/eija_studio`, `quality` and `demos` (`verification/` is not a root yet: 32 of its functions are over budget, see `docs/engineering/FUTURE-WORK.md`). `tests/` and `scripts/` are outside the ratchet | `python -m quality.gates.complexity_ratchet --update` lowers or removes debt and never adds or raises any (growth stays a failure, covered by a test); the gate fails if debt improved but the baseline was not tightened |
| `dependencies` | fast, full | deptry 0.25.1 | `[tool.deptry]` | 0 issues: every import declared, every runtime dependency used, no transitive imports | Adding a rule ignore needs a written reason in `pyproject.toml` |
| `coverage` | full | pytest-cov 7.1.0 (coverage.py 7.16.2), branch coverage | `[tool.coverage.*]` | `fail_under = 93` (measured 93.78 % on 2026-11-13, Linux, Python 3.13; the floor stayed at 78 from 2026-09-28 until then, 15 points under the measured value, so a large drop could not fail it) | Raise `fail_under` to the new floor whenever coverage rises; reports go to `reports/coverage/` (gitignored) |
| `audit` | release | pip-audit 2.10.1 against the PyPI advisory database | `requirements-tested.txt` | 0 known vulnerabilities in the measured runtime pins. **Currently FAILS**: see "Known audit findings" | Fixes are pin bumps in the tested set (an owner decision). Offline it fails with NOT_RUN (see above) |
| `tests` (foundation lane) | fast | pytest, then `quality/tools/skip_ledger.py` | `[tool.pytest.ini_options]`, `quality/tools/skip_ledger.json` | all pass, and no test skips more often than the ledger records (2026-11-14: 17 skips in 13 groups, the unbuilt `eijagraph` bindings, the TLA and Alloy jars before they are fetched, Docker, real-browser checks and the offline SARIF schema; 158 more are routed, not counted: the property suite and the opt-in HCI tests, which name the session that runs them); the full tier runs the same suite inside `coverage` | Lower the ledger with `--update` when skips go away; a new skip needs a reviewed ledger diff |
| `browser_suite` | release | pytest `-m "slow or browser"` with `EIJA_BROWSER_TESTS=1` (Playwright, Chromium via `EIJA_CHROMIUM`) | `quality/sessions/browser.py` | all pass. Fails with NOT_RUN when Playwright is missing, unless `EIJA_ALLOW_NOT_RUN=1`. Before 2026-11-13 no tier selected these (116 tests in 31 files: the PlayIDE browser walks, the exact-app journey and 26 seeded conformance divergences). 122 pass on 2026-11-14 | Never deselect a test to make it green; fix the test or the product |

### Architecture contracts

1. **Layers**: `interfaces > bootstrap > adapters > application > domain`. A lower layer never imports a higher one.
2. **Vendor-free kernel**: `eija_studio.domain` and `eija_studio.application` import none of `fastapi`, `starlette`, `httpx`,
   `uvicorn`, `sqlite3`, `subprocess`, `socket`, `urllib`, `http`, `requests`, `aiohttp`, `ftplib`, directly or transitively
   through `eija_studio` modules. Third-party internals are not part of the import graph, so a vendor library that itself
   opens sockets is not seen. Filesystem and `os` process calls are not covered (Ruff `S` rules catch some).
3. **Only bootstrap wires adapters**: `domain`, `application` and `interfaces` never import `eija_studio.adapters` directly
   (`bootstrap` may). Indirect reach through `bootstrap` is allowed by design.

The layers contract is `exhaustive`: a new `eija_studio` subpackage added by another lane fails the gate until it is given a
layer (or an `exhaustive_ignores` entry with a reason), so it cannot sit outside the layer order unnoticed.

The older AST test `tests/test_http_and_architecture.py::test_architecture_dependency_direction` stays: it catches direct
imports in a few lines of standard library, whereas import-linter also follows transitive imports.
`tests/test_quality_gates.py` proves the contracts can fail: it copies the kernel, seeds forbidden imports, and requires all
three contracts to break; a second case seeds `urllib`/`socket` into `application` and an unlayered subpackage. The same file
holds negative controls for Ruff (`shell=True` in the domain) and mypy strict (untyped def, implicit Optional). There is no
committed negative control for the coverage floor or deptry, and the ADR does not claim one.

### mypy ratchet plan

`domain` and `application` are strict and green. "Strict" here means annotated, not modelled: about 50 annotations are
`dict[str, Any]` because the packet, receipt and case payloads are still untyped bags, so `warn_return_any` and
`disallow_any_generics` pass without adding real shape safety. Introducing TypedDicts or pydantic models for those payloads is a
ratchet item, and `disallow_any_explicit` stays off until then. `adapters`, `interfaces` and `bootstrap` pass the default profile above but
are not yet strict (about 60 missing annotations under `--strict`). Order of work, one module per change, each removing
a debt line: (1) annotate the provider table in `bootstrap.py` and drop its `arg-type` override, (2) `adapters.*`,
(3) `interfaces.*`. `ignore_errors` is never used. The analysis platform is pinned to `linux` because the process-group calls
in `adapters/providers/process.py` are POSIX-only branches that a Windows host would otherwise flag.

### Ruff debt inventory

The kernel is written in a compact one-line style and other lanes edit it in parallel, so `ruff format` is deliberately not run
over `src/`, `tests/` or `scripts/`. The formatting-class findings (`E401 E501 E701 E702 I001`) are ignored per path there. Real
findings are ignored per file and named in `[tool.ruff.lint.per-file-ignores]` (for example `B905`/`RUF007` in
`domain/impact.py`, and `S608` in `adapters/sqlite_store.py`, a false positive because the table name comes from a closed literal
tuple). `assert` in `src/` is not ignored: the only one (`application/verifier.py`) is a documented mypy narrowing.

### Complexity debt (legacy, pinned)

`domain/evidence.py::assess_receipt` 44, `interfaces/cli.py::main` 31, `application/verifier.py::verify_runtime` 23,
`domain/policy.py::check_policy` 21, `application/runtime.py::execute` 16, `application/compiler.py::compile_case` 15
(`quality/gates/complexity_baseline.json` is the source of truth). Other lanes may not increase these numbers; splitting any of
them is a kernel change that needs a regression test. The 25 functions (5 mutation, 20 okf) the okf and mutation lanes added over the budget were
refactored on the integration branch (2026-09-29), so they add no debt.

### Lane trees merged on 2026-09-29

The graph (weave), okf, mutation and prgif lanes were merged without ever passing these gates as a whole. Fixed at the root:
per-function complexity (refactors above), `deptry` (parso declared, numpy and scipy declared for the networkx PageRank oracle),
import-linter and the SDP metric (the formal adapters now read the evidence-kind registry only), the metrics lane restored from
its reviewed tip, and the ruff findings that had a safe or behaviour-preserving fix. What remains is named debt in
`[tool.ruff.lint.per-file-ignores]` with the reason per rule in the comment above it: tree-level idioms (`assert` in checks,
`print` in command-line reports, seeded `random.Random` fixtures, fixed-argv subprocess, lazy optional imports) and per-file
loop-shape style in reference code that other tests compare against. `deptry` excludes `docs/weave/research` (recorded probes,
not part of any gate) and lists the optional comparison engines (duckdb, rustworkx, ladybug, pyshacl, rdflib, clingo) as
lazy imports that report `NOT_RUN` when absent.

### Known audit findings

`nox -s audit` on 2026-09-28 (network available) reports advisories against the pins in `requirements-tested.txt`: `starlette==0.50.0`
(five PYSEC advisories, fixed in 1.0.1 to 1.3.1), `anyio==4.13.0` (two CVEs, fixed in 4.14.2), `click==8.1.8` (fixed in 8.3.3),
`pytest==9.0.2` (fixed in 9.0.3) and `setuptools==82.0.1` (fixed in 83.0.0). This lane does not change dependency pins: they define the
measured tested set and the owner-stamped release, so a bump is an owner decision with a re-measurement. The gate stays honest and red
in the release tier until then. Whether a given advisory is reachable from a local single-owner tool is a separate assessment that
this gate does not make.

## Hooks and agent guardrails (noslop)

`npx -y @45ck/noslop init` generated the starting files, which were adapted (ADR-0036): `noslop check` hard-codes black,
`ruff select=ALL` and `typos`, and its installer overwrites `pyproject.toml` and `AGENTS.md`, so those outputs were discarded.

| File | Job |
|---|---|
| `.githooks/pre-commit` | `nox -t fast` |
| `.githooks/pre-push` | `nox -t full` |
| `.githooks/commit-msg` | Conventional Commits subject; rejects `[skip ci]`-style bypass text; allows git-generated merge and revert subjects |
| `.githooks/run-nox` | Finds `.venv/Scripts/python.exe` or `.venv/bin/python` (Git Bash on Windows and POSIX), sets TMP/TEMP inside the checkout, probes for nox, pytest-cov, ruff, mypy, import-linter, xenon, radon and deptry and prints the `.[dev,lint]` instruction if any is missing |
| `.claude/settings.json`, `.claude/hooks/pre-tool-use.sh` | **Active for every agent automatically** (not opt-in). Deny force-pushes and the long no-verify flag on `git commit`/`git push`, and Edit/Write of hooks and agent settings. The hook is a tripwire inside a single `git ... commit\|push` command segment: the long flag, `git commit -n` (and clusters such as `-nm`), `core.hooksPath` overrides, `HUSKY=`/`SKIP=` variables and `[skip ci]`. Text that merely mentions a flag (a PR comment, a quoted commit message) and ordinary `--force` operations (worktree removal, pip) are allowed; the hook works without `jq` |
| `.github/workflows/quality.yml` | `nox -t fast` on pull requests and pushes to `main`; `nox -t full` on manual dispatch only; no schedule (ADR-0228) |
| `.github/workflows/archive-branches.yml` | Manual dispatch: tags each listed branch `archive/<branch>`, then deletes it (refuses `main`, `pr-media` and branches with an open PR; issue #56) |
| `.github/workflows/guardrails.yml` | On pull requests touching hooks or agent settings: requires the `noslop-approved` label |

### Toolchain with uv (Windows reference PC)

The sessions use `python=False`, so nox never creates its own virtualenv and the `-db uv` backend flag has nothing to
switch: the environment is the one the sessions run in. Build that environment with uv once per worktree, keeping uv's cache
off the slow system drive, and run nox through it:

```sh
export UV_CACHE_DIR=C:/Dev/.uv-cache TMP="$PWD/.tmp" TEMP="$PWD/.tmp"   # Git Bash; .tmp is gitignored
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -e ".[dev,lint,testing,mutation,metrics,hci,agents,providers,docs,visual,demos,graph,okf,graph-formal,smt]"
source .venv/Scripts/activate            # or .venv/bin/activate on POSIX
nox -l                                   # lists every session
nox -t fast
```

`dev` and `lint` run the fast tier, but its `tests` session then fails on the skip ledger (below) for every test that needs a missing extra; set `EIJA_ALLOW_NOT_RUN=1` to accept that gap knowingly, or install the extras. The other extras are the capability lanes' tools (`smt` Z3, `graph-formal`
clingo, `okf` PyYAML, `hci`/`visual`/`demos` Playwright driving the installed Chrome, and so on); a session whose optional
tool is absent reports `NOT_RUN`, never PASS. `.githooks/run-nox` finds `.venv` on its own, so the hooks need no activation.

A test that needs an extra skips without it, and pytest exits 0, so every pytest run ends with a **NOT_RUN for a missing
extra** list (`tests/extras_guard.py`). With `EIJA_REQUIRE_EXTRAS=1` such a skip fails the run. Use it for a run that is
merge evidence: `pip install -e '.[dev,lint,testing,metrics,hci,visual,agents,providers,source-analysis,demos,xuml,graph,graph-formal,okf,interop-api,smt,mutation]'`
(the hosted jobs' list), then `EIJA_REQUIRE_EXTRAS=1 nox -t fast`. The guard knows a missing extra by its reason text; the
skip ledger the `tests` session checks (`quality/tools/skip_ledger.json`) catches every other new skip as well, such as
the setuptools build-hook tests and the pydot check that no gate environment ran before 2026-11-14. Two z3-only tests were red on `main` for a day because local runs skipped them
([integration review](inspections/2026-11-14-integration-review.md), I1). Opt-in tests (`EIJA_BROWSER_TESTS`, Docker,
Node) are not counted.

**Two different activation models.** The git hooks in `.githooks/` do nothing until `core.hooksPath` is set (below). The Claude
Code files in `.claude/` are different: Claude Code loads `.claude/settings.json` automatically, so the deny rules and the
PreToolUse hook are **live in every clone and worktree as soon as this branch merges**, with no enable step. They are a
best-effort tripwire, not a security control: text matching cannot stop an agent that can run arbitrary shell (aliases, scripts,
redirect writes, `git -c` variants not yet listed). The real control is review of any diff that touches `.githooks/` or
`.claude/`, which the manual `guardrails` workflow and a human reviewer apply.

### Enabling the hooks (one line, per clone)

```sh
git config core.hooksPath .githooks && npx -y @45ck/noslop doctor
```

`core.hooksPath` is repository configuration shared by every worktree, so the quality branch does not run it. Once enabled,
every commit and push in every worktree that contains `.githooks/` needs the lint extra:
`.venv/Scripts/python -m pip install -e ".[dev,lint]"`. Without it the hook fails with that instruction instead of silently
passing. The pre-commit hook checks the working tree, not the index. Before enabling, `noslop doctor` passes 5 of 6 checks and
fails exactly one (`core.hooksPath` not set): report that as PARTIAL (expected), not PASS. The hooks were exercised on Windows
Git Bash only; POSIX behaviour is by construction, not measured.

### Parallel test runs (pytest-xdist)

The pytest-driven CPU-bound sessions (`tests`, `property`, `coverage`) run on 4 workers with
`--dist loadfile` (all tests of a file on one worker, so module fixtures and the stateful Hypothesis test with its post-run
assertion behave as they do serially). The switch is `quality/tools/parallel.py`:

* `EIJA_SERIAL=1` forces the serial run (use it to debug a failure); a missing `pytest-xdist` also gives the serial run, never an error.
* `EIJA_XDIST_WORKERS=N` changes the worker count (default 4; the PC has 12 logical cores but shares 16 GB RAM with other sessions).
* Deliberately serial: `okf_tools` (measured: 92 s serial, 88 to 116 s with `-n 4`, its subprocess-heavy tests sit in one file), the heavy formal sessions (Z3, TLC, Bend, Chrome: RAM-bound), `metrics` (its slow and timing tests assert on
  wall-clock, which parallel load would disturb; 5 tests, 16 s), `providers_contract` and `demos_registry` (measured: no gain
  with `-n 4`, one file dominates and `loadfile` keeps it on one worker), and `hci_docs` (not pytest).
* xdist-safe by inspection and by measurement: tests use `tmp_path` or unique `mkdtemp` scratch dirs, HTTP tests use Starlette
  `TestClient` (no sockets, no fixed ports), and the full suite ran green at `-n 4` and `-n 8` with the same counts as serial.
* Coverage: pytest-cov combines the per-worker data itself; the floor is unchanged (78) and the measured total is identical.
* Hypothesis stays deterministic: `tests/conftest.py` loads a derandomized profile (`derandomize=True`, `database=None`) for every
  test that does not choose its own, `tests/property` keeps `ci` (derandomized) or `deep` (random, release only), and the
  property report is merged from the workers by the controller (`workeroutput`), not overwritten by whichever worker finished last.
* Negative control: `tests/tools/test_parallel_gate.py` plants a failing test in a nested project and requires the `-n 2` run to
  fail with exactly the counts of the serial run (3 passed, 1 failed).

**MEASUREMENT** (2026-09-29, reference PC, Windows 11, 12 logical cores; one run each, wall-clock, another agent session was
running on the same machine, so read these as a ratio, not as a benchmark; "serial" is the pre-change command or `EIJA_SERIAL=1`):

| Gate | Serial | `-n 4 --dist loadfile` | Result equality |
|------|--------|------------------------|-----------------|
| `nox -s tests` (pytest 1509 passed, 153 skipped, 1 xfailed) | 3 min 48 s (pytest 224 s) | 1 min 14 s (pytest 73 s); `-n 8`: pytest 57 s | same counts |
| `nox -s property` (91 passed, 6 xfailed) | 1 min 51 s | 36 s | `property.json` identical in profile, totals (9257 generated, 7809 valid examples), per-test example counts (77 tests) and stateful outcome histogram |
| `nox -s coverage` | 4 min 13 s | 1 min 34 s | same pass counts, total 93.88 % in both, floor 78 unchanged |
| `nox -t fast` (21 sessions) | 4 min 48 s | 2 min 28 s | all sessions green in both; 1518 passed, 153 skipped, 1 xfailed |

Where the remaining `nox -t fast` time goes (parallel run): `tests` about 1 min, `providers_contract` 27 s, `demos_registry` 16 s,
`graph_metamodel` 7 s, everything else under 5 s. A further speed-up needs the provider process-tree tests split across files.

### One run per test file in a tier

`tests` (fast) and `coverage` (full) run every file under `tests/` with the default marker selection. Lane sessions that also
ran some of those files themselves (`providers_contract`, `demos_registry`, `adr_index`, `vocabulary`, `agents` and the
`graph_*` sessions) ran them a second time in the same tier. They now call `run_lane_tests` (`quality/tools/suite.py`), which
skips the lane's own pytest run, with a log line, when `tests` or `coverage` is selected in the same nox invocation:

* Run alone (`nox -s vocabulary`), a lane session still runs its tests, so the lane loop is unchanged.
* Each lane's non-pytest check (the vocabulary scan, the ADR index, the demos registry, the psutil probe, the graph
  self-checks) still runs in every tier.
* Only plain path and `-k` selections under `tests/` qualify. Sessions that add `-m` (`hci`, the formal sessions), point at
  files outside `tests/` (`okf_tools`) or need an environment that changes outcomes keep calling pytest themselves.
* Extra pytest arguments (`nox -t fast -- tests/test_x.py`) narrow the suite session's collection too, so with any posargs the
  lane runs its own files.
* `EIJA_LANE_TESTS=always` restores the double run. If nox's internal manifest shape changes, the helper answers "not
  selected" and the lane runs its tests: an unknown state costs time, never coverage.
* Negative control: `tests/tools/test_lane_tests.py` plants a failing lane test and requires `nox -s lane` to fail on it.

## What these gates do not establish

Passing them shows that style, typing, layering, complexity and dependency hygiene are within budget. It says nothing about
whether the kernel's semantics are right; that is the job of the tests and of the formal and testing lanes. Coverage counts
executed lines, not verified behaviour, and `interfaces/cli.py` is 0 % covered because no test drives the CLI yet.

## Notes for lane authors

* **New modules need tests at or above the coverage floor.** Headroom is under one point (floor 78, measured 78.7); adding an under-tested module trips the gate. Add tests; do not lower the floor.
* **Moving a function** (for example `adapters/providers.py` into the `adapters/providers/` package) leaves a stale key in `complexity_baseline.json`, and `--update` will not add the moved entry. Rename the key by hand in the same change, and say so in the PR.
* **Optional extras are not dev groups** for deptry: only `dev` and `lint` are. A lane that imports its extra's package from `src/` or a tooling tree is fine; declare the distribution-to-module name in `[tool.deptry.package_module_name_map]` when they differ.
* **`typecheck_win32`** (full tier) re-runs mypy as `win32` so Windows-only branches are checked; the default `typecheck` runs as `linux`.
