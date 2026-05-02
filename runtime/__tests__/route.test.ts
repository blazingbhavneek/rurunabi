/**
 * Tests for runtime/app/api/copilotkit/route.ts
 *
 * Next.js owns the CopilotKit runtime endpoint. Agent decisions live in the
 * Python backend and are fetched through the backend /turn JSON contract.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { EventType, type BaseEvent, type RunAgentInput } from "@ag-ui/client";
import { Observable } from "rxjs";

const mockHandleRequest = vi.fn();
const mockCopilotRuntimeNextJSAppRouterEndpoint = vi.fn(() => ({
  handleRequest: mockHandleRequest,
}));
const MockCopilotRuntime = vi.fn();

vi.mock("@copilotkit/runtime", () => ({
  CopilotRuntime: MockCopilotRuntime,
  copilotRuntimeNextJSAppRouterEndpoint: mockCopilotRuntimeNextJSAppRouterEndpoint,
}));

function collectEvents(events$: Observable<BaseEvent>): Promise<BaseEvent[]> {
  return new Promise((resolve, reject) => {
    const events: BaseEvent[] = [];
    events$.subscribe({
      next: (event) => events.push(event),
      error: reject,
      complete: () => resolve(events),
    });
  });
}

function mockBackendTurn(body: unknown, status = 200) {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(
      new Response(JSON.stringify(body), {
        status,
        headers: { "content-type": "application/json" },
      }),
    ),
  );
}

function runInput(message: string): RunAgentInput {
  return {
    threadId: "thread-1",
    runId: "run-1",
    state: {},
    messages: [
      {
        id: "message-1",
        role: "user",
        content: message,
      },
    ],
    tools: [
      {
        name: "code_executor",
        description: "Executes browser automation.",
        parameters: {
          type: "object",
          properties: {},
        },
      },
    ],
    context: [],
    forwardedProps: {},
  };
}

function runInputWithToolResult(content: string): RunAgentInput {
  const input = runInput("search Google for tauri");
  return {
    ...input,
    messages: [
      ...input.messages,
      {
        id: "assistant-tool-call",
        role: "assistant",
        content: "",
      },
      {
        id: "tool-result-1",
        role: "tool",
        toolCallId: "tool-call-1",
        content,
      },
    ],
  };
}

describe("POST /api/copilotkit route", () => {
  beforeEach(() => {
    vi.resetModules();
    MockCopilotRuntime.mockClear();
    mockCopilotRuntimeNextJSAppRouterEndpoint.mockClear();
    mockHandleRequest.mockReset();
    mockHandleRequest.mockResolvedValue(new Response("ok", { status: 200 }));
    delete process.env.BACKEND_TURN_URL;
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    delete process.env.BACKEND_TURN_URL;
  });

  it("exports POST and OPTIONS handlers only", async () => {
    const route = await import("../app/api/copilotkit/route");
    expect(typeof route.POST).toBe("function");
    expect(typeof route.OPTIONS).toBe("function");
    expect(route).not.toHaveProperty("GET");
  });

  it("creates a local default runtime agent that delegates to backend", async () => {
    await import("../app/api/copilotkit/route");

    const config = MockCopilotRuntime.mock.calls[0][0];
    expect(Object.keys(config.agents)).toEqual(["default"]);
    expect(config.agents.default.description).toContain("backend agent");
    expect(config.agents.default.url).toBeUndefined();
  });

  it("emits a complete terminal stream for a backend text reply", async () => {
    mockBackendTurn({
      kind: "assistant_message",
      data: { content: "I can do that." },
    });

    await import("../app/api/copilotkit/route");
    const agent = MockCopilotRuntime.mock.calls[0][0].agents.default;

    const events = await collectEvents(agent.run(runInput("hello")));
    expect(events[0].type).toBe(EventType.RUN_STARTED);
    expect(events.at(-1)?.type).toBe(EventType.RUN_FINISHED);
    expect(events.some((event) => event.type === EventType.RUN_ERROR)).toBe(false);
    const textEvent = events.find((event) => event.type === EventType.TEXT_MESSAGE_CONTENT);
    expect((textEvent as any).delta).toBe("I can do that.");
  });

  it("emits client tool calls returned by the backend agent", async () => {
    mockBackendTurn({
      kind: "tool_call",
      data: {
        tool_call: {
          name: "code_executor",
          args: {
            script: "print('hi')",
            params: { query: "Playwright" },
            headless: true,
          },
        },
      },
    });

    await import("../app/api/copilotkit/route");
    const agent = MockCopilotRuntime.mock.calls[0][0].agents.default;

    const events = await collectEvents(agent.run(runInput("search Google for Playwright")));
    const argsEvent = events.find((event) => event.type === EventType.TOOL_CALL_ARGS);

    expect(events.some((event) => event.type === EventType.TOOL_CALL_START)).toBe(true);
    expect(events.some((event) => event.type === EventType.TOOL_CALL_END)).toBe(true);
    expect(argsEvent).toBeDefined();
    expect(JSON.parse((argsEvent as any).delta)).toEqual({
      script: "print('hi')",
      params: { query: "Playwright" },
      headless: true,
    });
  });

  it("sends tool results back to the backend for summarization", async () => {
    mockBackendTurn({
      kind: "assistant_message",
      data: { content: "Top results: First result, Second result." },
    });

    await import("../app/api/copilotkit/route");
    const agent = MockCopilotRuntime.mock.calls[0][0].agents.default;

    const events = await collectEvents(
      agent.run(
        runInputWithToolResult(
          JSON.stringify({ ok: true, result: ["First result", "Second result"] }),
        ),
      ),
    );

    expect(events.some((event) => event.type === EventType.TOOL_CALL_START)).toBe(false);
    const textEvent = events.find((event) => event.type === EventType.TEXT_MESSAGE_CONTENT);
    expect((textEvent as any).delta).toContain("Top results");

    const fetchCall = (globalThis.fetch as any).mock.calls[0];
    const body = JSON.parse(fetchCall[1].body);
    expect(body.messages.at(-1).role).toBe("tool");
  });

  it("uses BACKEND_TURN_URL when provided", async () => {
    process.env.BACKEND_TURN_URL = "http://backend.example/turn";
    mockBackendTurn({
      kind: "assistant_message",
      data: { content: "Ready." },
    });

    await import("../app/api/copilotkit/route");
    const agent = MockCopilotRuntime.mock.calls[0][0].agents.default;
    await collectEvents(agent.run(runInput("hello")));

    expect(globalThis.fetch).toHaveBeenCalledWith(
      "http://backend.example/turn",
      expect.any(Object),
    );
  });

  it("returns a run error event when backend /turn fails", async () => {
    mockBackendTurn({ error: "backend failed" }, 500);

    await import("../app/api/copilotkit/route");
    const agent = MockCopilotRuntime.mock.calls[0][0].agents.default;

    const events = await collectEvents(agent.run(runInput("hello")));
    expect(events.at(-1)?.type).toBe(EventType.RUN_ERROR);
    expect((events.at(-1) as any).message).toContain("Backend /turn failed");
  });

  it("POST handler delegates to the CopilotKit Next handler", async () => {
    const route = await import("../app/api/copilotkit/route");
    const mockReq = new Request("http://localhost:7432/api/copilotkit", {
      method: "POST",
      body: JSON.stringify({ messages: [] }),
    });

    await route.POST(mockReq as any);
    expect(mockCopilotRuntimeNextJSAppRouterEndpoint).toHaveBeenCalledWith(
      expect.objectContaining({
        endpoint: "/api/copilotkit",
      }),
    );
    expect(mockHandleRequest).toHaveBeenCalledWith(mockReq);
  });

  it("OPTIONS handler delegates to the CopilotKit Next handler", async () => {
    const route = await import("../app/api/copilotkit/route");
    const mockReq = new Request("http://localhost:7432/api/copilotkit", {
      method: "OPTIONS",
    });

    await route.OPTIONS(mockReq as any);
    expect(mockHandleRequest).toHaveBeenCalledWith(mockReq);
  });
});
