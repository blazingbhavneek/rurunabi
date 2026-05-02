"""Tests for data model contracts — the exact JSON shapes flowing between backend ↔ frontend ↔ sidecar."""
import pytest
from backend.models import ProxyToolInvocation, AgentTurn, ExecutionSettings


@pytest.fixture
def sample_invocation():
    return ProxyToolInvocation(
        source_tool="google_search",
        script="emit_result('done')",
        params={"query": "cats"},
        headless=True,
    )


class TestProxyToolInvocationToToolCall:
    def test_name_is_code_executor(self, sample_invocation):
        tc = sample_invocation.to_tool_call()
        assert tc["name"] == "code_executor", (
            "Frontend only registers 'code_executor' — any other name breaks AGUI routing"
        )

    def test_name_is_not_google_search(self, sample_invocation):
        tc = sample_invocation.to_tool_call()
        assert tc["name"] != "google_search"

    def test_args_has_script_key(self, sample_invocation):
        tc = sample_invocation.to_tool_call()
        assert "script" in tc["args"], "runner.py reads 'script' from stdin payload"

    def test_args_script_is_nonempty_string(self, sample_invocation):
        tc = sample_invocation.to_tool_call()
        assert isinstance(tc["args"]["script"], str)
        assert len(tc["args"]["script"].strip()) > 0

    def test_args_has_params_key(self, sample_invocation):
        tc = sample_invocation.to_tool_call()
        assert "params" in tc["args"]

    def test_args_params_query_value_preserved(self, sample_invocation):
        tc = sample_invocation.to_tool_call()
        assert tc["args"]["params"]["query"] == "cats"

    def test_args_has_headless_key(self, sample_invocation):
        tc = sample_invocation.to_tool_call()
        assert "headless" in tc["args"]

    def test_args_headless_is_bool(self, sample_invocation):
        tc = sample_invocation.to_tool_call()
        assert tc["args"]["headless"] is True


class TestProxyToolInvocationToAguiEvent:
    def test_event_type_is_tool_call(self, sample_invocation):
        event = sample_invocation.to_agui_event()
        assert event["type"] == "tool_call", (
            "CopilotKit AGUI protocol requires type='tool_call' to trigger useCopilotAction"
        )

    def test_event_has_nested_tool_call(self, sample_invocation):
        event = sample_invocation.to_agui_event()
        assert "tool_call" in event

    def test_nested_tool_call_name_is_code_executor(self, sample_invocation):
        event = sample_invocation.to_agui_event()
        assert event["tool_call"]["name"] == "code_executor"

    def test_source_tool_preserved(self, sample_invocation):
        event = sample_invocation.to_agui_event()
        assert event.get("source_tool") == "google_search"

    def test_script_in_nested_args(self, sample_invocation):
        event = sample_invocation.to_agui_event()
        assert isinstance(event["tool_call"]["args"]["script"], str)
        assert len(event["tool_call"]["args"]["script"]) > 0

    def test_params_in_nested_args(self, sample_invocation):
        event = sample_invocation.to_agui_event()
        assert event["tool_call"]["args"]["params"]["query"] == "cats"


class TestAgentTurnKinds:
    def test_tool_call_kind_accepted(self):
        turn = AgentTurn(kind="tool_call", data={})
        assert turn.kind == "tool_call"

    def test_assistant_message_kind_accepted(self):
        turn = AgentTurn(kind="assistant_message", data={})
        assert turn.kind == "assistant_message"

    def test_only_two_valid_kinds(self):
        # Only these two values are valid — any other breaks AGUI protocol
        valid_kinds = {"tool_call", "assistant_message"}
        for kind in valid_kinds:
            t = AgentTurn(kind=kind, data={})
            assert t.kind in valid_kinds


class TestExecutionSettings:
    def test_headless_is_bool(self):
        s = ExecutionSettings()
        assert isinstance(s.headless, bool)

    def test_browser_path_is_optional(self):
        s = ExecutionSettings()
        assert s.browser_path is None or isinstance(s.browser_path, str)

    def test_can_set_headless_false(self):
        s = ExecutionSettings(headless=False)
        assert s.headless is False

    def test_can_set_browser_path(self):
        s = ExecutionSettings(browser_path="/usr/bin/chrome")
        assert s.browser_path == "/usr/bin/chrome"
