"""The sharded hosted full tier runs every full-tier session exactly once (quality/tools/ci_shards.py)."""
from pathlib import Path

import pytest

from quality.tools import ci_shards

ROOT = Path(__file__).resolve().parents[2]
SHARDS = 4  # .github/workflows/quality.yml, job full, matrix shard


@pytest.fixture(scope="module")
def sessions() -> list[str]:
    return ci_shards.full_sessions()


def test_every_full_session_but_the_aggregator_lands_in_exactly_one_shard(sessions):
    groups = ci_shards.plan(sessions, SHARDS)
    flat = [name for group in groups for name in group]
    assert sorted(flat) == sorted(name for name in sessions if name not in ci_shards.AGGREGATORS)
    assert len(flat) == len(set(flat))
    assert all(groups), "an empty shard would pay for a runner that does nothing"


def test_metrics_runs_after_the_shards_and_not_inside_one(sessions):
    assert "metrics" in sessions
    assert all("metrics" not in group for group in ci_shards.plan(sessions, SHARDS))


def test_the_workflow_uses_the_shard_count_this_test_checks():
    workflow = (Path(__file__).resolve().parents[2] / ".github" / "workflows" / "quality.yml").read_text(encoding="utf-8")
    assert f"--shards {SHARDS}" in workflow
    assert f"shard: [{', '.join(str(i) for i in range(1, SHARDS + 1))}]" in workflow


def test_the_slowest_shard_stays_near_a_quarter_of_the_serial_tier(sessions):
    groups = ci_shards.plan(sessions, SHARDS)
    serial = sum(ci_shards.estimate(group) for group in groups)
    longest = max(ci_shards.estimate(group) for group in groups)
    assert longest <= max(serial / SHARDS * 1.15, *ci_shards.MEASURED_SECONDS.values())


def test_shards_keep_nox_registration_order_and_are_deterministic():
    names = ["a", "okf_tools", "b", "coverage", "metrics", "c"]
    first = ci_shards.plan(names, 2)
    assert first == ci_shards.plan(names, 2)
    for group in first:
        assert group == sorted(group, key=names.index)


def test_a_new_unknown_session_is_still_planned():
    groups = ci_shards.plan(["brand_new_gate", "okf_tools", "metrics"], 2)
    assert ["brand_new_gate"] in groups


def test_a_planted_plan_that_drops_a_session_is_caught(sessions, monkeypatch):
    real = ci_shards.plan

    def dropping(names, shards):
        groups = real(names, shards)
        groups[0] = groups[0][1:]  # planted defect: the first session of shard 1 never runs
        return groups

    monkeypatch.setattr(ci_shards, "plan", dropping)
    with pytest.raises(AssertionError):
        test_every_full_session_but_the_aggregator_lands_in_exactly_one_shard(sessions)


def test_every_shard_fetches_the_jars_the_serial_tier_had_before_coverage_ran():
    import yaml  # PyYAML arrives with the lint extra, as in tests/test_ci_budget.py  # noqa: PLC0415

    workflow = yaml.safe_load((ROOT / ".github" / "workflows" / "quality.yml").read_text(encoding="utf-8"))
    runs = [step.get("run", "") for step in workflow["jobs"]["full"]["steps"]]
    fetch = next(i for i, run in enumerate(runs) if "pinned_jars" in run)
    assert {"alloy", "plantuml", "sarif"} <= set(runs[fetch].split())
    assert fetch < next(i for i, run in enumerate(runs) if "nox -s" in run)
