import { engine, loadMcp, state } from "../engine";
import { chip, chipRow } from "../ui/chips";
import { esc, human } from "../ui/format";
import { hair, kv, label } from "../ui/inspector";
import { tableHead, tableRow } from "../ui/table";

export async function load(): Promise<void> {
  await loadMcp();
}

// ---------------------------------------------------------------- mcp

export function render(): string {
  const on = state.mcp.filter((m) => m.enabled);
  const tokens = on.reduce((sum, m) => sum + (m.tokens ?? 0), 0);
  const tools = on.reduce((sum, m) => sum + (m.tools ?? 0), 0);
  const selected = state.mcp.find((m) => m.name === state.selected.mcp);
  const rows = [...state.mcp].sort((a, b) => Number(b.enabled) - Number(a.enabled) || a.name.localeCompare(b.name));
  const body = rows.map((m) => tableRow("server", [
    `<span class="sname">${esc(m.name)}</span>`,
    `<span class="strans">${esc(m.transport.replace("streamable-http", "http"))}</span>`,
    `<span class="stools">${m.tools === null ? "—" : m.tools + " tools"}</span>`,
    `<span class="scost">${m.tokens === null ? "—" : human(m.tokens)}</span>`,
    `<span class="toggle" role="switch" data-toggle-mcp="${esc(m.name)}" data-on="${m.enabled}" aria-checked="${m.enabled}"></span>`,
  ], `data-select="mcp" data-name="${esc(m.name)}" data-selected="${m.name === state.selected.mcp}" data-off="${!m.enabled}"`)).join("");
  const insp = selected ? `
    ${label("inspector")}<h2>${esc(selected.name)}</h2>
    ${chipRow([
      chip(esc(selected.transport.replace("streamable-http", "http"))),
      chip(selected.enabled ? "connected" : "disabled", selected.enabled ? "accent" : "plain"),
      selected.tools !== null ? chip(`${selected.tools} tools`) : "",
    ])}
    ${hair()}
    ${kv("schema, per session", selected.tokens === null ? "not measured" : human(selected.tokens))}
    ${hair()}
    <p class="hint">Every enabled server writes its tool schema into the prompt at session start. Turning one off frees those tokens immediately, no restart.</p>`
    : `<p class="hint">Select a server.</p>`;
  return `<div class="toolbar"><h1>MCP servers</h1><span class="counts"><b>${on.length} on</b> · ${state.mcp.length - on.length} off</span></div>
    <div class="stats">
      <div class="stat"><span class="label">schema cost</span><span class="value">${human(tokens)}</span><span class="hint">tokens every session</span></div>
      <div class="stat"><span class="label">enabled</span><span class="value">${on.length}</span><span class="hint">of ${state.mcp.length} configured</span></div>
      <div class="stat"><span class="label">tools</span><span class="value">${tools}</span><span class="hint">across enabled servers</span></div>
      <div class="stat"><span class="label">idle</span><span class="value">${state.mcp.length - on.length}</span><span class="hint">configured, not paid</span></div>
    </div>
    <div class="list">${tableHead("mcp-head", ["server", "transport", "tools", "schema", ""])}<div class="rows">${body}</div></div>
    <aside class="insp">${insp}</aside>`;
}

export async function toggleMcp(name: string): Promise<void> {
  const server = state.mcp.find((m) => m.name === name);
  try {
    await engine(["mcp", server?.enabled ? "off" : "on", name]);
  } catch (err) {
    state.error = String(err);
  }
  await loadMcp();
}
