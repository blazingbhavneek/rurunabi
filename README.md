# Rurunabi

Rurunabi is a Tauri desktop app for running backend-provided browser automations locally.

## Architecture

```text
Tauri React client
  -> Next.js CopilotKit runtime at /api/copilotkit
  -> Python backend agent at /turn
  -> frontend code_executor tool
  -> Tauri run_automation
  -> sidecar/runner.py
```

- The Python backend owns agent/tool routing and automation script templates.
- The Next.js runtime owns the CopilotKit HTTP endpoint and AG-UI event translation.
- The Tauri client owns the chat UI and local automation execution.
- Browser automation runs headful.

## Development

Add your OpenRouter key to `runtime/.env`, then run:

```bash
./dev.sh
```

That starts the backend agent, Vite frontend, Next.js CopilotKit runtime, and Tauri app.
# rurunabi
