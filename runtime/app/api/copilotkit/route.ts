import {
  CopilotRuntime,
  copilotRuntimeNextJSAppRouterEndpoint,
} from "@copilotkit/runtime";
import {
  AbstractAgent,
  EventType,
  type AgentCapabilities,
  type BaseEvent,
  type Message,
  type RunAgentInput,
} from "@ag-ui/client";
import { randomUUID } from "node:crypto";
import { Observable } from "rxjs";

const DEFAULT_BACKEND_TURN_URL = "http://127.0.0.1:8000/turn";

type BackendTurn =
  | {
      kind: "assistant_message";
      data: { content?: string };
    }
  | {
      kind: "tool_call";
      data: {
        tool_call?: {
          name?: string;
          args?: unknown;
        };
      };
    };

function messageText(message: Message): string {
  if (typeof message.content === "string") {
    return message.content;
  }

  if (Array.isArray(message.content)) {
    return message.content
      .map((part) =>
        typeof part === "object" &&
        part !== null &&
        "type" in part &&
        part.type === "text" &&
        "text" in part
          ? String(part.text)
          : "",
      )
      .join("");
  }

  return "";
}

function extractErrorDetails(error: unknown): string {
  if (!error || typeof error !== "object") {
    return String(error);
  }

  const retryLastError = "lastError" in error ? (error as { lastError?: unknown }).lastError : undefined;
  if (retryLastError) {
    return extractErrorDetails(retryLastError);
  }

  const message = "message" in error ? (error as { message?: unknown }).message : undefined;
  const responseBody =
    "responseBody" in error ? (error as { responseBody?: unknown }).responseBody : undefined;
  const statusCode =
    "statusCode" in error ? (error as { statusCode?: unknown }).statusCode : undefined;

  const parts = [];
  if (typeof message === "string" && message.trim()) {
    parts.push(message.trim());
  }
  if (typeof statusCode === "number") {
    parts.push(`status ${statusCode}`);
  }
  if (typeof responseBody === "string" && responseBody.trim()) {
    parts.push(responseBody.trim());
  }

  if (parts.length > 0) {
    return parts.join(": ");
  }

  return JSON.stringify(error);
}

function backendTurnUrl(): string {
  return process.env.BACKEND_TURN_URL ?? DEFAULT_BACKEND_TURN_URL;
}

async function* textMessage(content: string): AsyncGenerator<BaseEvent> {
  const trimmed = content.trim();
  if (!trimmed) {
    return;
  }

  const messageId = randomUUID();
  yield {
    type: EventType.TEXT_MESSAGE_START,
    messageId,
    role: "assistant",
  };
  yield {
    type: EventType.TEXT_MESSAGE_CONTENT,
    messageId,
    delta: trimmed,
  };
  yield {
    type: EventType.TEXT_MESSAGE_END,
    messageId,
  };
}

async function* toolCallMessage(
  toolName: string,
  input: unknown,
): AsyncGenerator<BaseEvent> {
  const parentMessageId = randomUUID();
  const toolCallId = randomUUID();

  yield {
    type: EventType.TOOL_CALL_START,
    parentMessageId,
    toolCallId,
    toolCallName: toolName,
  };
  yield {
    type: EventType.TOOL_CALL_ARGS,
    toolCallId,
    delta: JSON.stringify(input),
  };
  yield {
    type: EventType.TOOL_CALL_END,
    toolCallId,
  };
}

async function requestBackendTurn(input: RunAgentInput): Promise<BackendTurn> {
  const response = await fetch(backendTurnUrl(), {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({
      messages: input.messages.map((message) => ({
        role: message.role,
        content: messageText(message),
      })),
      settings: { headless: false },
    }),
  });

  if (!response.ok) {
    throw new Error(`Backend /turn failed with ${response.status}: ${await response.text()}`);
  }

  return (await response.json()) as BackendTurn;
}

async function* runRurunabiAgent(input: RunAgentInput): AsyncGenerator<BaseEvent> {
  const turn = await requestBackendTurn(input);

  if (turn.kind === "assistant_message") {
    yield* textMessage(turn.data.content ?? "");
    return;
  }

  if (turn.kind === "tool_call") {
    const toolCall = turn.data.tool_call;
    if (!toolCall?.name) {
      throw new Error("Backend returned a tool_call turn without tool_call.name");
    }
    yield* toolCallMessage(toolCall.name, toolCall.args ?? {});
    return;
  }

  throw new Error(`Unsupported backend turn kind: ${(turn as { kind?: string }).kind}`);
}

class RurunabiAgent extends AbstractAgent {
  constructor() {
    super({
      agentId: "default",
      description: "Browser automation assistant delegated to backend agent",
    });
  }

  async getCapabilities(): Promise<AgentCapabilities> {
    return {
      tools: {
        supported: true,
        clientProvided: true,
      },
      transport: {
        streaming: true,
      },
    };
  }

  run(input: RunAgentInput): Observable<BaseEvent> {
    return new Observable<BaseEvent>((subscriber) => {
      subscriber.next({
        type: EventType.RUN_STARTED,
        threadId: input.threadId,
        runId: input.runId,
      });

      (async () => {
        try {
          for await (const event of runRurunabiAgent(input)) {
            subscriber.next(event);
          }
          subscriber.next({
            type: EventType.RUN_FINISHED,
            threadId: input.threadId,
            runId: input.runId,
          });
          subscriber.complete();
        } catch (error) {
          const message = extractErrorDetails(error);
          subscriber.next({
            type: EventType.RUN_ERROR,
            threadId: input.threadId,
            runId: input.runId,
            message,
          });
          subscriber.complete();
        }
      })();
    });
  }

  clone(): RurunabiAgent {
    return new RurunabiAgent();
  }
}

const runtime = new CopilotRuntime({
  agents: {
    default: new RurunabiAgent(),
  },
});

const { handleRequest } = copilotRuntimeNextJSAppRouterEndpoint({
  endpoint: "/api/copilotkit",
  runtime,
});

export const POST = async (req: Request) => handleRequest(req);
export const OPTIONS = async (req: Request) => handleRequest(req);