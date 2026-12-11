import { invoke } from "@tauri-apps/api/core";
import "./styles/tokens.css";
import "./styles/app.css";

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

type State = {
  skills: Skill[];
  selected: string;
  query: string;
  theme: "dark" | "light";
  error: string;
};

const state: State = {
  skills: [],
  selected: "",
  query: "",
  theme: (localStorage.getItem("skilldeck-theme") as State["theme"]) || "dark",
  error: "",
};

const root = document.getElementById("app")!;

const scopeRank: Record<string, number> = {
  both: 0,
  global: 1,
  project: 2,
  off: 3,
  pool: 4,
  orphan: 5,
  archived: 6,
  broken: 7,
};

const scopeMark: Record<string, string> = {
  both: "◉",
  global: "●",
  project: "○",
  off: "·",
  pool: "◇",
  broken: "✕",
};

function folders(skill: Skill): number {
  return new Set([...skill.global, ...skill.project]).size;
}

function tokens(bytes: number): number {
  return Math.round(bytes / 4);
}

function human(n: number): string {
  if (n >= 1_000_000) return (n / 1_000_000).toFixed(1) + "m";
  if (n >= 1000) return (n / 1000).toFixed(1) + "k";
  return String(n);
}

function visibleSkills(): Skill[] {
  const q = state.query.toLowerCase();
  return [...state.skills]
    .filter((s) => (q ? s.name.toLowerCase().includes(q) : true))
    .sort((a, b) => {
      const ra = scopeRank[a.scope] ?? 9;
      const rb = scopeRank[b.scope] ?? 9;
      return ra === rb ? a.name.localeCompare(b.name) : ra - rb;
    });
}

async function load(): Promise<void> {
  try {
    const raw = await invoke<string>("engine", { args: ["scan", "--json"] });
    state.skills = JSON.parse(raw) as Skill[];
    state.error = "";
    if (!state.selected && state.skills.length > 0) {
      state.selected = visibleSkills()[0]?.name ?? "";
    }
  } catch (err) {
    state.error = String(err);
  }
  render();
}

async function toggleFavorite(name: string): Promise<void> {
  const skill = state.skills.find((s) => s.name === name);
  const on = !(skill?.favorite ?? false);
  try {
    await invoke<string>("engine", { args: ["favorite", name, on ? "on" : "off"] });
  } catch (err) {
    state.error = String(err);
  }
  await load();
}

function applyTheme(): void {
  document.documentElement.dataset.doopTheme = state.theme;
  localStorage.setItem("skilldeck-theme", state.theme);
}

function esc(value: string): string {
  return value.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function render(): void {
  applyTheme();
  const rows = visibleSkills();
  const on = state.skills.filter((s) => s.loaded).length;
  const off = state.skills.length - on;
  const favorites = state.skills.filter((s) => s.favorite).length;
  const selected = state.skills.find((s) => s.name === state.selected);

  const groups = new Map<string, Skill[]>();
  for (const s of rows) {
    const list = groups.get(s.scope) ?? [];
    list.push(s);
    groups.set(s.scope, list);
  }

  const railLegend = ["both", "global", "project", "pool", "off", "broken"]
    .map((scope) => {
      const n = state.skills.filter((s) => s.scope === scope).length;
      const color = `var(--color-scope-${scope === "broken" ? "broken" : scope === "pool" ? "pool" : scope === "off" ? "off" : scope})`;
      return `<div class="legend"><span class="mark" style="color:${color}">${scopeMark[scope] ?? "·"}</span><span class="label">${scope}</span><span class="count">${n}</span></div>`;
    })
    .join("");

  const listHtml = rows.length === 0
    ? `<div class="empty">No skills yet. Run skilldeck import in a terminal, or press R to rescan.</div>`
    : [...groups.entries()]
        .map(([scope, items]) => {
          const total = items.reduce((sum, s) => sum + tokens(s.bytes), 0);
          const heading = `<div class="section"><span class="path">${esc(scope)}</span><span class="meta">${items.length} skills · ${human(total)} tok</span></div>`;
          const body = items
            .map((s) => {
              const mark = s.scope === "both" ? "both" : folders(s) === 1 ? "link" : "";
              return `<button class="row" data-name="${esc(s.name)}" data-selected="${s.name === state.selected}">` +
                `<span class="mark ${mark}">${s.favorite ? `<span class="star">★</span>` : scopeMark[s.scope] ?? ""}</span>` +
                `<span class="name">${esc(s.name)}</span>` +
                `<span class="where">${folders(s)} folder${folders(s) === 1 ? "" : "s"}</span>` +
                `<span class="cost">${human(tokens(s.bytes))}</span>` +
                `</button>`;
            })
            .join("");
          return `<div class="group">${heading}${body}</div>`;
        })
        .join("");

  const insp = selected
    ? `
      <p class="insp-label">inspector</p>
      <h2>${esc(selected.name)}</h2>
      <div class="chips"><span class="chip accent">${esc(selected.scope)}</span>${selected.owner ? `<span class="chip">${esc(selected.owner)}</span>` : ""}${selected.favorite ? '<span class="chip accent">favorite</span>' : ""}</div>
      <div class="hair"></div>
      <div class="kv"><span class="k">catalog, per session</span><span class="v">${human(tokens(selected.bytes))} tok</span></div>
      <div class="kv"><span class="k">folders</span><span class="v">${folders(selected)}</span></div>
      ${selected.tags.length > 0 ? `<div class="kv"><span class="k">tags</span><span class="v">${selected.tags.map(esc).join(", ")}</span></div>` : ""}
      <div class="hair"></div>
      <p class="insp-label">linked in</p>
      ${[...selected.project, ...selected.global].map((root) => `<div class="folder"><span class="m">▣</span><span class="p">${esc(root)}</span><span class="k">dir</span></div>`).join("") || '<p class="hint">Not linked anywhere. The library copy is idle.</p>'}
      <p class="hint">Folders are agent skill roots. Toggling one off leaves the library copy in place.</p>
      <div class="spacer"></div>
      <button class="pill" id="favorite" style="justify-content:center">${selected.favorite ? "Remove favorite" : "Mark favorite"}</button>
    `
    : `<p class="hint">Select a skill to inspect it.</p>`;

  root.innerHTML = `
    <div class="win">
      <header class="chrome" data-tauri-drag-region>
        <div class="brand"><span class="brand-mark">sd</span><span class="brand-name">skilldeck</span></div>
        <div class="ctx"><b>scope</b> all roots</div>
        <div class="chrome-right">
          <button class="pill" id="theme">${state.theme === "dark" ? "light mode" : "dark mode"}</button>
          <button class="pill" id="reload">rescan</button>
        </div>
      </header>
      <div class="body">
        <aside class="rail">
          <div class="rail-scroll">
            <p class="rail-label">views</p>
            <button class="nav" data-active="true"><span class="label">Skills</span><span class="count">${on}/${state.skills.length}</span></button>
            <button class="nav"><span class="label">Profiles</span><span class="count">—</span></button>
            <button class="nav"><span class="label">MCP</span><span class="count">—</span></button>
            <button class="nav"><span class="label">Usage</span><span class="count">—</span></button>
            <button class="nav"><span class="label">Versions</span><span class="count">—</span></button>
            <button class="nav"><span class="label">Agents</span><span class="count">—</span></button>
            <p class="rail-label gap">scope</p>
            ${railLegend}
          </div>
          <div class="rail-foot">library ~/.agents/library/skills</div>
        </aside>
        <section class="main">
          <div class="toolbar">
            <h1>Skills</h1>
            <span class="counts"><b>${on} on</b> · ${off} off</span>
            <span class="spacer"></span>
            <label class="search"><input id="query" placeholder="Search skills" value="${esc(state.query)}"><kbd>/</kbd></label>
          </div>
          <div class="stats">
            <div class="stat"><span class="label">skills</span><span class="value">${state.skills.length}</span><span class="hint">in the library</span></div>
            <div class="stat"><span class="label">loading</span><span class="value">${on}</span><span class="hint">linked into agent roots</span></div>
            <div class="stat"><span class="label">favorites</span><span class="value">${favorites}</span><span class="hint">marked, no link change</span></div>
            <div class="stat"><span class="label">catalog</span><span class="value">${human(state.skills.reduce((sum, s) => sum + tokens(s.bytes), 0))}</span><span class="hint">tokens per session</span></div>
          </div>
          <div class="list">
            <div class="list-head"><span></span><span>skill</span><span>folders</span><span>cost</span></div>
            <div class="rows">${listHtml}</div>
          </div>
        </section>
        <aside class="insp">${insp}</aside>
      </div>
      <footer class="status"><span><kbd>↑↓</kbd>select</span><span><kbd>enter</kbd>inspect</span><span><kbd>f</kbd>favorite</span><span><kbd>r</kbd>rescan</span><span class="spacer"></span><span>${state.error ? esc(state.error) : "engine connected"}</span></footer>
    </div>`;

  document.getElementById("theme")?.addEventListener("click", () => {
    state.theme = state.theme === "dark" ? "light" : "dark";
    render();
  });
  document.getElementById("reload")?.addEventListener("click", () => void load());
  document.getElementById("query")?.addEventListener("input", (event) => {
    state.query = (event.target as HTMLInputElement).value;
    render();
    const input = document.getElementById("query") as HTMLInputElement | null;
    input?.focus();
    input?.setSelectionRange(input.value.length, input.value.length);
  });
  root.querySelectorAll<HTMLElement>(".row").forEach((row) => {
    row.addEventListener("click", () => {
      state.selected = row.dataset.name ?? "";
      render();
    });
  });
  document.getElementById("favorite")?.addEventListener("click", () => {
    if (selected) void toggleFavorite(selected.name);
  });
}

document.addEventListener("keydown", (event) => {
  if (event.key === "r" && !(event.target instanceof HTMLInputElement)) {
    void load();
  }
  if (event.key === "/" && !(event.target instanceof HTMLInputElement)) {
    event.preventDefault();
    document.getElementById("query")?.focus();
  }
  if (event.key === "f" && !(event.target instanceof HTMLInputElement) && state.selected) {
    void toggleFavorite(state.selected);
  }
});

render();
void load();
