"""Claude Code remains a small, tool-free adapter with honest metadata."""

import json
import subprocess

import pytest
from pydantic import BaseModel, ConfigDict

from epr import runner as runner_mod


class TinyOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    value: int


def test_claude_runner_command_and_reported_metadata(monkeypatch):
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append((cmd, kwargs))
        response = {
            "result": '{"value": 4}', "is_error": False,
            "usage": {"input_tokens": 11, "output_tokens": 3},
            "total_cost_usd": 0.02,
            "modelUsage": {"claude-test": {}},
        }
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(response), stderr="")

    monkeypatch.setattr(runner_mod.subprocess, "run", fake_run)
    result = runner_mod.ClaudeCodeRunner(max_turns=1).run(
        "check", "reviewer", "contract", {"input": "data"}, TinyOutput)

    cmd, kwargs = calls[0]
    assert cmd[:4] == ["claude", "-p", "--output-format", "json"]
    assert cmd[cmd.index("--max-turns") + 1] == "1"
    assert cmd[cmd.index("--tools") + 1] == ""
    assert "contract" in kwargs["input"] and "data" in kwargs["input"]
    assert result.output == {"value": 4}
    assert result.model == "claude-test"
    assert result.usage.input_tokens == 11
    assert result.usage.output_tokens == 3
    assert result.usage.cost_usd == pytest.approx(0.02)


def test_claude_runner_error_and_unknown_usage_are_honest(monkeypatch):
    responses = iter([
        {"result": '{"value": 5}', "is_error": False},
        {"result": "provider failed", "is_error": True},
    ])

    def fake_run(cmd, **kwargs):
        return subprocess.CompletedProcess(
            cmd, 0, stdout=json.dumps(next(responses)), stderr="")

    monkeypatch.setattr(runner_mod.subprocess, "run", fake_run)
    runner = runner_mod.ClaudeCodeRunner(model="fallback")
    result = runner.run("check", "reviewer", "contract", {}, TinyOutput)
    assert result.model == "fallback" and result.usage is None

    with pytest.raises(RuntimeError, match="claude CLI error"):
        runner.run("check", "reviewer", "contract", {}, TinyOutput)


def test_claude_model_attribution_ignores_cli_housekeeping_model():
    """The CLI reports every model it touched; publish the one that reviewed."""
    from epr.runner import _claude_model

    usage = {
        "claude-haiku-4-5-20251001": {"outputTokens": 27},
        "claude-opus-4-8": {"outputTokens": 6443},
    }
    assert _claude_model(usage, "claude-opus-4-8") == "claude-opus-4-8"
    # Without an explicit request, attribute to the model that did the work,
    # not whichever key the CLI happened to serialize first.
    assert _claude_model(usage, None) == "claude-opus-4-8"
    assert _claude_model({}, "claude-opus-4-8") == "claude-opus-4-8"
    assert _claude_model(None, None) is None
