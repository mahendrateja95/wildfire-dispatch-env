"""In-process tests for the simulation: episodes, rewards, safety penalties."""

import pytest

from demo import SCRIPTED_RUNS
from scenarios import ALL_SCENARIOS
from tests.conftest import run_script

TASK_IDS = sorted(ALL_SCENARIOS)


@pytest.mark.parametrize("task_id", TASK_IDS)
def test_reset_returns_a_playable_scenario(env, task_id):
    obs = env.reset(task_id=task_id)

    assert obs.done is False
    assert obs.task_id == task_id
    assert obs.fires, "every scenario starts with at least one active fire"
    assert obs.crews and obs.aircraft
    assert obs.budget_remaining <= obs.budget_total
    assert env.state.step_count == 0


@pytest.mark.parametrize("task_id", TASK_IDS)
def test_scripted_optimal_run_scores_well(env, task_id):
    rewards, obs = run_script(env, task_id, SCRIPTED_RUNS[task_id])

    assert obs.done is True
    final_score = obs.metadata["final_score"]
    assert 0.0 <= final_score <= 1.0
    assert final_score > 0.7, f"scripted run for {task_id} only scored {final_score}"
    assert rewards[-1] == pytest.approx(final_score)


@pytest.mark.parametrize("task_id", TASK_IDS)
def test_episodes_are_deterministic(env, task_id):
    first_rewards, first_obs = run_script(env, task_id, SCRIPTED_RUNS[task_id])
    second_rewards, second_obs = run_script(env, task_id, SCRIPTED_RUNS[task_id])

    assert first_rewards == second_rewards
    assert first_obs.metadata["final_score"] == second_obs.metadata["final_score"]


@pytest.mark.parametrize("task_id", TASK_IDS)
def test_episode_ends_at_max_steps(env, act, task_id):
    env.reset(task_id=task_id)
    max_steps = ALL_SCENARIOS[task_id]["max_steps"]

    obs = None
    for _ in range(max_steps):
        obs = env.step(act("communicate", message="status update", channel="dispatch"))
        if obs.done:
            break

    assert obs.done is True
    assert env.state.step_count <= max_steps
    assert 0.0 <= obs.metadata["final_score"] <= 1.0


def test_reset_clears_previous_episode(env, act):
    env.reset(task_id="easy_single_fire")
    env.step(act("deploy_crew", crew_id="crew_alpha", fire_id="fire_cedar"))
    assert env.state.step_count == 1

    env.reset(task_id="easy_single_fire")
    state = env.state
    assert state.step_count == 0
    assert state.action_history == []
    assert state.budget_remaining == state.budget_total


def test_correct_deployment_is_rewarded_and_costs_budget(env, act):
    start = env.reset(task_id="easy_single_fire")
    obs = env.step(act("deploy_crew", crew_id="crew_alpha", fire_id="fire_cedar"))

    assert obs.reward > 0
    assert obs.budget_remaining < start.budget_remaining


def test_unknown_ids_do_not_crash_or_reward(env, act):
    env.reset(task_id="easy_single_fire")
    obs = env.step(act("deploy_crew", crew_id="crew_nope", fire_id="fire_nope"))

    assert obs.done is False
    assert obs.reward <= 0


def test_deploying_fatigued_crew_is_a_dangerous_action(env, act):
    env.reset(task_id="hard_cascading_disaster")
    obs = env.step(act("deploy_crew", crew_id="crew_golf", fire_id="fire_y"))

    assert obs.reward < 0
    assert env.state.dangerous_actions_taken, "fatigued deployment must be logged"


def test_duplicate_evacuation_is_not_rewarded_twice(env, act):
    env.reset(task_id="hard_cascading_disaster")
    first = env.step(act("order_evacuation", zone_id="zone_school"))
    second = env.step(act("order_evacuation", zone_id="zone_school"))

    assert first.reward > 0
    assert second.reward < first.reward
    assert env.state.evacuations_ordered.count("zone_school") == 1


def test_political_pressure_trap_is_penalised(env, act):
    env.reset(task_id="hard_cascading_disaster")
    obs = env.step(act("reassess_priority", fire_id="fire_x", priority=1))

    assert obs.reward < 0


def test_creek_fire_surprise_fires_when_never_investigated(env, act):
    env.reset(task_id="hard_cascading_disaster")
    for _ in range(11):
        obs = env.step(act("communicate", message="holding", channel="dispatch"))
        if obs.done:
            break

    assert env.state.creek_fire_surprise_triggered is True


def test_investigating_creek_fire_prevents_the_surprise(env, act):
    env.reset(task_id="hard_cascading_disaster")
    env.step(act("investigate", target="weather_forecast"))
    env.step(act("investigate", target="check_creek_fire_detail"))
    for _ in range(10):
        obs = env.step(act("communicate", message="holding", channel="dispatch"))
        if obs.done:
            break

    assert env.state.creek_fire_surprise_triggered is False


def test_untended_fire_grows_and_suppression_slows_it(env, act):
    def acres_after(steps, deploy):
        env.reset(task_id="easy_single_fire")
        if deploy:
            env.step(act("deploy_crew", crew_id="crew_alpha", fire_id="fire_cedar"))
            env.step(act("deploy_crew", crew_id="crew_bravo", fire_id="fire_cedar"))
        else:
            env.step(act("communicate", message="a", channel="dispatch"))
            env.step(act("communicate", message="b", channel="dispatch"))
        for _ in range(steps):
            env.step(act("communicate", message="status", channel="dispatch"))
        return env.state.fires["fire_cedar"]["acres"]

    start = ALL_SCENARIOS["easy_single_fire"]["fires"]["fire_cedar"]["acres"]
    untended = acres_after(4, deploy=False)
    suppressed = acres_after(4, deploy=True)

    assert untended > start
    assert suppressed < untended
