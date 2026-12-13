import { loadMcp, measureMcp, state, toggleMcpServer } from "../engine";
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

// The first MCP visit fills costs the cache does not have yet. It runs after
// the view paints, so a cold history scan never holds up the window.
export function shouldAutoMeasure(): boolean {
  return !autoTried && state.mcp.some((m) => m.tokens === null);
}

export async function toggle(name: string): Promise<void> {
  const server = state.mcp.find((m) => m.name === name);
  try {
    const res = await toggleMcpServer(name, !server?.enabled);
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

function costHint(m: { measuredAt: number | null }): string {
  return m.measuredAt
    ? `measured ${stamp(m.measuredAt)} from a harness session`
    : "not measured: no harness session has loaded this server";
}

export function render(): string {
  const on = state.mcp.filter((m) => m.enabled);
  const off = state.mcp.filter((m) => !m.enabled);
  const tokens = on.reduce((sum, m) => sum + (m.tokens ?? 0), 0);
  const tools = on.reduce((sum, m) => sum + (m.tools ?? 0), 0);
  const allTokens = state.mcp.reduce((sum, m) => sum + (m.tokens ?? 0), 0);
  const unmeasuredRows = state.mcp.filter((m) => m.tokens === null);
  const unmeasured = unmeasuredRows.length;
  const selected = state.mcp.find((m) => m.name === state.selected.mcp);
  const unknownNames = unmeasuredRows.map((m) => m.name);
  const unknownLabel = unknownNames.length < 2
    ? (unknownNames[0] ?? "")
    : unknownNames.slice(0, -1).join(", ") + " and " + unknownNames[unknownNames.length - 1];
  const unknownNote = unmeasured === 0
    ? ""
    : `<p class="hint list-note">No harness session has loaded ${esc(unknownLabel)} yet, so ${unmeasured === 1 ? "its" : "their"} schema cost is unknown until a first connection.</p>`;

  const group = (title: string, rows: typeof state.mcp): string => {
    if (rows.length === 0) return "";
    const head = `<div class="section"><span class="path">${esc(title)}</span><span class="meta">${rows.length} ${rows.length === 1 ? "server" : "servers"}</span></div>`;
    // The row button cannot contain the switch: a nested button makes the parser
    // close the row early and the switch drops onto its own line.
    const body = rows.map((m) => `<div class="server" data-selected="${m.name === state.selected.mcp}" data-off="${!m.enabled}">
      <button type="button" class="server-main" data-select="mcp" data-name="${esc(m.name)}">
        <span class="sname">${esc(m.name)}</span>
        <span class="strans">${esc(m.transport.replace("streamable-http", "http"))}</span>
        <span class="stools" title="${esc(costHint(m))}">${m.tools === null ? "—" : m.tools + " tools"}</span>
        <span class="scost" title="${esc(costHint(m))}">${m.tokens === null ? "—" : human(m.tokens)}</span>
      </button>
      <button type="button" class="toggle" role="switch" aria-label="toggle ${esc(m.name)}" data-toggle-mcp="${esc(m.name)}" data-on="${m.enabled}" aria-checked="${m.enabled}"></button>
    </div>`).join("");
    return `<div class="group">${head}${body}</div>`;
  };

  const noticeRow = state.notice
    ? `<div class="notice"><span class="dot"></span>${esc(state.notice)}</div>`
    : "";

  const insp = selected ? `
    ${label("inspector")}
    <h2>${esc(selected.name)}</h2>
    ${chipRow([
      chip(selected.enabled ? "connected" : "disabled", selected.enabled ? "accent" : "plain"),
      chip(esc(selected.transport.replace("streamable-http", "http"))),
      selected.tools !== null ? chip(`${selected.tools} tools`) : "",
    ])}
    ${selected.endpoint ? `<div class="endpoint">${esc(selected.endpoint)}</div>` : '<p class="hint">No endpoint recorded in the store.</p>'}
    ${hair()}
    ${kv("schema, per session", selected.tokens === null ? "not measured" : human(selected.tokens))}
    ${kv("measured", selected.measuredAt === null ? "no harness session yet" : stamp(selected.measuredAt))}
    ${kv("last used", stamp(selected.lastUsed))}
    ${hair()}
    ${label(`tools · ${selected.toolNames.length > 0 ? selected.toolNames.length : (selected.tools ?? 0)}`)}
    ${selected.toolNames.length === 0
      ? selected.tools === null
        ? '<p class="hint">Run Measure schemas. The engine prices a server from a harness session that loaded it, whether that server is on or off.</p>'
        : '<p class="hint">The count is measured; this session did not record tool names.</p>'
      : selected.toolNames.slice(0, 5).map((tool) => `<div class="folder"><span class="m">·</span><span class="p">${esc(tool)}</span><span class="k">tool</span></div>`).join("")}
    <p class="hint">Every enabled server writes its schema into the prompt at session start. Turning one off frees those tokens immediately.</p>
    ` : `<p class="hint">Select a server.</p>`;

  return `<div class="toolbar"><h1>MCP servers</h1><span class="counts"><b>${on.length} on</b> · ${off.length} off</span><span class="spacer"></span><button class="pill" id="measure-mcp">${measuring ? "measuring…" : "Measure schemas"}</button></div>
    <div class="stats">
      <div class="stat"><span class="label">schema cost</span><span class="value">${human(tokens)}</span><span class="hint">tokens every session</span></div>
      <div class="stat"><span class="label">enabled</span><span class="value">${on.length}</span><span class="hint">of ${state.mcp.length} configured</span></div>
      <div class="stat"><span class="label">tools</span><span class="value">${tools}</span><span class="hint">across enabled servers</span></div>
      <div class="stat"><span class="label">if all on</span><span class="value">${human(allTokens)}${unmeasured === 0 ? "" : "+"}</span><span class="hint">${unmeasured === 0 ? "every configured server" : unmeasured + " not measured"}</span></div>
    </div>
    ${noticeRow}
    <div class="list">${tableHead("mcp-head", ["server", "transport", "tools", "schema", ""])}<div class="rows">${state.mcp.length === 0 ? emptyBlock("No MCP servers configured.", "Add one in the agent config, then press r.") : group("connected", on) + group("disabled", off)}</div>${unknownNote}</div>
    <aside class="insp">${insp}</aside>`;
}
