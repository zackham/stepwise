"""Exercise the review example without a running device or the optional SDK."""

import json
import runpy
import subprocess
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

import pytest
from stepwise.yaml_loader import load_workflow_yaml

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "hexagon"
COMMAND = EXAMPLE / "stepwise-hexagon"


def test_discovery_and_flow():
    assert (
        json.loads(subprocess.check_output([COMMAND, "--manifest"]))["name"]
        == "hexagon"
    )
    assert not load_workflow_yaml(EXAMPLE / "FLOW.yaml").validate()


@pytest.fixture
def review(monkeypatch):
    monkeypatch.setenv("HEXAGON_RUNNER_ID", "office")
    monkeypatch.setenv("HEXAGON_WORKSPACE", "shop")
    monkeypatch.setenv("HEXAGON_TASK", "verify")
    client = Mock()
    client.list_runners.return_value = {
        "runners": [
            {
                "id": "office",
                "workspace_ref": "shop",
                "status": "online",
                "tasks": [{"id": "verify", "mode": "git", "delivery": True}],
            }
        ]
    }
    client.track.return_value.id = "run"
    return runpy.run_path(str(COMMAND))["start"], client


def test_resume_after_lost_dispatch_response(review):
    start, client = review
    key = str(uuid4())
    client.runner_actions.side_effect = [
        {"actions": []},
        {"actions": [{"action_id": "review", "runner_id": "office", "task": "verify"}]},
    ]
    client.dispatch_action.side_effect = TimeoutError
    with pytest.raises(TimeoutError):
        start(client, key)
    assert start(client, key) == {"run_id": "run"}
    client.track.assert_called_with("stepwise", key, workspace="shop")
    client.dispatch_action.assert_called_once_with(
        "run", runner_id="office", task="verify", action_id="review"
    )


def test_refuse_different_task(review):
    start, client = review
    client.runner_actions.return_value = {
        "actions": [{"action_id": "review", "runner_id": "office", "task": "other"}]
    }
    with pytest.raises(SystemExit):
        start(client, str(uuid4()))
    client.dispatch_action.assert_not_called()


def test_regular_task_cannot_wait_for_delivery(review):
    start, client = review
    client.list_runners.return_value["runners"][0]["tasks"][0]["delivery"] = False
    with pytest.raises(SystemExit):
        start(client, str(uuid4()))
    client.track.assert_not_called()


@pytest.mark.parametrize("state", ["running", "completed", "failed", "cancelled"])
def test_only_successful_reviews_can_continue(state, monkeypatch, tmp_path):
    commands = runpy.run_path(str(COMMAND))
    client = Mock()
    client.external_run.return_value = {"state": state, "patch": "private"}
    result = commands["check"](client, "run")
    if state == "running":
        assert result is None
        return
    assert result == {"run_id": "run", "state": state}
    inputs = tmp_path / "inputs.json"
    inputs.write_text(json.dumps(result))
    monkeypatch.setenv("JOB_ENGINE_INPUTS", str(inputs))
    if state == "completed":
        assert commands["main"]("finish") == result
    else:
        with pytest.raises(SystemExit):
            commands["main"]("finish")
