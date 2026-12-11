import type { Skill } from "../engine";
import { engine, loadSkills, scopeMark, sortedSkills, state } from "../engine";
import { bytesTokens, esc, folders, human } from "../ui/format";

export async function load(): Promise<void> {
  await loadSkills();
}

// ---------------------------------------------------------------- skills

export function render(): string {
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

export async function toggleFavorite(name: string): Promise<void> {
  const skill = state.skills.find((s) => s.name === name);
  try {
    await engine(["favorite", name, skill?.favorite ? "off" : "on"]);
  } catch (err) {
    state.error = String(err);
  }
  await loadSkills();
}
