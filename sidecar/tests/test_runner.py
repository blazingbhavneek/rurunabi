"""Tests for runner.py: the Python sandbox that exec()s automation scripts.

Tests the namespace injection contract and exact RunnerOutcome shape.
All tests use execute_payload() directly — no subprocess overhead.
"""
import sys
import os
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from runner import execute_payload, RunnerOutcome


class TestEmitResult:
    def test_emit_result_string_sets_ok_true(self):
        result = execute_payload({"script": "emit_result('hello')", "params": {}, "headless": True})
        assert result.ok is True

    def test_emit_result_string_value(self):
        result = execute_payload({"script": "emit_result('hello')", "params": {}, "headless": True})
        assert result.result == "hello"

    def test_emit_result_list(self):
        result = execute_payload({"script": "emit_result(['a', 'b'])", "params": {}, "headless": True})
        assert result.ok is True
        assert result.result == ["a", "b"]

    def test_emit_result_dict(self):
        result = execute_payload({"script": "emit_result({'key': 'val'})", "params": {}, "headless": True})
        assert result.ok is True
        assert result.result == {"key": "val"}

    def test_emit_result_number(self):
        result = execute_payload({"script": "emit_result(42)", "params": {}, "headless": True})
        assert result.ok is True
        assert result.result == 42


class TestNamespaceInjection:
    def test_params_dict_accessible(self):
        result = execute_payload({
            "script": "emit_result(params['key'])",
            "params": {"key": "injected"},
            "headless": True,
        })
        assert result.ok is True
        assert result.result == "injected"

    def test_headless_true_accessible(self):
        result = execute_payload({"script": "emit_result(headless)", "params": {}, "headless": True})
        assert result.ok is True
        assert result.result is True

    def test_headless_false_accessible(self):
        result = execute_payload({"script": "emit_result(headless)", "params": {}, "headless": False})
        assert result.ok is True
        assert result.result is False

    def test_browser_path_accessible_when_provided(self):
        result = execute_payload({
            "script": "emit_result(browser_path)",
            "params": {},
            "headless": True,
            "browser_path": "/usr/bin/chrome",
        })
        assert result.ok is True
        assert result.result == "/usr/bin/chrome"

    def test_browser_path_is_none_when_omitted(self):
        result = execute_payload({
            "script": "emit_result(browser_path is None)",
            "params": {},
            "headless": True,
        })
        assert result.ok is True
        assert result.result is True

    def test_search_google_is_callable(self):
        result = execute_payload({
            "script": "emit_result(callable(search_google))",
            "params": {},
            "headless": True,
        })
        assert result.ok is True
        assert result.result is True, (
            "search_google must be injected as a callable — "
            "scripts call it instead of setting up Playwright from scratch"
        )

    def test_emit_result_itself_is_callable_within_script(self):
        result = execute_payload({
            "script": "emit_result(callable(emit_result))",
            "params": {},
            "headless": True,
        })
        assert result.ok is True
        assert result.result is True

    def test_browserpath_camel_case_alias(self):
        # bridge.ts sends browserPath (camelCase) because Rust uses serde rename_all
        result = execute_payload({
            "script": "emit_result(browser_path)",
            "params": {},
            "headless": True,
            "browserPath": "/usr/bin/chrome",
        })
        assert result.ok is True
        assert result.result == "/usr/bin/chrome"


class TestErrorHandling:
    def test_script_exception_sets_ok_false(self):
        result = execute_payload({
            "script": "raise ValueError('intentional')",
            "params": {},
            "headless": True,
        })
        assert result.ok is False

    def test_script_exception_error_contains_message(self):
        result = execute_payload({
            "script": "raise ValueError('intentional error')",
            "params": {},
            "headless": True,
        })
        assert result.error is not None
        assert "intentional error" in result.error

    def test_missing_script_key_returns_ok_false(self):
        result = execute_payload({})
        assert result.ok is False
        assert result.error is not None

    def test_syntax_error_in_script_returns_ok_false(self):
        result = execute_payload({
            "script": "this is not valid python !!!",
            "params": {},
            "headless": True,
        })
        assert result.ok is False
        assert result.error is not None

    def test_no_emit_result_call_is_defined_not_a_crash(self):
        # Script runs but never calls emit_result — must not crash, behavior must be documented
        result = execute_payload({"script": "x = 1 + 1", "params": {}, "headless": True})
        assert isinstance(result, RunnerOutcome)
        if result.ok:
            assert result.result is None
        else:
            assert result.error is not None or result.result is None


class TestOutputContractShape:
    def test_outcome_has_ok_field(self):
        r = execute_payload({"script": "emit_result(1)", "params": {}, "headless": True})
        assert hasattr(r, "ok")

    def test_outcome_has_result_field(self):
        r = execute_payload({"script": "emit_result(1)", "params": {}, "headless": True})
        assert hasattr(r, "result")

    def test_outcome_has_error_field(self):
        r = execute_payload({"script": "emit_result(1)", "params": {}, "headless": True})
        assert hasattr(r, "error")

    def test_outcome_has_execution_time_field(self):
        r = execute_payload({"script": "emit_result(1)", "params": {}, "headless": True})
        has_time = hasattr(r, "execution_time_ms") or hasattr(r, "executionTimeMs")
        assert has_time, (
            "Execution time must be reported — LLM can use it to describe how long the automation took"
        )

    def test_execution_time_is_non_negative(self):
        r = execute_payload({"script": "emit_result(1)", "params": {}, "headless": True})
        t = getattr(r, "execution_time_ms", None) or getattr(r, "executionTimeMs", None)
        assert t >= 0
