from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from copilotkit import CopilotKitRemoteEndpoint, LangGraphAGUIAgent
from copilotkit.integrations.fastapi import add_fastapi_endpoint
from backend.agent import build_agent_turn, create_graph
from backend.models import AgentTurnRequest
from ag_ui_langgraph import LangGraphAgent

# Monkeypatch for LangGraphAgent if dict_repr is missing (bug in copilotkit 0.1.88)
if not hasattr(LangGraphAgent, "dict_repr"):
    def dict_repr(self):
        return {
            "name": self.name,
            "description": self.description,
            "type": "langgraph",
        }
    LangGraphAgent.dict_repr = dict_repr

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_graph = create_graph()

sdk = CopilotKitRemoteEndpoint(
    agents=[
        LangGraphAGUIAgent(
            name="default",
            description="Browser automation assistant that can search Google",
            graph=_graph,
        )
    ]
)

add_fastapi_endpoint(app, sdk, "/agent")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/turn")
async def turn(request: AgentTurnRequest):
    return build_agent_turn(request.messages, request.settings)


@app.get("/setup")
async def setup():
    return {
        "uv_available": True,
        "browser_path": "/usr/bin/google-chrome",
    }
