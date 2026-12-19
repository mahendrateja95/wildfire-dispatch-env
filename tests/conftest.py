"""Shared fixtures: run the environment in-process, no HTTP server needed."""

import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from models import WildfireAction  # noqa: E402
from server.environment import WildfireDispatchEnvironment  # noqa: E402


@pytest.fixture
def env():
    return WildfireDispatchEnvironment()


@pytest.fixture
def act():
    """Build a WildfireAction from an action type and keyword parameters."""

    def _act(action_type, **parameters):
        return WildfireAction(action_type=action_type, parameters=parameters)

    return _act


def run_script(environment, task_id, actions):
    """Reset to `task_id`, play `actions` and return (rewards, last_observation)."""
    obs = environment.reset(task_id=task_id)
    rewards = []
    for item in actions:
        obs = environment.step(
            WildfireAction(action_type=item["action_type"], parameters=item["parameters"])
        )
        rewards.append(obs.reward or 0.0)
        if obs.done:
            break
    return rewards, obs
