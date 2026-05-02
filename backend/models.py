from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field

class ExecutionSettings(BaseModel):
    headless: bool = False
    browser_path: Optional[str] = Field(None, alias="browserPath")

    model_config = {"populate_by_name": True}

class ProxyToolInvocation(BaseModel):
    source_tool: str
    script: str
    params: Dict[str, Any]
    headless: bool = False

    def to_tool_call(self) -> Dict[str, Any]:
        """Convert to the shape the frontend's code_executor expects."""
        return {
            "name": "code_executor",
            "args": {
                "script": self.script,
                "params": self.params,
                "headless": self.headless
            }
        }

    def to_agui_event(self) -> Dict[str, Any]:
        """Convert to a CopilotKit AGUI tool_call event."""
        return {
            "type": "tool_call",
            "source_tool": self.source_tool,
            "tool_call": self.to_tool_call()
        }

class AgentTurn(BaseModel):
    kind: str # "tool_call" or "assistant_message"
    data: Dict[str, Any]


class AgentTurnMessage(BaseModel):
    role: str
    content: Union[str, Dict[str, Any], List[Any], None] = ""


class AgentTurnRequest(BaseModel):
    messages: List[AgentTurnMessage]
    settings: ExecutionSettings = Field(default_factory=ExecutionSettings)
