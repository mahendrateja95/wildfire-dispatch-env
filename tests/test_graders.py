"""Graders must be total functions: any state in, a score in [0, 1] out."""

import pytest

from graders import GRADERS
from scenarios import ALL_SCENARIOS


def _empty_state(task_id):
    return {
        "task_id": task_id,
        "step_count": 1,
        "max_steps": 20,
        "fires": {}, "crews": {}, "aircraft": {}, "evac_zones": {},
        "evacuations_ordered": [], "communications_sent": [],
        "diagnostics_run": [], "dangerous_actions_taken": [],
        "priorities_reassessed": [], "crews_rotated": [],
        "firebreaks_created": [], "action_history": [],
        "mutual_aid_requested": False, "resolved": False, "penalties": 0.0,
        "budget_remaining": 500000, "budget_total": 500000,
    }


def test_every_scenario_has_a_grader():
    assert set(GRADERS) == set(ALL_SCENARIOS)


@pytest.mark.parametrize("task_id", sorted(GRADERS))
def test_grader_handles_an_empty_state(task_id):
    score = GRADERS[task_id](_empty_state(task_id))
    assert 0.0 <= score <= 1.0


@pytest.mark.parametrize("task_id", sorted(GRADERS))
def test_doing_nothing_scores_low(task_id):
    assert GRADERS[task_id](_empty_state(task_id)) < 0.3


@pytest.mark.parametrize("task_id", sorted(GRADERS))
def test_heavy_penalties_never_push_score_below_zero(task_id):
    state = _empty_state(task_id)
    state["penalties"] = 5.0
    state["dangerous_actions_taken"] = ["a", "b", "c", "d", "e"]
    assert 0.0 <= GRADERS[task_id](state) <= 1.0
