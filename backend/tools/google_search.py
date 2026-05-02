from typing import Dict, Any, Callable
from backend.models import ProxyToolInvocation, ExecutionSettings
from backend.automations.google_search import load_automation_script

def proxy_google_search(query: str, settings: ExecutionSettings) -> ProxyToolInvocation:
    script = load_automation_script("google_search")
    return ProxyToolInvocation(
        source_tool="google_search",
        script=script,
        params={"query": query},
        headless=settings.headless
    )

PROXY_TOOLS: Dict[str, Callable] = {
    "google_search": proxy_google_search
}
