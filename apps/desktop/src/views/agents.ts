import { copyPath, loadAgents, openPath, state } from "../engine";
import { chip, chipRow } from "../ui/chips";
import { emptyBlock } from "../ui/empty";
import { icon } from "../ui/icons";
import { esc } from "../ui/format";
import { hair, kv, label } from "../ui/inspector";
import { tableHead, tableRow } from "../ui/table";

export async function load(): Promise<void> {
  await loadAgents();
}

export async function openDir(path: string): Promise<void> {
  try {
    await openPath(path);
    state.notice = `opened ${path}`;
  } catch (err) {
    state.error = String(err);
  }
}

export async function copy(path: string): Promise<void> {
  try {
    await copyPath(path);
    state.notice = `copied ${path}`;
  } catch (err) {
    state.error = String(err);
  }
}

export function render(): string {
  const selected = state.agents.find((a) => a.key === state.selected.agents);
  const shared = state.agents.filter((a) => a.globalPath === ".agents/skills");
  const withMcp = state.agents.filter((a) => a.mcp > 0);
  const rows = sortedAgents();
  const body = rows.map((a) => tableRow("agent", [
    `<span class="aname">${esc(a.name)}</span>`,
    `<span class="kind">${esc(a.manager || "cli")}</span>`,
    `<span class="skills">${a.skills}</span>`,
    `<span class="mcp">${a.mcp}</span>`,
  ], `data-select="agents" data-name="${esc(a.key)}" data-selected="${a.key === state.selected.agents}"`)).join("");

  // Prefer an absolute path: the config dir, then a real skill root, then the
  // repo relative root, so Open dir never launches Finder on a relative path.
  const dir = selected ? (selected.home || selected.skillRoots[0] || selected.projectPath) : "";
  const insp = selected ? `
    ${label("inspector")}
    <h2>${esc(selected.name)}</h2>
    ${chipRow([
      chip("detected", "accent"),
      selected.version ? chip(esc(selected.version)) : "",
      selected.manager ? chip(esc(selected.manager)) : "",
    ])}
    ${hair()}
    ${kv("binary", esc(selected.binary) || "not on PATH")}
    ${kv("config dir", esc(selected.home) || "none")}
    ${kv("project root", esc(selected.projectPath))}
    ${kv("global root", esc(selected.globalPath))}
    ${hair()}
    ${label(`reads · ${selected.skillRoots.length}`)}
    ${selected.skillRoots.length === 0
      ? '<p class="hint">No skill roots recorded.</p>'
      : `<div class="insp-list">${selected.skillRoots.slice(0, 6).map((root) => `<div class="folder"><span class="m">${icon("folder", 12)}</span><span class="p">${esc(root)}</span><span class="k">root</span></div>`).join("")}${selected.skillRoots.length > 6 ? `<div class="folder"><span class="m">${icon("folder", 12)}</span><span class="p">${selected.skillRoots.length - 6} more</span><span class="k">root</span></div>` : ""}</div>`}
    <p class="hint">An agent counts as installed when its binary is on PATH or its config folder exists. A repo folder alone does not count.</p>
    <div class="insp-actions">
      <button class="pill" id="open-agent-dir" data-path="${esc(dir)}" style="justify-content:center">Open dir</button>
      <button class="pill" id="copy-agent-path" data-path="${esc(dir)}" style="justify-content:center">Copy path</button>
    </div>`
    : `<p class="hint">Select an agent.</p>`;

  return `<div class="toolbar"><h1>Agents</h1><span class="counts"><b>${state.agents.length} detected</b> · ${shared.length} read the shared root</span><span class="spacer"></span><button class="pill" id="open-access">Use from an agent</button><button class="pill" id="open-paths">Custom paths</button></div>
    <div class="stats">
      <div class="stat"><span class="label">detected</span><span class="value">${state.agents.length}</span><span class="hint">binary or config dir</span></div>
      <div class="stat"><span class="label">skill folders</span><span class="value">${state.agents.length}</span><span class="hint">one per agent</span></div>
      <div class="stat"><span class="label">shared readers</span><span class="value">${shared.length}</span><span class="hint">read .agents/skills</span></div>
      <div class="stat"><span class="label">with mcp</span><span class="value">${withMcp.length}</span><span class="hint">agents holding servers</span></div>
    </div>
    <div class="list">${tableHead("agent-head", ["agent", "kind", "skills", "mcp"])}<div class="rows">${state.agents.length === 0 ? emptyBlock("No agents detected.", "Install an agent or create its config folder, then press r.") : body}</div></div>
    <aside class="insp">${insp}</aside>`;
}

function sortedAgents() {
  return [...state.agents].sort((a, b) => a.name.localeCompare(b.name));
}

export function visibleNames(): string[] {
  return sortedAgents().map((a) => a.key);
}
