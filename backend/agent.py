import os
import re
import uuid
from typing import Annotated, TypedDict
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from backend.tools.google_search import PROXY_TOOLS
from backend.models import AgentTurnMessage, ExecutionSettings, AgentTurn


class AgentState(TypedDict):
    messages: Annotated[list, add_messages]


def extract_google_query(text: str) -> str:
    patterns = [
        r"search google for (.+)",
        r"search for (.+)",
        r"find (.+) on google",
        r"google (.+)",
    ]
    text_lower = text.lower()
    for pattern in patterns:
        m = re.search(pattern, text_lower)
        if m:
            return text[m.start(1):m.end(1)].strip()
    return text


def agent_node(state: AgentState) -> AgentState:
    messages = state["messages"]
    last = messages[-1] if messages else None
    if not isinstance(last, HumanMessage):
        return state

    user_text = str(last.content)
    user_lower = user_text.lower()

    if any(kw in user_lower for kw in ["search", "google", "find"]):
        query = extract_google_query(user_text)
        settings = ExecutionSettings(headless=False)
        invocation = PROXY_TOOLS["google_search"](query, settings)
        tc = invocation.to_tool_call()
        response = AIMessage(
            content="",
            tool_calls=[{
                "id": str(uuid.uuid4()),
                "name": tc["name"],
                "args": tc["args"],
                "type": "tool_call",
            }],
        )
    else:
        response = AIMessage(
            content="I\'m a browser automation assistant. I can search Google for you. Try: \'search Google for [topic]\'"
        )

    return {"messages": [response]}


def create_graph():
    builder = StateGraph(AgentState)
    builder.add_node("agent", agent_node)
    builder.set_entry_point("agent")
    builder.add_edge("agent", END)
    return builder.compile()


# ── kept for backward compat with tests ──────────────────────────────────────

def route_proxy_tool(name: str, arguments: dict, settings: ExecutionSettings) -> dict:
    if name not in PROXY_TOOLS:
        raise KeyError(f"Unknown proxy tool: {name}")
    invocation = PROXY_TOOLS[name](arguments.get("query", ""), settings)
    return invocation.to_agui_event()


def build_demo_turn(message: str, settings: ExecutionSettings) -> AgentTurn:
    msg_lower = message.lower()
    if any(kw in msg_lower for kw in ["search", "find", "google"]):
        query = extract_google_query(message)
        event = route_proxy_tool("google_search", {"query": query}, settings)
        return AgentTurn(kind="tool_call", data=event)
    return AgentTurn(
        kind="assistant_message",
        data={"content": f"I heard: '{message}'. Try 'search Google for [topic]'."},
    )


def message_text(message: AgentTurnMessage) -> str:
    if isinstance(message.content, str):
        return message.content
    if message.content is None:
        return ""
    return str(message.content)


def latest_user_text(messages: list[AgentTurnMessage]) -> str:
    for message in reversed(messages):
        if message.role == "user":
            return message_text(message).strip()
    return ""


def format_tool_result(content: str) -> str:
    return content.strip() or "Automation finished."


def backend_llm_enabled() -> bool:
    return os.getenv("BACKEND_USE_LLM", "").lower() in {"1", "true", "yes"}


def call_backend_llm(prompt: str) -> str | None:
    if not backend_llm_enabled() or not os.getenv("OPENROUTER_API_KEY"):
        return None

    try:
        from langchain_openai import ChatOpenAI
        from langchain_core.messages import HumanMessage as LCHumanMessage

        model = ChatOpenAI(
            model=os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini"),
            api_key=os.getenv("OPENROUTER_API_KEY"),
            base_url=os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
            default_headers={
                "HTTP-Referer": os.getenv("OPENROUTER_SITE_URL", "http://localhost:7432"),
                "X-Title": os.getenv("OPENROUTER_APP_NAME", "Rurunabi"),
            },
            temperature=0,
        )
        response = model.invoke([LCHumanMessage(content=prompt)])
        return str(response.content).strip()
    except Exception as exc:
        return f"Backend LLM call failed: {exc}"


def build_agent_turn(messages: list[AgentTurnMessage], settings: ExecutionSettings) -> AgentTurn:
    last = messages[-1] if messages else None
    if last and last.role == "tool":
        summary = call_backend_llm(
            "Summarize this browser automation result for the user. "
            "Be concise and practical.\n\n"
            f"{format_tool_result(message_text(last))}"
        )
        return AgentTurn(
            kind="assistant_message",
            data={"content": summary or format_tool_result(message_text(last))},
        )

    user_text = latest_user_text(messages)
    if not user_text:
        return AgentTurn(
            kind="assistant_message",
            data={"content": "Tell me what you want to do in the browser."},
        )

    search_turn = build_demo_turn(user_text, settings)
    if search_turn.kind == "tool_call":
        return search_turn

    response = call_backend_llm(
        "You are Rurunabi, a browser automation assistant. "
        "Answer the user naturally. If they ask for browser automation, tell them what you can do.\n\n"
        f"User: {user_text}"
    )
    if response:
        return AgentTurn(kind="assistant_message", data={"content": response})

    return search_turn
