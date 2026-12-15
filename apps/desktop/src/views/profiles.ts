import type { Profile } from "../engine";
import { applyImpact, applyProfile, duplicateProfile, loadProfiles, state } from "../engine";
import { chip, chipRow } from "../ui/chips";
import { emptyBlock } from "../ui/empty";
import { bytesTokens, esc, folders, human } from "../ui/format";
import { hair, kv, label } from "../ui/inspector";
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

// The detail is a route variant of this view, not a separate rail item.
function detail(profile: Profile): string {
  const scopeOf = (names: string[]): string => {
    const known = new Map(state.skills.map((s) => [s.name, s.scope] as const));
    const counts = new Map<string, number>();
    for (const name of names) {
      const scope = known.get(name) ?? "missing";
      counts.set(scope, (counts.get(scope) ?? 0) + 1);
    }
    return [...counts.entries()].map(([scope, n]) => `${n} ${scope}`).join(" · ") || "none";
  };
  const catalog = state.skills.filter((s) => [...profile.global, ...profile.project].includes(s.name))
    .reduce((sum, s) => sum + s.bytes, 0);
  const included = [...profile.global.map((name) => [name, "global"] as const), ...profile.project.map((name) => [name, "project"] as const)];
  const applied = profile.name === state.activeProfile;
  return `<div class="toolbar"><button class="pill" id="profile-back">← Profiles</button><h1>${esc(profile.name)}</h1><span class="counts">${profile.global.length} global · ${profile.project.length} project · ${profile.mcp.length} mcp</span></div>
    <div class="stats">
      <div class="stat"><span class="label">skills</span><span class="value">${skillCount(profile)}</span><span class="hint">included in this profile</span></div>
      <div class="stat"><span class="label">global</span><span class="value">${profile.global.length}</span><span class="hint">${scopeOf(profile.global)}</span></div>
      <div class="stat"><span class="label">project</span><span class="value">${profile.project.length}</span><span class="hint">${scopeOf(profile.project)}</span></div>
      <div class="stat"><span class="label">catalog</span><span class="value">${human(catalog)}</span><span class="hint">tokens when loaded</span></div>
    </div>
    <div class="list">${tableHead("phead", ["skill", "scope", "folders", "cost"])}<div class="rows">${included.map(([name, scope]) => {
      const skill = state.skills.find((s) => s.name === name);
      return tableRow("prow", [
        `<span class="pname">${esc(name)}</span>`,
        `<span class="pdesc">${scope}</span>`,
        `<span class="pcount">${skill ? `${folders(skill)} folder${folders(skill) === 1 ? "" : "s"}` : "missing"}</span>`,
        `<span class="pmcp">${skill ? human(bytesTokens(skill.bytes)) : "—"}</span>`,
      ], "");
    }).join("")}</div></div>
    <aside class="insp">
      ${label("profile")}
      <h2>${esc(profile.name)}</h2>
      ${chipRow([chip(applied ? "applied" : "idle", applied ? "accent" : "plain"), chip(`${skillCount(profile)} skills`), chip(`${profile.mcp.length} mcp`)])}
      ${profile.description ? `<p class="hint">${esc(profile.description)}</p>` : ""}
      ${hair()}
      ${kv("file", `${profile.name}.json`)}
      ${kv("saved", profile.updatedAt ? new Date(profile.updatedAt * 1000).toLocaleString() : "unknown")}
      ${kv("distinct skills", String(profile.skills ?? included.length))}
      ${hair()}
      ${label(`included · ${included.length}`)}
      ${included.length === 0 ? '<p class="hint">No skills included.</p>' : `<div class="insp-list">${included.slice(0, LIST_LIMIT).map(([name]) => `<div class="folder"><span class="m">·</span><span class="p">${esc(name)}</span><span class="k">skill</span></div>`).join("")}${included.length > LIST_LIMIT ? `<div class="folder"><span class="m">·</span><span class="p">${included.length - LIST_LIMIT} more</span><span class="k">skill</span></div>` : ""}</div>`}
      ${profile.mcp.length > 0 ? `${label("mcp")}${rows(profile.mcp, "server")}` : ""}
      <p class="hint">Apply to project leaves global untouched. Apply with global replaces the global on-list.</p>
      <p class="hint">Dates are not recorded by the engine yet, so this screen shows content only.</p>
      <div class="spacer"></div>
      <div class="insp-actions">
        <button class="pill" id="edit-profile" data-name="${esc(profile.name)}" data-tone="brand" style="justify-content:center">Edit</button>
        <button class="pill" id="detail-apply" data-name="${esc(profile.name)}" style="justify-content:center">Apply to project</button>
        <button class="pill" id="detail-apply-global" data-name="${esc(profile.name)}" style="justify-content:center">Apply with global</button>
      </div>
    </aside>`;
}

export function render(): string {
  const applied = state.profiles.find((p) => p.name === state.activeProfile);
  const selected = state.profiles.find((p) => p.name === state.selected.profiles) ?? applied;
  if (state.profileDetail && selected) return detail(selected);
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
    <p class="hint">Apply to project writes the project list and leaves global untouched. Apply with global also replaces the global on-list, so skills not in this profile turn off. Library skills are never deleted.</p>
    <div class="insp-actions">
      <button class="pill" id="edit-profile" data-name="${esc(selected.name)}" data-tone="brand" style="justify-content:center">Edit</button>
      <button class="pill" id="apply-profile" data-name="${esc(selected.name)}" style="justify-content:center">Apply to project</button>
      <button class="pill" id="apply-profile-global" data-name="${esc(selected.name)}" style="justify-content:center">Apply with global</button>
      <button class="pill" id="duplicate-profile" data-name="${esc(selected.name)}" style="justify-content:center">Duplicate</button>
    </div>`
    : `<p class="hint">No profiles yet. Save one from the engine or duplicate an existing one.</p>`;

  const totalSkills = state.profiles.reduce((sum, p) => sum + skillCount(p), 0);
  const totalMcp = state.profiles.reduce((sum, p) => sum + p.mcp.length, 0);
  return `<div class="toolbar"><h1>Profiles</h1><span class="counts"><b>${state.profiles.length} saved</b> ${applied ? `· ${esc(applied.name)} applied` : "· none applied"}</span><span class="spacer"></span><button class="pill" id="new-profile">New profile</button></div>
    <div class="stats">
      <div class="stat"><span class="label">profiles</span><span class="value">${state.profiles.length}</span><span class="hint">saved selections</span></div>
      <div class="stat"><span class="label">applied</span><span class="value">${applied ? 1 : 0}</span><span class="hint">${applied ? esc(applied.name) : "none yet"}</span></div>
      <div class="stat"><span class="label">skills covered</span><span class="value">${totalSkills}</span><span class="hint">across all profiles</span></div>
      <div class="stat"><span class="label">mcp servers</span><span class="value">${totalMcp}</span><span class="hint">pinned by a profile</span></div>
    </div>
    <div class="list">${tableHead("phead", ["profile", "description", "skills", "mcp"])}<div class="rows">${state.profiles.length === 0 ? emptyBlock("No profiles yet.", "Save one from the editor, or duplicate an existing profile.") : body}</div></div>
    <aside class="insp">${insp}</aside>`;
}

export function visibleNames(): string[] {
  const applied = state.profiles.find((p) => p.name === state.activeProfile);
  const rest = state.profiles.filter((p) => p.name !== state.activeProfile);
  return [...(applied ? [applied.name] : []), ...rest.map((p) => p.name)];
}

export async function apply(name: string, includeGlobal = false): Promise<void> {
  try {
    const res = await applyProfile(name, includeGlobal);
    state.notice = `${res.profile} applied to ${res.repo ?? "no repo"}${includeGlobal ? " with global" : " (project only)"}`;
    state.error = res.warning ?? "";
  } catch (err) {
    state.error = String(err);
  }
  await loadProfiles();
}

export function impact(name: string): string {
  return applyImpact(name);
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
