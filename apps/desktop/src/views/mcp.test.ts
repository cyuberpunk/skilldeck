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
const { render, shouldAutoMeasure, toggle, visibleNames } = await import("./mcp");

function server(name: string, patch: Partial<McpServer> = {}): McpServer {
  return {
    id: name,
    name,
    agent: "dsh",
    agentName: "DSH",
    writable: true,
    scope: "global",
    configPath: "/home/u/.config/example/mcp.json",
    configLabel: "~/.config/example/mcp.json",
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
  state.notice = "";
  state.error = "";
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
    expect(html).toContain("no DSH session has loaded this server");
    expect(html).toContain("No DSH session has loaded new yet, so its schema cost is unknown");
    expect(html).toContain("if all DSH on");
  });

  it("asks for a measurement only while a DSH cost is missing", () => {
    state.mcp = [server("new", { tools: null, tokens: null })];
    expect(shouldAutoMeasure()).toBe(true);
    state.mcp = [server("known")];
    expect(shouldAutoMeasure()).toBe(false);
    state.mcp = [server("claude-new", { id: "claude:claude-new", agent: "claude", agentName: "Claude Code", writable: false, tools: null, tokens: null })];
    expect(shouldAutoMeasure()).toBe(false);
  });

  it("orders visibleNames by agent, then enabled first, then name", () => {
    state.mcp = [
      server("off-a", { enabled: false }),
      server("on-b", { enabled: true }),
      server("on-a", { enabled: true }),
      server("claude-x", { id: "claude:claude-x", agent: "claude", agentName: "Claude Code", writable: false, enabled: true }),
    ];
    expect(visibleNames()).toEqual(["on-a", "on-b", "off-a", "claude:claude-x"]);
  });

  it("groups every agent and marks non-DSH entries read-only", () => {
    state.mcp = [
      server("shared"),
      server("claude-x", { id: "claude:claude-x", agent: "claude", agentName: "Claude Code", writable: false, configPath: "/home/u/.claude.json", configLabel: "~/.claude.json" }),
    ];
    const html = render();
    expect(html).toContain("Claude Code");
    expect(html).toContain("2 agents");
    expect(html).toContain("1 server entry is read-only");
    expect(html).toContain("data-name=\"claude:claude-x\"");
    expect(html).toContain("data-toggle-mcp=\"shared\"");
    expect(html).not.toContain("data-toggle-mcp=\"claude:claude-x\"");
    expect(html).toContain("~/.claude.json");
  });

  it("shows the owning agent and config in the inspector for a read-only server", () => {
    state.mcp = [server("claude-x", { id: "claude:claude-x", agent: "claude", agentName: "Claude Code", writable: false, configPath: "/home/u/.claude.json", configLabel: "~/.claude.json" })];
    state.selected.mcp = "claude:claude-x";
    const html = render();
    expect(html).toContain("Read-only here. Claude Code owns this configuration");
    expect(html).toContain("/home/u/.claude.json");
    expect(html).toContain("Schema measurement covers DSH sessions only");
  });

  it("a read-only toggle explains itself without touching the engine", async () => {
    state.mcp = [server("claude-x", { id: "claude:claude-x", agent: "claude", agentName: "Claude Code", writable: false, configLabel: "~/.claude.json" })];
    await toggle("claude:claude-x");
    expect(state.notice).toContain("read-only here");
    expect(state.notice).toContain("~/.claude.json");
    expect(state.error).toBe("");
  });
});
