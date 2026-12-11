import { invoke } from "@tauri-apps/api/core";
import "./styles/tokens.css";
import "./styles/app.css";

type View = "skills" | "mcp" | "agents" | "versions" | "usage";

type Skill = {
  name: string;
  scope: string;
  loaded: boolean;
  global: string[];
  project: string[];
  owner: string;
  favorite: boolean;
  tags: string[];
  bytes: number;
};

type McpServer = {
  name: string;
  enabled: boolean;
  transport: string;
  tools: number | null;
  tokens: number | null;
};

type Agent = {
  key: string;
  name: string;
  installed: boolean;
  binary: string;
  manager: string;
  version: string;
  home: string;
  skillRoots: string[];
  skills: number;
  mcp: number;
  globalPath: string;
  projectPath: string;
};

type VersionItem = {
  head: string;
  note: string;
  pinned: string;
  source: string | null;
  status: string;
};

type VersionsData = {
  checkedAt: number;
  counts: Record<string, number>;
  items: Record<string, VersionItem>;
};

type UsageData = {
  window: string;
  counts: Record<string, number>;
};

type State = {
  view: View;
  theme: "dark" | "light";
  query: string;
  error: string;
  skills: Skill[];
  mcp: McpServer[];
  agents: Agent[];
  versions: VersionsData | null;
  usage: UsageData | null;
  selected: Record<View, string>;
};

const state: State = {
  view: "skills",
  theme: (localStorage.getItem("skilldeck-theme") as State["theme"]) || "dark",
  query: "",
  error: "",
  skills: [],
  mcp: [],
  agents: [],
  versions: null,
  usage: null,
  selected: { skills: "", mcp: "", agents: "", versions: "", usage: "" },
};

const root = document.getElementById("app")!;
const scopeRank: Record<string, number> = { both: 0, global: 1, project: 2, off: 3, pool: 4, orphan: 5, archived: 6, broken: 7 };
const scopeMark: Record<string, string> = { both: "◉", global: "●", project: "○", off: "·", pool: "◇", broken: "✕" };

async function engine(args: string[]): Promise<string> {
  return invoke<string>("engine", { args });
}

function short(value: string | null | undefined): string {
  return (value ?? "").slice(0, 7);
}

function esc(value: string | null | undefined): string {
  return String(value ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function human(n: number): string {
  if (n >= 1_000_000) return (n / 1_000_000).toFixed(1) + "m";
  if (n >= 1000) return (n / 1000).toFixed(1) + "k";
  return String(n);
}

function bytesTokens(bytes: number): number {
  return Math.round(bytes / 4);
}

function folders(skill: Skill): number {
  return new Set([...skill.global, ...skill.project]).size;
}

async function loadSkills(): Promise<void> {
  const rows = JSON.parse(await engine(["scan", "--json"])) as Skill[];
  state.skills = rows;
  if (!state.selected.skills && rows.length > 0) state.selected.skills = sortedSkills()[0]?.name ?? "";
}

async function loadMcp(): Promise<void> {
  state.mcp = JSON.parse(await engine(["mcp", "list", "--json"])) as McpServer[];
  if (!state.selected.mcp && state.mcp.length > 0) state.selected.mcp = state.mcp[0].name;
}

async function loadAgents(): Promise<void> {
  const data = JSON.parse(await engine(["agents", "--json"])) as { agents: Agent[] };
  state.agents = data.agents.filter((a) => a.installed);
  if (!state.selected.agents && state.agents.length > 0) state.selected.agents = state.agents[0].key;
}

async function loadVersions(): Promise<void> {
  state.versions = JSON.parse(await engine(["versions", "--json"])) as VersionsData;
}

async function loadUsage(): Promise<void> {
  state.usage = JSON.parse(await engine(["usage", "--json"])) as UsageData;
}

async function loadView(view: View): Promise<void> {
  try {
    if (view === "skills") await loadSkills();
    if (view === "mcp") await loadMcp();
    if (view === "agents") await loadAgents();
    if (view === "versions") await loadVersions();
    if (view === "usage") await loadUsage();
    state.error = "";
  } catch (err) {
    state.error = String(err);
  }
  render();
}

function sortedSkills(): Skill[] {
  const q = state.query.toLowerCase();
  return [...state.skills]
    .filter((s) => (q ? s.name.toLowerCase().includes(q) : true))
    .sort((a, b) => ((scopeRank[a.scope] ?? 9) - (scopeRank[b.scope] ?? 9)) || a.name.localeCompare(b.name));
}

function applyTheme(): void {
  document.documentElement.dataset.doopTheme = state.theme;
  localStorage.setItem("skilldeck-theme", state.theme);
}

function nav(view: View, label: string, count: string): string {
  return `<button class="nav" data-view="${view}" data-active="${state.view === view}"><span class="label">${label}</span><span class="count">${esc(count)}</span></button>`;
}

function statusBar(): string {
  const hint = state.view === "skills" ? "<span><kbd>f</kbd>favorite</span><span><kbd>/</kbd>search</span>" : "";
  return `<footer class="status"><span><kbd>1-5</kbd>view</span><span><kbd>↑↓</kbd>select</span>${hint}<span><kbd>r</kbd>reload</span><span class="spacer"></span><span>${state.error ? esc(state.error) : "engine connected"}</span></footer>`;
}

// ---------------------------------------------------------------- skills

function skillsView(): string {
  const rows = sortedSkills();
  const on = state.skills.filter((s) => s.loaded).length;
  const favorites = state.skills.filter((s) => s.favorite).length;
  const selected = state.skills.find((s) => s.name === state.selected.skills);
  const groups = new Map<string, Skill[]>();
  for (const skill of rows) groups.set(skill.scope, [...(groups.get(skill.scope) ?? []), skill]);

  const list = rows.length === 0
    ? `<div class="empty">No skills yet. Run skilldeck import in a terminal, then press r.</div>`
    : [...groups.entries()].map(([scope, items]) => {
        const total = items.reduce((sum, s) => sum + bytesTokens(s.bytes), 0);
        const head = `<div class="section"><span class="path">${esc(scope)}</span><span class="meta">${items.length} skills · ${human(total)} tok</span></div>`;
        const body = items.map((s) => {
          const mark = s.scope === "both" ? "both" : folders(s) === 1 ? "link" : "";
          return `<button class="row" data-select="skills" data-name="${esc(s.name)}" data-selected="${s.name === state.selected.skills}">` +
            `<span class="mark ${mark}">${s.favorite ? '<span class="star">★</span>' : scopeMark[s.scope] ?? ""}</span>` +
            `<span class="name">${esc(s.name)}</span>` +
            `<span class="where">${folders(s)} folder${folders(s) === 1 ? "" : "s"}</span>` +
            `<span class="cost">${human(bytesTokens(s.bytes))}</span></button>`;
        }).join("");
        return `<div class="group">${head}${body}</div>`;
      }).join("");

  const insp = selected ? `
    <p class="insp-label">inspector</p>
    <h2>${esc(selected.name)}</h2>
    <div class="chips"><span class="chip accent">${esc(selected.scope)}</span>${selected.owner ? `<span class="chip">${esc(selected.owner)}</span>` : ""}${selected.favorite ? '<span class="chip accent">favorite</span>' : ""}</div>
    <div class="hair"></div>
    <div class="kv"><span class="k">catalog, per session</span><span class="v">${human(bytesTokens(selected.bytes))} tok</span></div>
    <div class="kv"><span class="k">folders</span><span class="v">${folders(selected)}</span></div>
    ${selected.tags.length ? `<div class="kv"><span class="k">tags</span><span class="v">${selected.tags.map(esc).join(", ")}</span></div>` : ""}
    <div class="hair"></div>
    <p class="insp-label">linked in</p>
    ${[...selected.project, ...selected.global].map((root) => `<div class="folder"><span class="m">▣</span><span class="p">${esc(root)}</span><span class="k">dir</span></div>`).join("") || '<p class="hint">Not linked anywhere. The library copy is idle.</p>'}
    <p class="hint">Folders are agent skill roots. Toggling one off leaves the library copy in place.</p>
    <div class="spacer"></div>
    <button class="pill" id="favorite" style="justify-content:center">${selected.favorite ? "Remove favorite" : "Mark favorite"}</button>`
    : `<p class="hint">Select a skill to inspect it.</p>`;

  return `<div class="toolbar"><h1>Skills</h1><span class="counts"><b>${on} on</b> · ${state.skills.length - on} off</span><span class="spacer"></span><label class="search"><input id="query" placeholder="Search skills" value="${esc(state.query)}"><kbd>/</kbd></label></div>
    <div class="stats">
      <div class="stat"><span class="label">skills</span><span class="value">${state.skills.length}</span><span class="hint">in the library</span></div>
      <div class="stat"><span class="label">loading</span><span class="value">${on}</span><span class="hint">linked into agent roots</span></div>
      <div class="stat"><span class="label">favorites</span><span class="value">${favorites}</span><span class="hint">marked, no link change</span></div>
      <div class="stat"><span class="label">catalog</span><span class="value">${human(state.skills.reduce((sum, s) => sum + bytesTokens(s.bytes), 0))}</span><span class="hint">tokens per session</span></div>
    </div>
    <div class="list"><div class="list-head"><span></span><span>skill</span><span>folders</span><span>cost</span></div><div class="rows">${list}</div></div>
    <aside class="insp">${insp}</aside>`;
}

// ---------------------------------------------------------------- mcp

function mcpView(): string {
  const on = state.mcp.filter((m) => m.enabled);
  const tokens = on.reduce((sum, m) => sum + (m.tokens ?? 0), 0);
  const tools = on.reduce((sum, m) => sum + (m.tools ?? 0), 0);
  const selected = state.mcp.find((m) => m.name === state.selected.mcp);
  const rows = [...state.mcp].sort((a, b) => Number(b.enabled) - Number(a.enabled) || a.name.localeCompare(b.name));
  const body = rows.map((m) => `<button class="server" data-select="mcp" data-name="${esc(m.name)}" data-selected="${m.name === state.selected.mcp}" data-off="${!m.enabled}">` +
    `<span class="sname">${esc(m.name)}</span><span class="strans">${esc(m.transport.replace("streamable-http", "http"))}</span>` +
    `<span class="stools">${m.tools === null ? "—" : m.tools + " tools"}</span><span class="scost">${m.tokens === null ? "—" : human(m.tokens)}</span>` +
    `<span class="toggle" role="switch" data-toggle-mcp="${esc(m.name)}" data-on="${m.enabled}" aria-checked="${m.enabled}"></span></button>`).join("");
  const insp = selected ? `
    <p class="insp-label">inspector</p><h2>${esc(selected.name)}</h2>
    <div class="chips"><span class="chip">${esc(selected.transport.replace("streamable-http", "http"))}</span><span class="chip ${selected.enabled ? "accent" : ""}">${selected.enabled ? "connected" : "disabled"}</span>${selected.tools !== null ? `<span class="chip">${selected.tools} tools</span>` : ""}</div>
    <div class="hair"></div>
    <div class="kv"><span class="k">schema, per session</span><span class="v">${selected.tokens === null ? "not measured" : human(selected.tokens)}</span></div>
    <div class="hair"></div>
    <p class="hint">Every enabled server writes its tool schema into the prompt at session start. Turning one off frees those tokens immediately, no restart.</p>`
    : `<p class="hint">Select a server.</p>`;
  return `<div class="toolbar"><h1>MCP servers</h1><span class="counts"><b>${on.length} on</b> · ${state.mcp.length - on.length} off</span></div>
    <div class="stats">
      <div class="stat"><span class="label">schema cost</span><span class="value">${human(tokens)}</span><span class="hint">tokens every session</span></div>
      <div class="stat"><span class="label">enabled</span><span class="value">${on.length}</span><span class="hint">of ${state.mcp.length} configured</span></div>
      <div class="stat"><span class="label">tools</span><span class="value">${tools}</span><span class="hint">across enabled servers</span></div>
      <div class="stat"><span class="label">idle</span><span class="value">${state.mcp.length - on.length}</span><span class="hint">configured, not paid</span></div>
    </div>
    <div class="list"><div class="mcp-head"><span>server</span><span>transport</span><span>tools</span><span>schema</span><span></span></div><div class="rows">${body}</div></div>
    <aside class="insp">${insp}</aside>`;
}

// ---------------------------------------------------------------- agents

function agentsView(): string {
  const selected = state.agents.find((a) => a.key === state.selected.agents);
  const shared = state.agents.filter((a) => a.globalPath === ".agents/skills");
  const rows = [...state.agents].sort((a, b) => a.name.localeCompare(b.name));
  const body = rows.map((a) => `<button class="agent" data-select="agents" data-name="${esc(a.key)}" data-selected="${a.key === state.selected.agents}">` +
    `<span class="aname">${esc(a.name)}</span><span class="kind">${esc(a.manager || "cli")}</span>` +
    `<span class="skills">${a.skills} skills</span><span class="mcp">${a.mcp} mcp</span></button>`).join("");
  const insp = selected ? `
    <p class="insp-label">inspector</p><h2>${esc(selected.name)}</h2>
    <div class="chips"><span class="chip accent">detected</span>${selected.version ? `<span class="chip">${esc(selected.version)}</span>` : ""}</div>
    <div class="hair"></div>
    <div class="kv"><span class="k">binary</span><span class="v">${esc(selected.binary || "—")}</span></div>
    <div class="kv"><span class="k">config dir</span><span class="v">${esc(selected.home || "—")}</span></div>
    <div class="kv"><span class="k">project root</span><span class="v">${esc(selected.projectPath)}</span></div>
    <div class="kv"><span class="k">global root</span><span class="v">${esc(selected.globalPath)}</span></div>
    <div class="hair"></div>
    <p class="insp-label">reads</p>
    ${selected.skillRoots.map((root) => `<div class="folder"><span class="m">▣</span><span class="p">${esc(root)}</span><span class="k">root</span></div>`).join("")}
    <p class="hint">An agent counts as installed when its binary is on PATH or its config folder exists. A repo folder alone does not count.</p>`
    : `<p class="hint">Select an agent.</p>`;
  return `<div class="toolbar"><h1>Agents</h1><span class="counts"><b>${state.agents.length} detected</b> · ${shared.length} read the shared root</span></div>
    <div class="stats">
      <div class="stat"><span class="label">detected</span><span class="value">${state.agents.length}</span><span class="hint">binary or config dir</span></div>
      <div class="stat"><span class="label">skill folders</span><span class="value">${state.agents.length}</span><span class="hint">one per agent</span></div>
      <div class="stat"><span class="label">shared readers</span><span class="value">${shared.length}</span><span class="hint">read .agents/skills</span></div>
      <div class="stat"><span class="label">with mcp</span><span class="value">${state.agents.filter((a) => a.mcp > 0).length}</span><span class="hint">agents holding servers</span></div>
    </div>
    <div class="list"><div class="agent-head"><span>agent</span><span>kind</span><span>skills</span><span>mcp</span></div><div class="rows">${body}</div></div>
    <aside class="insp">${insp}</aside>`;
}

// ---------------------------------------------------------------- versions

function versionsView(): string {
  const data = state.versions;
  const items = data ? Object.entries(data.items) : [];
  const selected = items.find(([name]) => name === state.selected.versions);
  const order: Record<string, number> = { outdated: 0, unpinned: 1, current: 2, "local-only": 3 };
  const rows = [...items].sort((a, b) => (order[a[1].status] ?? 9) - (order[b[1].status] ?? 9) || a[0].localeCompare(b[0]));
  const body = rows.map(([name, item]) => `<button class="ver" data-select="versions" data-name="${esc(name)}" data-selected="${name === state.selected.versions}">` +
    `<span class="vname">${esc(name)}</span><span class="src">${esc(item.source ?? "local")}</span>` +
    `<span class="change">${esc(short(item.pinned))} → ${esc(short(item.head))}</span>` +
    `<span class="state" data-state="${esc(item.status)}">${esc(item.status)}</span></button>`).join("");
  const counts = data?.counts ?? {};
  const insp = selected ? `
    <p class="insp-label">inspector</p><h2>${esc(selected[0])}</h2>
    <div class="chips"><span class="chip accent">${esc(selected[1].status)}</span>${selected[1].source ? `<span class="chip">${esc(selected[1].source)}</span>` : ""}</div>
    <div class="hair"></div>
    <div class="kv"><span class="k">local commit</span><span class="v">${esc(short(selected[1].pinned) || "—")}</span></div>
    <div class="kv"><span class="k">upstream commit</span><span class="v">${esc(short(selected[1].head) || "—")}</span></div>
    <div class="kv"><span class="k">checked</span><span class="v">${data ? new Date(data.checkedAt * 1000).toLocaleString() : "—"}</span></div>
    ${selected[1].note ? `<p class="hint">${esc(selected[1].note)}</p>` : ""}`
    : `<p class="hint">Select a skill.</p>`;
  return `<div class="toolbar"><h1>Versions</h1><span class="counts"><b>${counts.outdated ?? 0} updates</b> · ${items.length} sources</span></div>
    <div class="stats">
      <div class="stat"><span class="label">sources</span><span class="value">${items.length}</span><span class="hint">tracked by blob sha</span></div>
      <div class="stat"><span class="label">updates</span><span class="value">${counts.outdated ?? 0}</span><span class="hint">available now</span></div>
      <div class="stat"><span class="label">up to date</span><span class="value">${counts.current ?? 0}</span><span class="hint">checked upstream</span></div>
      <div class="stat"><span class="label">local only</span><span class="value">${counts["local-only"] ?? 0}</span><span class="hint">no upstream repo</span></div>
    </div>
    <div class="list"><div class="ver-head"><span>skill</span><span>source</span><span>change</span><span>state</span></div><div class="rows">${body}</div></div>
    <aside class="insp">${insp}</aside>`;
}

// ---------------------------------------------------------------- usage

function usageView(): string {
  const counts = state.usage?.counts ?? {};
  const entries = Object.entries(counts).sort((a, b) => b[1] - a[1]);
  const total = entries.reduce((sum, [, n]) => sum + n, 0);
  const top = entries.slice(0, 40);
  const max = top[0]?.[1] ?? 1;
  const body = top.map(([name, n]) => `<div class="use"><span>${esc(name)}</span><span class="calls">${n} calls</span>` +
    `<span class="bar"><span style="width:${Math.round((n / max) * 100)}%"></span></span>` +
    `<span class="share">${total ? Math.round((n / total) * 100) : 0}%</span></div>`).join("");
  return `<div class="toolbar"><h1>Usage</h1><span class="counts"><b>${total} calls</b> · window ${esc(state.usage?.window ?? "30d")}</span></div>
    <div class="stats">
      <div class="stat"><span class="label">calls</span><span class="value">${total}</span><span class="hint">explicit skill invocations</span></div>
      <div class="stat"><span class="label">skills used</span><span class="value">${entries.length}</span><span class="hint">distinct names</span></div>
      <div class="stat"><span class="label">top skill</span><span class="value">${top[0] ? esc(top[0][0]) : "—"}</span><span class="hint">${top[0] ? top[0][1] + " calls" : "no calls yet"}</span></div>
      <div class="stat"><span class="label">window</span><span class="value">${esc(state.usage?.window ?? "30d")}</span><span class="hint">from session transcripts</span></div>
    </div>
    <div class="list"><div class="use-head"><span>skill</span><span>calls</span><span>share</span><span></span></div><div class="rows">${body}</div></div>
    <aside class="insp"><p class="insp-label">note</p><p class="hint">Counts come from session transcripts on disk. Cost is not estimated here; the engine reports calls, not invoices.</p></aside>`;
}

// ---------------------------------------------------------------- shell

function render(): void {
  applyTheme();
  const on = state.skills.filter((s) => s.loaded).length;
  const mcpOn = state.mcp.filter((m) => m.enabled).length;
  const views: Record<View, string> = { skills: skillsView(), mcp: mcpView(), agents: agentsView(), versions: versionsView(), usage: usageView() };
  const viewHtml = views[state.view];
  const cut = viewHtml.indexOf('<aside class="insp">');
  const mainHtml = cut >= 0 ? viewHtml.slice(0, cut) : viewHtml;
  const inspHtml = cut >= 0 ? viewHtml.slice(cut) : "";
  try {
  root.innerHTML = `<div class="win">
    <header class="chrome" data-tauri-drag-region>
      <div class="brand"><span class="brand-mark">sd</span><span class="brand-name">skilldeck</span></div>
      <div class="ctx"><b>engine</b> local</div>
      <div class="chrome-right"><button class="pill" data-theme-toggle>${state.theme === "dark" ? "light mode" : "dark mode"}</button><button class="pill" id="reload">reload</button></div>
    </header>
    <div class="body">
      <aside class="rail"><div class="rail-scroll">
        <p class="rail-label">views</p>
        ${nav("skills", "Skills", `${on}/${state.skills.length}`)}
        ${nav("mcp", "MCP", `${mcpOn}/${state.mcp.length}`)}
        ${nav("agents", "Agents", String(state.agents.length))}
        ${nav("versions", "Versions", String(state.versions ? Object.keys(state.versions.items).length : 0))}
        ${nav("usage", "Usage", String(state.usage ? Object.values(state.usage.counts).reduce((a, b) => a + b, 0) : 0))}
      </div><div class="rail-foot">engine: python packages/engine</div></aside>
      <section class="main">${mainHtml}</section>
      ${inspHtml}
    </div>
    ${statusBar()}
  </div>`;
  wire();
  } catch (err) {
    state.error = String(err);
    root.innerHTML = `<div class="empty">render failed: ${esc(state.error)}</div>`;
  }
}

async function toggleFavorite(name: string): Promise<void> {
  const skill = state.skills.find((s) => s.name === name);
  try {
    await engine(["favorite", name, skill?.favorite ? "off" : "on"]);
  } catch (err) {
    state.error = String(err);
  }
  await loadSkills();
  render();
}

async function toggleMcp(name: string): Promise<void> {
  const server = state.mcp.find((m) => m.name === name);
  try {
    await engine(["mcp", server?.enabled ? "off" : "on", name]);
  } catch (err) {
    state.error = String(err);
  }
  await loadMcp();
  render();
}

function wire(): void {
  root.querySelectorAll<HTMLElement>("[data-view]").forEach((button) => {
    button.addEventListener("click", () => {
      state.view = button.dataset.view as View;
      render();
      void loadView(state.view);
    });
  });
  root.querySelectorAll<HTMLElement>("[data-select]").forEach((row) => {
    row.addEventListener("click", (event) => {
      const target = event.target as HTMLElement;
      if (target.dataset.toggleMcp) return;
      const view = row.dataset.select as View;
      state.selected[view] = row.dataset.name ?? "";
      render();
    });
  });
  root.querySelectorAll<HTMLElement>("[data-toggle-mcp]").forEach((toggle) => {
    toggle.addEventListener("click", (event) => {
      event.stopPropagation();
      void toggleMcp(toggle.dataset.toggleMcp ?? "");
    });
  });
  root.querySelector("[data-theme-toggle]")?.addEventListener("click", () => {
    state.theme = state.theme === "dark" ? "light" : "dark";
    render();
  });
  document.getElementById("reload")?.addEventListener("click", () => void loadView(state.view));
  document.getElementById("favorite")?.addEventListener("click", () => {
    if (state.selected.skills) void toggleFavorite(state.selected.skills);
  });
  const query = document.getElementById("query") as HTMLInputElement | null;
  query?.addEventListener("input", () => {
    state.query = query.value;
    render();
    const again = document.getElementById("query") as HTMLInputElement | null;
    again?.focus();
    again?.setSelectionRange(again.value.length, again.value.length);
  });
}

const viewKeys: View[] = ["skills", "mcp", "agents", "versions", "usage"];
document.addEventListener("keydown", (event) => {
  const typing = event.target instanceof HTMLInputElement;
  const index = Number(event.key) - 1;
  if (!typing && index >= 0 && index < viewKeys.length) {
    state.view = viewKeys[index];
    render();
    void loadView(state.view);
  }
  if (typing) return;
  if (event.key === "r") void loadView(state.view);
  if (event.key === "f" && state.view === "skills" && state.selected.skills) void toggleFavorite(state.selected.skills);
  if (event.key === "/") {
    event.preventDefault();
    document.getElementById("query")?.focus();
  }
});

render();
void loadView("skills").then(() => loadView("mcp")).then(() => loadView("agents"));
