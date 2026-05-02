"""Tests for agent routing: route_proxy_tool and build_demo_turn.

route_proxy_tool is the core of the proxy mechanism — it must rewrite any
proxy tool call into a code_executor AGUI event before it reaches the frontend.
"""
import pytest
from backend.agent import route_proxy_tool, build_demo_turn
from backend.models import ExecutionSettings, AgentTurn


@pytest.fixture
def settings():
    return ExecutionSettings(headless=True)


class TestRouteProxyTool:
    def test_returns_dict(self, settings):
        event = route_proxy_tool("google_search", {"query": "cats"}, settings)
        assert isinstance(event, dict)

    def test_event_type_is_tool_call(self, settings):
        event = route_proxy_tool("google_search", {"query": "cats"}, settings)
        assert event["type"] == "tool_call"

    def test_event_tool_call_name_is_code_executor(self, settings):
        event = route_proxy_tool("google_search", {"query": "cats"}, settings)
        assert event["tool_call"]["name"] == "code_executor", (
            "route_proxy_tool must rewrite to code_executor — "
            "if google_search leaks through, frontend has no handler for it"
        )

    def test_query_flows_through_to_params(self, settings):
        event = route_proxy_tool("google_search", {"query": "tauri"}, settings)
        assert event["tool_call"]["args"]["params"]["query"] == "tauri"

    def test_script_is_present_and_nonempty(self, settings):
        event = route_proxy_tool("google_search", {"query": "x"}, settings)
        assert "script" in event["tool_call"]["args"]
        assert len(event["tool_call"]["args"]["script"]) > 0

    def test_unknown_tool_raises(self, settings):
        with pytest.raises((KeyError, ValueError)):
            route_proxy_tool("nonexistent_tool", {}, settings)


class TestBuildDemoTurn:
    def test_search_google_phrase_produces_tool_call_turn(self, settings):
        turn = build_demo_turn("search google for cats", settings)
        assert isinstance(turn, AgentTurn)
        assert turn.kind == "tool_call"

    def test_tool_call_turn_data_has_code_executor_not_google_search(self, settings):
        turn = build_demo_turn("search google for cats", settings)
        assert turn.kind == "tool_call"
        assert turn.data["tool_call"]["name"] == "code_executor", (
            "turn data must contain code_executor tool call, not google_search"
        )

    def test_unrelated_message_produces_assistant_message_turn(self, settings):
        turn = build_demo_turn("hello there", settings)
        assert turn.kind == "assistant_message"

    def test_various_search_phrasings_produce_tool_call(self, settings):
        phrases = [
            "search google for tauri",
            "find tauri on google",
            "google tauri framework",
            "search for tauri",
        ]
        for phrase in phrases:
            turn = build_demo_turn(phrase, settings)
            assert turn.kind == "tool_call", (
                f"'{phrase}' must route to tool_call, not assistant_message"
            )

    def test_query_extracted_from_phrase(self, settings):
        turn = build_demo_turn("search google for tauri framework", settings)
        assert turn.kind == "tool_call"
        query = turn.data["tool_call"]["args"]["params"]["query"]
        assert "tauri" in query.lower()
