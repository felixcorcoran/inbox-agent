"""The agent's evals, replayed from recordings: no network, no quota (decisión 0013)."""

import pytest
from sqlalchemy import Engine

from evals import harness
from evals.recording import StaleRecording
from inbox_api.agent import prompt


def test_every_scenario_passes_on_the_recorded_answers(owner_engine: Engine) -> None:
    outcomes = harness.run(owner_engine, mode="replay")

    failed = {o.scenario.name: o.reasons for o in outcomes if not o.passed}
    assert failed == {}
    assert len(outcomes) == len(harness.SCENARIOS)


def test_changing_the_prompt_without_recording_again_is_caught(
    owner_engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(prompt, "RULES", prompt.RULES + "\nBe extra polite.\n")

    with pytest.raises(StaleRecording, match="record"):
        harness.run(owner_engine, mode="replay", only="price-of-a-cut")
