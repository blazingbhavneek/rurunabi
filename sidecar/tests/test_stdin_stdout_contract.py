"""Integration tests for runner.py as a subprocess.

This is the actual IPC contract Rust lib.rs uses:
  stdin  <- JSON payload
  stdout -> JSON result

If these tests fail, Tauri's run_automation command cannot communicate
with the sidecar.
"""
import json
import subprocess
import sys
import os
import pytest


RUNNER_PATH = os.path.join(os.path.dirname(__file__), "..", "runner.py")


def run_runner(payload: dict, timeout: int = 10) -> dict:
    proc = subprocess.run(
        [sys.executable, RUNNER_PATH],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    assert proc.returncode == 0, f"runner.py exited non-zero.\nstderr: {proc.stderr}"
    return json.loads(proc.stdout)


class TestOutputIsValidJson:
    def test_success_case_stdout_is_json(self):
        proc = subprocess.run(
            [sys.executable, RUNNER_PATH],
            input=json.dumps({"script": "emit_result('ok')", "params": {}, "headless": True}),
            capture_output=True,
            text=True,
            timeout=10,
        )
        assert proc.returncode == 0
        try:
            json.loads(proc.stdout)
        except json.JSONDecodeError:
            pytest.fail(f"runner.py stdout is not valid JSON: {repr(proc.stdout)}")

    def test_bad_json_input_still_outputs_valid_json(self):
        proc = subprocess.run(
            [sys.executable, RUNNER_PATH],
            input="this is not json at all",
            capture_output=True,
            text=True,
            timeout=10,
        )
        assert proc.returncode == 0, "runner.py must exit 0 even on bad input"
        try:
            output = json.loads(proc.stdout)
        except json.JSONDecodeError:
            pytest.fail(
                "runner.py must output valid JSON even when stdin is invalid JSON — "
                "Rust cannot handle non-JSON stdout"
            )
        assert output["ok"] is False


class TestSuccessContract:
    def test_ok_true_on_success(self):
        output = run_runner({"script": "emit_result('hello')", "params": {}, "headless": True})
        assert output["ok"] is True

    def test_result_value_returned(self):
        output = run_runner({"script": "emit_result([1, 2, 3])", "params": {}, "headless": True})
        assert output["result"] == [1, 2, 3]

    def test_output_has_execution_time_ms(self):
        output = run_runner({"script": "emit_result(1)", "params": {}, "headless": True})
        has_time = "execution_time_ms" in output or "executionTimeMs" in output
        assert has_time, "Rust reads execution time from stdout to log automation duration"


class TestErrorContract:
    def test_ok_false_on_exception(self):
        output = run_runner({
            "script": "raise RuntimeError('crash')",
            "params": {},
            "headless": True,
        })
        assert output["ok"] is False

    def test_error_message_in_output(self):
        output = run_runner({
            "script": "raise RuntimeError('specific message')",
            "params": {},
            "headless": True,
        })
        assert "specific message" in output.get("error", ""), (
            "Error message must be in output so LLM can report what went wrong"
        )


class TestParamsFlowThroughSubprocess:
    def test_params_accessible_in_subprocess(self):
        output = run_runner({
            "script": "emit_result(params['query'])",
            "params": {"query": "subprocess_test"},
            "headless": True,
        })
        assert output["ok"] is True
        assert output["result"] == "subprocess_test"
