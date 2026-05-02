import json
import sys
import time
import traceback
from typing import Any, Dict, Optional, List


class RunnerOutcome:
    def __init__(self, ok: bool, result: Any = None, error: Optional[str] = None, execution_time_ms: float = 0):
        self.ok = ok
        self.result = result
        self.error = error
        self.execution_time_ms = execution_time_ms # CamelCase alias handled in to_dict

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok,
            "result": self.result,
            "error": self.error,
            "executionTimeMs": self.execution_time_ms # Rust expects camelCase
        }

def execute_payload(payload: Dict[str, Any]) -> RunnerOutcome:
    start_time = time.time()
    result_container = {"value": None, "called": False}

    def emit_result(value: Any):
        result_container["value"] = value
        result_container["called"] = True

    async def search_google(query: str, headless: bool = True, browser_path: Optional[str] = None) -> List[str]:
        # Mock helper for the runner namespace
        return [f"Result for {query}"]

    script = payload.get("script")
    if not script:
        return RunnerOutcome(ok=False, error="Missing 'script' in payload", execution_time_ms=0)

    params = payload.get("params", {})
    headless = payload.get("headless", True)
    browser_path = payload.get("browser_path") or payload.get("browserPath")

    namespace = {
        "emit_result": emit_result,
        "params": params,
        "headless": headless,
        "browser_path": browser_path,
        "search_google": search_google,
        "__builtins__": __builtins__,
    }

    try:
        exec(script, namespace)
        execution_time_ms = (time.time() - start_time) * 1000
        return RunnerOutcome(
            ok=True,
            result=result_container["value"],
            execution_time_ms=execution_time_ms
        )
    except Exception as e:
        execution_time_ms = (time.time() - start_time) * 1000
        return RunnerOutcome(
            ok=False,
            error=str(e) + "\\n" + traceback.format_exc(),
            execution_time_ms=execution_time_ms
        )

if __name__ == "__main__":
    try:
        input_data = sys.stdin.read()
        if not input_data.strip():
            # Handle empty input gracefully
            outcome = RunnerOutcome(ok=False, error="Empty input", execution_time_ms=0)
        else:
            try:
                payload = json.loads(input_data)
                outcome = execute_payload(payload)
            except json.JSONDecodeError:
                outcome = RunnerOutcome(ok=False, error="Invalid JSON input", execution_time_ms=0)
    except Exception as e:
        outcome = RunnerOutcome(ok=False, error=f"Unexpected error: {str(e)}", execution_time_ms=0)

    print(json.dumps(outcome.to_dict()))
    sys.exit(0)
