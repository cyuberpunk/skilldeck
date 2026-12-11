import type { Profile } from "../engine";
import { applyProfile, duplicateProfile, loadProfiles, state } from "../engine";
import { chip, chipRow } from "../ui/chips";
import { esc } from "../ui/format";
import { hair, label } from "../ui/inspector";
import { tableHead, tableRow } from "../ui/table";

export async function load(): Promise<void> {
  await loadProfiles();
}

const LIST_LIMIT = 6;

function skillCount(profile: Profile): number {
  return profile.global.length + profile.project.length;
}

// A profile can hold dozens of skills; the inspector shows the first few and
// the tail count so the actions below stay on screen.
function rows(items: string[], unit: string): string {
  const shown = items.slice(0, LIST_LIMIT)
    .map((name) => `<div class="folder"><span class="m">·</span><span class="p">${esc(name)}</span><span class="k">${unit}</span></div>`)
    .join("");
  const rest = items.length - LIST_LIMIT;
  const tail = rest > 0 ? `<div class="folder"><span class="m">·</span><span class="p">${rest} more</span><span class="k">${unit}</span></div>` : "";
  return `<div class="insp-list">${shown}${tail}</div>`;
}

export function render(): string {
  const applied = state.profiles.find((p) => p.name === state.activeProfile);
  const selected = state.profiles.find((p) => p.name === state.selected.profiles) ?? applied;
  const groups: Array<{ title: string; items: Profile[] }> = [
    { title: "applied", items: applied ? [applied] : [] },
    { title: "saved", items: state.profiles.filter((p) => p.name !== state.activeProfile) },
  ];
  const body = groups.filter((g) => g.items.length > 0).map((group) => {
    const head = `<div class="section"><span class="path">${esc(group.title)}</span><span class="meta">${group.items.length} profiles</span></div>`;
    const rows = group.items.map((p) => tableRow("prow", [
      `<span class="pname">${esc(p.name)}</span>`,
      `<span class="pdesc">${esc(p.description || "no description")}</span>`,
      `<span class="pcount">${p.global.length} global · ${p.project.length} project</span>`,
      `<span class="pmcp">${p.mcp.length} mcp</span>`,
    ], `data-select="profiles" data-name="${esc(p.name)}" data-selected="${p.name === selected?.name}"`)).join("");
    return `<div class="group">${head}${rows}</div>`;
  }).join("");

  const insp = selected ? `
    ${label("inspector")}
    <h2>${esc(selected.name)}</h2>
    ${chipRow([
      chip(selected.name === state.activeProfile ? "applied" : "idle", selected.name === state.activeProfile ? "accent" : "plain"),
      chip(`${skillCount(selected)} skills`),
      chip(`${selected.mcp.length} mcp`),
    ])}
    ${selected.description ? `<p class="hint">${esc(selected.description)}</p>` : ""}
    ${hair()}
    ${label(`global · ${selected.global.length}`)}
    ${selected.global.length === 0 ? '<p class="hint">No global skills.</p>' : rows(selected.global, "skill")}
    ${label(`project · ${selected.project.length}`)}
    ${selected.project.length === 0 ? '<p class="hint">No project skills.</p>' : rows(selected.project, "skill")}
    ${selected.mcp.length > 0 ? `${label("mcp")}${rows(selected.mcp, "server")}` : ""}
    <p class="hint">Applying writes the global list into every agent root and the project list into the repo the app runs in. Library skills are never deleted.</p>
    <div class="insp-actions">
      <button class="pill" id="apply-profile" data-name="${esc(selected.name)}" style="justify-content:center">Apply to project</button>
      <button class="pill" id="duplicate-profile" data-name="${esc(selected.name)}" style="justify-content:center">Duplicate</button>
    </div>`
    : `<p class="hint">No profiles yet. Save one from the engine or duplicate an existing one.</p>`;

  const totalSkills = state.profiles.reduce((sum, p) => sum + skillCount(p), 0);
  const totalMcp = state.profiles.reduce((sum, p) => sum + p.mcp.length, 0);
  return `<div class="toolbar"><h1>Profiles</h1><span class="counts"><b>${state.profiles.length} saved</b> ${applied ? `· ${esc(applied.name)} applied` : "· none applied"}</span></div>
    <div class="stats">
      <div class="stat"><span class="label">profiles</span><span class="value">${state.profiles.length}</span><span class="hint">saved selections</span></div>
      <div class="stat"><span class="label">applied</span><span class="value">${applied ? 1 : 0}</span><span class="hint">${applied ? esc(applied.name) : "none yet"}</span></div>
      <div class="stat"><span class="label">skills covered</span><span class="value">${totalSkills}</span><span class="hint">across all profiles</span></div>
      <div class="stat"><span class="label">mcp servers</span><span class="value">${totalMcp}</span><span class="hint">pinned by a profile</span></div>
    </div>
    <div class="list">${tableHead("phead", ["profile", "description", "skills", "mcp"])}<div class="rows">${body}</div></div>
    <aside class="insp">${insp}</aside>`;
}

export async function apply(name: string): Promise<void> {
  try {
    const res = await applyProfile(name);
    state.notice = `${res.profile} applied to ${res.repo ?? "no repo"}`;
  } catch (err) {
    state.error = String(err);
  }
  await loadProfiles();
}

export async function duplicate(name: string, newName: string): Promise<void> {
  try {
    await duplicateProfile(name, newName);
    state.notice = `${newName} created from ${name}`;
    state.selected.profiles = newName;
  } catch (err) {
    state.error = String(err);
  }
  await loadProfiles();
}
