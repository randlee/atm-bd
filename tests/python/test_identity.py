"""The Rust same_agent contract follows the approved name-and-team table."""

import pytest
from atm_bd_types import same_agent


@pytest.mark.parametrize(
    ("assignee", "agent", "agent_team", "expected"),
    [
        ("comp", "comp", "sc-compose", True),
        ("comp@sc-compose", "comp", "sc-compose", True),
        ("comp@hermes", "comp@hermes", "sc-compose", True),
        ("comp", "comp@hermes", "sc-compose", False),
        ("comp@sc-compose", "comp@hermes", "sc-compose", False),
        ("comp@hermes", "comp@sc-compose", "sc-compose", False),
        ("comp", "other", "sc-compose", False),
        (None, "comp@sc-compose", "sc-compose", False),
    ],
)
def test_same_agent(assignee, agent, agent_team, expected):
    assert same_agent(assignee, agent, agent_team, "sc-compose") is expected
