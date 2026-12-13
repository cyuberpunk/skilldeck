import { beforeEach, describe, expect, it } from "vitest";

import type { McpServer } from "../engine";

// engine.ts touches browser globals while it initialises.
Object.defineProperty(globalThis, "localStorage", {
  value: { getItem: () => null, setItem: () => undefined, removeItem: () => undefined },
  configurable: true,
});
Object.defineProperty(globalThis, "document", {
  value: { getElementById: () => null },
  configurable: true,
});

const { state } = await import("../engine");
const { render, shouldAutoMeasure } = await import("./mcp");

function server(name: string, patch: Partial<McpServer> = {}): McpServer {
  return {
    name,
    enabled: false,
    transport: "stdio",
    tools: 5,
    tokens: 2400,
    endpoint: "node server.js",
    toolNames: ["alpha", "beta"],
    measuredAt: 1_700_000_000,
    lastUsed: null,
    ...patch,
  };
}

beforeEach(() => {
  state.mcp = [];
  state.selected.mcp = "";
});

describe("mcp view", () => {
  it("shows measured tools and schema on a disabled row", () => {
    state.mcp = [server("offline")];
    const html = render();
    expect(html).toContain("5 tools");
    expect(html).toContain("2.4k");
    expect(html).toContain("measured");
  });

  it("keeps an unmeasured server blank", () => {
    state.mcp = [server("new", { tools: null, tokens: null, toolNames: [], measuredAt: null })];
    const html = render();
    expect(html).toContain("no harness session has loaded this server");
    expect(html).toContain("No harness session has loaded new yet, so its schema cost is unknown");
    expect(html).toContain("if all on");
  });

  it("asks for a measurement only while a cost is missing", () => {
    state.mcp = [server("new", { tools: null, tokens: null })];
    expect(shouldAutoMeasure()).toBe(true);
    state.mcp = [server("known")];
    expect(shouldAutoMeasure()).toBe(false);
  });
});
