"""Tests for the proxy tool mechanism.

When the LLM calls google_search, the proxy rewrites it to a code_executor
frontend tool call. This file tests that rewrite is correct.
"""
import pytest
from backend.tools.google_search import proxy_google_search, PROXY_TOOLS
from backend.models import ProxyToolInvocation, ExecutionSettings


@pytest.fixture
def settings():
    return ExecutionSettings(headless=True)


class TestProxyGoogleSearch:
    def test_returns_proxy_tool_invocation(self, settings):
        result = proxy_google_search("cats", settings)
        assert isinstance(result, ProxyToolInvocation)

    def test_source_tool_is_google_search(self, settings):
        result = proxy_google_search("cats", settings)
        assert result.source_tool == "google_search"

    def test_tool_call_name_is_code_executor_not_google_search(self, settings):
        tc = proxy_google_search("cats", settings).to_tool_call()
        assert tc["name"] == "code_executor", (
            "Proxy must rewrite to code_executor — frontend only registers that name"
        )
        assert tc["name"] != "google_search"

    def test_query_injected_into_params(self, settings):
        tc = proxy_google_search("tauri framework", settings).to_tool_call()
        assert tc["args"]["params"]["query"] == "tauri framework"

    def test_script_is_nonempty_string(self, settings):
        tc = proxy_google_search("cats", settings).to_tool_call()
        assert isinstance(tc["args"]["script"], str)
        assert len(tc["args"]["script"].strip()) > 0

    def test_script_contains_emit_result(self, settings):
        tc = proxy_google_search("cats", settings).to_tool_call()
        assert "emit_result(" in tc["args"]["script"], (
            "Script must call emit_result() — runner.py injects this into exec() namespace"
        )

    def test_headless_true_from_settings(self):
        tc = proxy_google_search("x", ExecutionSettings(headless=True)).to_tool_call()
        assert tc["args"]["headless"] is True

    def test_headless_false_from_settings(self):
        tc = proxy_google_search("x", ExecutionSettings(headless=False)).to_tool_call()
        assert tc["args"]["headless"] is False

    def test_script_is_same_regardless_of_query(self, settings):
        # Query goes in params, NOT embedded into the script
        script1 = proxy_google_search("cats", settings).to_tool_call()["args"]["script"]
        script2 = proxy_google_search("dogs", settings).to_tool_call()["args"]["script"]
        assert script1 == script2, (
            "Script is hardcoded — different queries must produce identical scripts, "
            "only params differ"
        )

    def test_different_queries_produce_different_params(self, settings):
        p1 = proxy_google_search("cats", settings).to_tool_call()["args"]["params"]
        p2 = proxy_google_search("dogs", settings).to_tool_call()["args"]["params"]
        assert p1["query"] != p2["query"]


class TestProxyToolsRegistry:
    def test_google_search_key_exists(self):
        assert "google_search" in PROXY_TOOLS

    def test_registry_value_is_callable(self):
        assert callable(PROXY_TOOLS["google_search"])

    def test_calling_via_registry_returns_proxy_tool_invocation(self):
        settings = ExecutionSettings(headless=True)
        result = PROXY_TOOLS["google_search"]("cats", settings)
        assert isinstance(result, ProxyToolInvocation)
