"""Split the full tier across parallel CI jobs (ADR-0228, amendment of 7 December 2026).

`nox -t full` runs about 45 sessions one after another: 41 minutes on an 8 vCPU Ubicloud runner on 1 December 2026
(run 46614241616), with most cores idle, because each heavy session is serial by design (noxfile.py). Split across
four 4 vCPU runners, the same sessions finish in about a quarter of the wall time for less money.

The plan is computed from the live session list (`nox -t full --list --json`), never kept by hand in YAML, so a new
full-tier session lands in some shard without anyone editing the workflow. Sessions are packed longest first onto
the least-loaded shard (LPT) by the durations measured in that run; an unknown session counts as DEFAULT_SECONDS.
Inside a shard, sessions keep nox's registration order.

`metrics` is left out of every shard: it aggregates the reports the other lanes write (LANE-01), so the workflow
runs it in a final job over the merged reports/ of all shards.

    python -m quality.tools.ci_shards --shards 4 --index 1   # session names of shard 1, space-separated
    python -m quality.tools.ci_shards --shards 4 --plan      # every shard with its estimated seconds
"""

# ruff: noqa: T201
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Seconds per session in the serial full tier of run 46614241616 (main d16df95, 1 December 2026, 8 vCPU Ubicloud).
# Lane sessions whose tests the suite session covers show about 0 s there; quality/tools/suite.py keeps that true
# across shards (EIJA_SUITE_ELSEWHERE).
MEASURED_SECONDS = {
    "okf_tools": 433,
    "formal_tla": 373,
    "formal_smt": 363,
    "coverage": 310,
    "conformance_divergence": 304,
    "property": 125,
    "mutation_quick": 120,
    "hci": 88,
    "appgen": 66,
    "graph_formal_full": 65,
    "bmc": 30,
    "interop_plantuml": 15,
    "okf": 11,
    "typecheck_win32": 9,
    "typecheck": 6,
    "demos_dry": 6,
    "scxml_differential": 6,
    "playide_activation": 5,
}
DEFAULT_SECONDS = 5
AGGREGATORS = ("metrics",)


def full_sessions() -> list[str]:
    """Names of the full-tier sessions in nox's registration order."""
    out = subprocess.run(
        [sys.executable, "-m", "nox", "-t", "full", "--list", "--json"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout
    return [entry["session"] for entry in json.loads(out)]


def plan(sessions: list[str], shards: int) -> list[list[str]]:
    """Partition `sessions` (minus the aggregators) into `shards` lists, longest first onto the lightest shard."""
    if shards < 1:
        raise ValueError("shards must be at least 1")
    order = {name: i for i, name in enumerate(sessions)}
    work = [name for name in sessions if name not in AGGREGATORS]
    loads = [0] * shards
    members: list[list[str]] = [[] for _ in range(shards)]
    for name in sorted(work, key=lambda n: (-MEASURED_SECONDS.get(n, DEFAULT_SECONDS), order[n])):
        target = min(range(shards), key=lambda i: (loads[i], i))
        loads[target] += MEASURED_SECONDS.get(name, DEFAULT_SECONDS)
        members[target].append(name)
    return [sorted(group, key=order.__getitem__) for group in members]


def estimate(group: list[str]) -> int:
    return sum(MEASURED_SECONDS.get(name, DEFAULT_SECONDS) for name in group)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--shards", type=int, required=True)
    parser.add_argument("--index", type=int, help="1-based shard to print")
    parser.add_argument("--plan", action="store_true", help="print every shard with its estimated seconds")
    args = parser.parse_args(argv)
    groups = plan(full_sessions(), args.shards)
    if args.plan:
        for i, group in enumerate(groups, 1):
            print(f"shard {i}: ~{estimate(group)} s: {' '.join(group)}")
        return 0
    if args.index is None or not 1 <= args.index <= args.shards:
        parser.error("--index must be between 1 and --shards")
    group = groups[args.index - 1]
    if not group:
        print(f"shard {args.index} of {args.shards} is empty", file=sys.stderr)
        return 1
    print(" ".join(group))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
