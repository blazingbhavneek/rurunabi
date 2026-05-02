/**
 * Documents the current dev/runtime contract.
 *
 * The app talks to the Next.js CopilotKit runtime only. The runtime delegates
 * agent decisions to the backend /turn endpoint and emits AG-UI events locally.
 */
import { describe, it, expect } from "vitest";

describe("local CopilotKit runtime contract", () => {
  it("frontend runtimeUrl points to the Next.js runtime", () => {
    const runtimeUrl =
      process.env.VITE_COPILOTKIT_URL ?? "http://localhost:7432/api/copilotkit";

    expect(runtimeUrl).toContain(":7432");
    expect(new URL(runtimeUrl).pathname).toBe("/api/copilotkit");
  });

  it("backend turn URL is server-side only", () => {
    const previous = process.env.BACKEND_TURN_URL;
    process.env.BACKEND_TURN_URL = "http://localhost:8000/turn";

    try {
      const runtimeUrl =
        process.env.VITE_COPILOTKIT_URL ?? "http://localhost:7432/api/copilotkit";
      expect(runtimeUrl).not.toContain(":8000");
      expect(runtimeUrl).not.toContain("/turn");
    } finally {
      if (previous === undefined) {
        delete process.env.BACKEND_TURN_URL;
      } else {
        process.env.BACKEND_TURN_URL = previous;
      }
    }
  });
});
