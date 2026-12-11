import { loadAgents, state } from "../engine";
import { esc } from "../ui/format";

export async function load(): Promise<void> {
  await loadAgents();
}

// ---------------------------------------------------------------- agents

export function render(): string {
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
