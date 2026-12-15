import { loadMcp, measureMcp, state, toggleMcpServer } from "../engine";
import type { McpServer } from "../engine";
import { chip, chipRow } from "../ui/chips";
import { emptyBlock } from "../ui/empty";
import { esc, human } from "../ui/format";
import { hair, kv, label } from "../ui/inspector";
import { tableHead } from "../ui/table";

let measuring = false;
let autoTried = false;

export async function load(): Promise<void> {
  await loadMcp();
}

function isDsh(m: McpServer): boolean {
  return (m.agent ?? "dsh") === "dsh";
}

// The first MCP visit fills costs the cache does not have yet. It runs after
// the view paints, so a cold history scan never holds up the window.
export function shouldAutoMeasure(): boolean {
  return !autoTried && state.mcp.some((m) => isDsh(m) && m.tokens === null);
}

export async function toggle(id: string): Promise<void> {
  const server = state.mcp.find((m) => m.id === id);
  if (!server) return;
  if (!server.writable) {
    state.notice = `${server.name} is read-only here. Edit ${server.configLabel} in ${server.agentName}.`;
    return;
  }
  try {
    const res = await toggleMcpServer(server.name, !server.enabled);
    // The engine warns that a running agent may rewrite this file; the note
    // belongs on the row so it is still readable after the next refresh.
    state.notice = res.changed ? (res.note ?? "") : "";
  } catch (err) {
    state.error = String(err);
    state.notice = "";
  }
  await loadMcp();
}

export async function measure(): Promise<void> {
  autoTried = true;
  measuring = true;
  try {
    await measureMcp();
    await loadMcp();
  } catch (err) {
    state.error = String(err);
  }
  measuring = false;
}

function stamp(value: number | null): string {
  return value ? new Date(value * 1000).toLocaleString() : "not recorded";
}

function transportOf(m: McpServer): string {
  return m.transport.replace("streamable-http", "http");
}

function costHint(m: McpServer): string {
  if (!isDsh(m)) return `not measured: schema cost is read from DSH sessions only`;
  return m.measuredAt
    ? `measured ${stamp(m.measuredAt)} from a DSH session`
    : "not measured: no DSH session has loaded this server";
}

type AgentGroup = { key: string; name: string; configLabel: string; writable: boolean; rows: McpServer[] };

function groupsByAgent(): AgentGroup[] {
  const groups = new Map<string, AgentGroup>();
  for (const m of state.mcp) {
    const key = m.agent ?? "dsh";
    if (!groups.has(key)) {
      groups.set(key, { key, name: m.agentName ?? "DSH", configLabel: m.configLabel ?? "", writable: m.writable ?? key === "dsh", rows: [] });
    }
    groups.get(key)!.rows.push(m);
  }
  for (const group of groups.values()) {
    group.rows.sort((a, b) => Number(b.enabled) - Number(a.enabled) || a.name.localeCompare(b.name));
  }
  return [...groups.values()].sort((a, b) => (a.key === "dsh" ? -1 : b.key === "dsh" ? 1 : a.name.localeCompare(b.name)));
}

function row(m: McpServer): string {
  const tools = m.tools === null ? "—" : m.tools + " tools";
  const tokens = m.tokens === null ? "—" : human(m.tokens);
  const control = m.writable
    ? `<button type="button" class="toggle" role="switch" aria-label="toggle ${esc(m.name)}" data-toggle-mcp="${esc(m.id)}" data-on="${m.enabled}" aria-checked="${m.enabled}"></button>`
    : `<span class="mcp-ro" title="Read-only. Edit ${esc(m.configLabel || m.configPath)}.">read-only</span>`;
  return `<div class="server" data-selected="${m.id === state.selected.mcp}" data-off="${!m.enabled}">
      <button type="button" class="server-main" data-select="mcp" data-name="${esc(m.id)}">
        <span class="sname">${esc(m.name)}</span>
        <span class="strans">${esc(transportOf(m))}</span>
        <span class="stools" title="${esc(costHint(m))}">${tools}</span>
        <span class="scost" title="${esc(costHint(m))}">${tokens}</span>
      </button>
      ${control}
    </div>`;
}

function inspectorFor(selected: McpServer | undefined): string {
  if (!selected) return `<p class="hint">Select a server.</p>`;
  const common = `${label("inspector")}
    <h2>${esc(selected.name)}</h2>
    ${chipRow([
      chip(selected.enabled ? "connected" : "disabled", selected.enabled ? "accent" : "plain"),
      chip(esc(selected.agentName)),
      chip(esc(transportOf(selected))),
      isDsh(selected) && selected.tools !== null ? chip(`${selected.tools} tools`) : "",
    ])}
    ${selected.endpoint ? `<div class="endpoint">${esc(selected.endpoint)}</div>` : '<p class="hint">No endpoint recorded in the store.</p>'}
    ${hair()}
    ${kv("agent", esc(selected.agentName))}
    ${kv("config", esc(selected.configLabel || selected.configPath))}
    ${kv("scope", esc(selected.scope || "global"))}`;

  if (!isDsh(selected)) {
    return `${common}
      ${hair()}
      ${label("server")}
      <div class="endpoint">${esc(selected.configPath)}</div>
      <p class="hint">Read-only here. ${esc(selected.agentName)} owns this configuration; change the server in that agent or edit its config file. Schema measurement covers DSH sessions only.</p>`;
  }

  const toolCount = selected.toolNames.length > 0 ? selected.toolNames.length : (selected.tools ?? 0);
  return `${common}
    ${hair()}
    ${kv("schema, per session", selected.tokens === null ? "not measured" : human(selected.tokens))}
    ${kv("measured", selected.measuredAt === null ? "no DSH session yet" : stamp(selected.measuredAt))}
    ${kv("last used", stamp(selected.lastUsed))}
    ${hair()}
    ${label(`tools · ${toolCount}`)}
    ${selected.toolNames.length === 0
      ? selected.tools === null
        ? '<p class="hint">Run Measure schemas. The engine prices a server from a DSH session that loaded it, whether that server is on or off.</p>'
        : '<p class="hint">The count is measured; this session did not record tool names.</p>'
      : selected.toolNames.slice(0, 5).map((tool) => `<div class="folder"><span class="m">·</span><span class="p">${esc(tool)}</span><span class="k">tool</span></div>`).join("")}
    <p class="hint">Every enabled server writes its schema into the prompt at session start. Turning one off frees those tokens immediately.</p>`;
}

export function render(): string {
  const groups = groupsByAgent();
  const dsh = state.mcp.filter(isDsh);
  const on = state.mcp.filter((m) => m.enabled);
  const off = state.mcp.filter((m) => !m.enabled);
  const dshOn = dsh.filter((m) => m.enabled);
  const tokens = dshOn.reduce((sum, m) => sum + (m.tokens ?? 0), 0);
  const tools = dshOn.reduce((sum, m) => sum + (m.tools ?? 0), 0);
  const allTokens = dsh.reduce((sum, m) => sum + (m.tokens ?? 0), 0);
  const unmeasuredRows = dsh.filter((m) => m.tokens === null);
  const unmeasured = unmeasuredRows.length;
  const selected = state.mcp.find((m) => m.id === state.selected.mcp);
  const unknownNames = unmeasuredRows.map((m) => m.name);
  const unknownLabel = unknownNames.length < 2
    ? (unknownNames[0] ?? "")
    : unknownNames.slice(0, -1).join(", ") + " and " + unknownNames[unknownNames.length - 1];
  const unknownNote = unmeasured === 0
    ? ""
    : `<p class="hint list-note">No DSH session has loaded ${esc(unknownLabel)} yet, so ${unmeasured === 1 ? "its" : "their"} schema cost is unknown until a first connection.</p>`;
  const readonly = state.mcp.filter((m) => !m.writable).length;
  const readonlyNote = readonly === 0
    ? ""
    : `<p class="hint list-note mcp-readonly-note">${readonly} server ${readonly === 1 ? "entry is" : "entries are"} read-only from other agent configs. Edit them in their own config file; the switch here writes DSH only.</p>`;

  const groupHtml = (g: AgentGroup): string => {
    const gOn = g.rows.filter((m) => m.enabled).length;
    const meta = `${gOn} on of ${g.rows.length} · ${esc(g.configLabel)} · ${g.writable ? "switchable here" : "read-only"}`;
    return `<div class="group"><div class="section mcp-agent-head"><span class="path">${esc(g.name)}</span><span class="meta">${meta}</span></div>${g.rows.map((m) => row(m)).join("")}</div>`;
  };

  const noticeRow = state.notice
    ? `<div class="notice"><span class="dot"></span>${esc(state.notice)}</div>`
    : "";

  const body = state.mcp.length === 0
    ? emptyBlock("No MCP servers configured.", "Add one in an agent config, then press r.")
    : groups.map(groupHtml).join("");

  return `<div class="toolbar"><h1>MCP servers</h1><span class="counts"><b>${on.length} on</b> · ${off.length} off · ${groups.length} agents</span><span class="spacer"></span><button class="pill" id="measure-mcp">${measuring ? "measuring…" : "Measure schemas"}</button></div>
    <div class="stats">
      <div class="stat"><span class="label">schema cost</span><span class="value">${human(tokens)}</span><span class="hint">tokens every DSH session</span></div>
      <div class="stat"><span class="label">enabled</span><span class="value">${on.length}</span><span class="hint">of ${state.mcp.length} entries across ${groups.length} agents</span></div>
      <div class="stat"><span class="label">tools</span><span class="value">${tools}</span><span class="hint">across enabled DSH servers</span></div>
      <div class="stat"><span class="label">if all DSH on</span><span class="value">${human(allTokens)}${unmeasured === 0 ? "" : "+"}</span><span class="hint">${unmeasured === 0 ? "every configured DSH server" : unmeasured + " not measured"}</span></div>
    </div>
    ${noticeRow}
    <div class="list">${tableHead("mcp-head", ["server", "transport", "tools", "schema", "state"])}${readonlyNote}<div class="rows">${body}</div>${unknownNote}</div>
    <aside class="insp">${inspectorFor(selected)}</aside>`;
}

export function visibleNames(): string[] {
  return groupsByAgent().flatMap((group) => group.rows.map((m) => m.id));
}
