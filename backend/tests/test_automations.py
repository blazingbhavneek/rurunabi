"""Tests for hardcoded Playwright scripts in automations/.

Scripts are template strings that must work inside exec() with the namespace
runner.py injects: emit_result, search_google, params, headless, browser_path.
"""
import pytest
from backend.automations.google_search import load_automation_script, render_google_search_script


class TestLoadAutomationScript:
    def test_returns_nonempty_string(self):
        script = load_automation_script("google_search")
        assert isinstance(script, str)
        assert len(script.strip()) > 0

    def test_unknown_name_raises_key_error(self):
        with pytest.raises(KeyError):
            load_automation_script("nonexistent_automation")

    def test_script_calls_emit_result(self):
        script = load_automation_script("google_search")
        assert "emit_result(" in script, (
            "Script must call emit_result() — that is the only way results reach the LLM. "
            "runner.py injects this function into the exec() namespace."
        )

    def test_script_reads_query_from_params(self):
        script = load_automation_script("google_search")
        uses_params = (
            'params["query"]' in script
            or "params['query']" in script
            or "params.get(" in script
        )
        assert uses_params, (
            "Script must read query from params dict — that is how the LLM's query is passed in"
        )

    def test_script_does_browser_automation(self):
        script = load_automation_script("google_search")
        uses_browser = (
            "browser_path" in script
            or "search_google(" in script
            or "playwright" in script.lower()
            or "chromium" in script.lower()
        )
        assert uses_browser, (
            "Script must perform browser automation — either call search_google() or use Playwright directly"
        )

    def test_script_does_not_hardcode_the_query_string(self):
        script = load_automation_script("google_search")
        # Query must come from params, not be hardcoded
        assert '"cats"' not in script
        assert "'cats'" not in script

    def test_script_is_valid_python_syntax(self):
        import ast
        script = load_automation_script("google_search")
        try:
            ast.parse(script)
        except SyntaxError as e:
            pytest.fail(f"Automation script has syntax error: {e}")


class TestRenderGoogleSearchScript:
    def test_returns_nonempty_string(self):
        script = render_google_search_script()
        assert isinstance(script, str)
        assert len(script.strip()) > 0

    def test_consistent_with_load_automation_script(self):
        # Both functions must return the same script
        assert load_automation_script("google_search") == render_google_search_script()
