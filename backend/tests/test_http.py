"""Tests for HTTP endpoints.

Architecture after migration:
  /agent  — CopilotKit AGUI protocol endpoint (Python SDK owns this)
             Next.js runtime calls it, not the frontend directly.
             Plain POST returns runtime info JSON (SDK info probe).
  /health — liveness check
  /setup  — setup status for frontend
"""
import pytest


@pytest.fixture
def client():
    try:
        from fastapi.testclient import TestClient
        from backend.main import app
        return TestClient(app)
    except ImportError:
        pytest.skip("FastAPI not available")


@pytest.fixture
def search_payload():
    return {
        "name": "default",
        "messages": [{"role": "user", "content": "search google for cats"}]
    }


class TestHealthEndpoint:
    def test_returns_200(self, client):
        assert client.get("/health").status_code == 200

    def test_returns_status_field(self, client):
        assert "status" in client.get("/health").json()


class TestSetupEndpoint:
    def test_returns_200(self, client):
        assert client.get("/setup").status_code == 200

    def test_response_has_uv_available_field(self, client):
        data = client.get("/setup").json()
        assert "uv_available" in data or "uvAvailable" in data, (
            "Frontend checks uvAvailable to decide if setup wizard is needed"
        )

    def test_response_has_browser_path_field(self, client):
        data = client.get("/setup").json()
        assert "browser_path" in data or "browserPath" in data


class TestAgentEndpoint:
    """
    /agent is the CopilotKit AGUI protocol endpoint served by the Python SDK.
    The Next.js runtime talks to it — not the frontend directly.
    A plain POST returns runtime info JSON (SDK info probe).
    The actual SSE streaming happens when Next.js runtime issues a proper AGUI run request.
    """

    def test_post_returns_200(self, client, search_payload):
        resp = client.post("/agent", json=search_payload)
        assert resp.status_code == 200

    def test_info_response_is_json(self, client, search_payload):
        resp = client.post("/agent", json=search_payload)
        assert "application/json" in resp.headers.get("content-type", ""), (
            "SDK info probe returns JSON — Next.js runtime reads this to discover agents"
        )

    def test_info_response_has_agents_list(self, client, search_payload):
        data = client.post("/agent", json=search_payload).json()
        assert "agents" in data, "Runtime info must list registered agents"

    def test_default_agent_registered(self, client, search_payload):
        agents = client.post("/agent", json=search_payload).json().get("agents", [])
        names = [a.get("name") for a in agents]
        assert "default" in names, (
            "Agent named 'default' must be registered — "
            "CopilotChat calls useAgent('default') on connect"
        )

    def test_default_agent_is_langgraph_type(self, client, search_payload):
        agents = client.post("/agent", json=search_payload).json().get("agents", [])
        default = next((a for a in agents if a.get("name") == "default"), None)
        assert default is not None
        assert "langgraph" in default.get("type", "").lower(), (
            "Agent type must be langgraph — that is what CopilotKit routes to LangGraph"
        )

    def test_info_response_has_sdk_version(self, client, search_payload):
        data = client.post("/agent", json=search_payload).json()
        assert "sdkVersion" in data

    def test_no_copilotkit_route(self, client):
        resp = client.post("/copilotkit", json={"messages": []})
        assert resp.status_code == 404, (
            "/copilotkit must not exist — Next.js runtime owns that path now"
        )


class TestTurnEndpoint:
    def test_search_turn_returns_code_executor_tool_call(self, client):
        resp = client.post("/turn", json={
            "messages": [{"role": "user", "content": "search google for cats"}],
            "settings": {"headless": True},
        })

        assert resp.status_code == 200
        data = resp.json()
        assert data["kind"] == "tool_call"
        assert data["data"]["tool_call"]["name"] == "code_executor"
        assert data["data"]["tool_call"]["args"]["params"]["query"] == "cats"

    def test_plain_turn_returns_assistant_message(self, client):
        resp = client.post("/turn", json={
            "messages": [{"role": "user", "content": "hello"}],
        })

        assert resp.status_code == 200
        data = resp.json()
        assert data["kind"] == "assistant_message"
        assert "content" in data["data"]
