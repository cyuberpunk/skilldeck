import type { Skill } from "../engine";
import { loadProfiles, loadSkills, saveProfile, state } from "../engine";
import { checkboxRow } from "../ui/checkbox";
import { chip, chipRow } from "../ui/chips";
import { bytesTokens, esc, human } from "../ui/format";
import { hair, kv, label } from "../ui/inspector";

type Scope = "global" | "project";

type Draft = {
  name: string;
  description: string;
  global: string[];
  project: string[];
  mcp: string[];
};

// The draft belongs to this view; the engine only sees it on save.
let draft: Draft = emptyDraft();
let baseline = JSON.stringify(draft);
let openName = "";
let filter = "";

function emptyDraft(): Draft {
  return { name: "", description: "", global: [], project: [], mcp: [] };
}

export async function load(): Promise<void> {
  // Profiles carry the active name, so loadProfiles covers both.
  await loadSkills();
  await loadProfiles();
}

export function start(name?: string): void {
  const profile = name ? state.profiles.find((p) => p.name === name) : undefined;
  openName = profile?.name ?? "";
  draft = profile
    ? {
        name: profile.name,
        description: profile.description,
        global: [...profile.global],
        project: [...profile.project],
        mcp: [...profile.mcp],
      }
    : emptyDraft();
  baseline = JSON.stringify(draft);
  filter = "";
  state.error = "";
  if (profile) state.selected.profiles = profile.name;
}

export function setName(value: string): void {
  draft.name = value;
}

export function setDescription(value: string): void {
  draft.description = value;
}

export function setFilter(value: string): void {
  filter = value;
}

export function toggle(name: string, scope: Scope): void {
  const list = scope === "global" ? draft.global : draft.project;
  const at = list.indexOf(name);
  if (at >= 0) list.splice(at, 1);
  else list.push(name);
}

const NAME_RULE = /^[a-z0-9._-]+$/;

function nameProblem(name: string): string | null {
  if (name.length === 0) return "Profile name is required.";
  if (!NAME_RULE.test(name)) return "Profile name may only use lowercase letters, digits, dots, dashes and underscores.";
  return null;
}

async function persist(name: string): Promise<boolean> {
  try {
    const res = await saveProfile({
      name,
      description: draft.description.trim(),
      global: [...draft.global],
      project: [...draft.project],
      mcp: [...draft.mcp],
    });
    draft.name = name;
    openName = name;
    baseline = JSON.stringify(draft);
    state.error = "";
    state.notice = res.created ? `${res.profile} created` : `${res.profile} saved`;
    state.selected.profiles = res.profile;
    await loadProfiles();
    state.view = "profiles";
    state.profileDetail = true;
    return true;
  } catch (err) {
    state.error = String(err);
    return false;
  }
}

export async function save(): Promise<boolean> {
  const name = draft.name.trim();
  const problem = nameProblem(name);
  if (problem) {
    state.error = problem;
    return false;
  }
  return persist(name);
}

export async function saveAsNew(): Promise<boolean> {
  const name = draft.name.trim();
  const problem = nameProblem(name);
  if (problem) {
    state.error = problem;
    return false;
  }
  if (name === openName) {
    state.error = "Save as new needs a name different from the open profile.";
    return false;
  }
  return persist(name);
}

function query(): string {
  return filter.trim().toLowerCase();
}

function hit(skill: Skill): boolean {
  const q = query();
  if (!q) return true;
  return skill.name.toLowerCase().includes(q)
    || skill.owner.toLowerCase().includes(q)
    || skill.tags.some((tag) => tag.toLowerCase().includes(q));
}

function selectedNames(): string[] {
  return [...new Set([...draft.global, ...draft.project])];
}

function skillTokens(name: string): number {
  const skill = state.skills.find((s) => s.name === name);
  return skill ? bytesTokens(skill.bytes) : 0;
}

function selectedTokens(): number {
  return selectedNames().reduce((sum, name) => sum + skillTokens(name), 0);
}

function libraryTokens(): number {
  return state.skills.reduce((sum, skill) => sum + bytesTokens(skill.bytes), 0);
}

function group(scope: Scope): string {
  // The project pool is a subset of the library, so both scopes can hold one skill.
  const pool = scope === "global" ? state.skills : state.skills.filter((skill) => skill.project.length > 0);
  const items = pool.filter(hit).sort((a, b) => a.name.localeCompare(b.name));
  if (items.length === 0) return "";
  const list = scope === "global" ? draft.global : draft.project;
  const picked = items.filter((skill) => list.includes(skill.name)).length;
  const head = `<div class="section"><span class="path">${scope} skills</span><span class="meta">${picked} of ${items.length} selected</span></div>`;
  const rows = items.map((skill) => checkboxRow({
    name: skill.name,
    label: skill.name,
    hint: human(bytesTokens(skill.bytes)),
    checked: list.includes(skill.name),
    scope,
  })).join("");
  return `<div class="group">${head}${rows}</div>`;
}

function form(): string {
  return `<div class="edit-form">
    <div class="edit-row"><span class="edit-label">name</span><input class="edit-input" id="profile-name" value="${esc(draft.name)}" placeholder="lowercase, no spaces" autocomplete="off" spellcheck="false"></div>
    <div class="edit-row"><span class="edit-label">description</span><input class="edit-input" id="profile-description" value="${esc(draft.description)}" placeholder="What is this profile for?" autocomplete="off"></div>
    <div class="edit-row"><span class="edit-label">filter</span><div class="search"><input id="profile-filter" value="${esc(filter)}" placeholder="Filter skills, tags, collections" autocomplete="off"><kbd>f</kbd></div></div>
  </div>`;
}

function inspector(chosen: number, changed: boolean, catalog: number, saved: number, library: number): string {
  const servers = draft.mcp.length === 0
    ? '<p class="hint">No MCP servers in this profile.</p>'
    : `<div class="insp-list">${draft.mcp.map((name) => `<div class="folder"><span class="m">·</span><span class="p">${esc(name)}</span><span class="k">server</span></div>`).join("")}</div>`;
  return `<aside class="insp">
    ${label("summary")}
    <h2>${esc(draft.name || "untitled profile")}</h2>
    ${chipRow([chip(`${chosen} skills`, "accent"), chip(`${draft.mcp.length} mcp`), chip(changed ? "unsaved" : "saved")])}
    ${hair()}
    ${label("tokens")}
    ${kv("catalog", human(catalog))}
    ${kv("saved", human(saved))}
    ${kv("library", human(library))}
    ${hair()}
    ${label(`mcp servers · ${draft.mcp.length}`)}
    ${servers}
    ${hair()}
    <p class="hint">Saving writes the profile through the engine. Applying it to a project is a separate step.</p>
    <p class="hint">Skills outside this profile stay in the library.</p>
  </aside>`;
}

export function render(): string {
  const chosen = selectedNames();
  const catalog = selectedTokens();
  const library = libraryTokens();
  const saved = Math.max(0, library - catalog);
  const changed = JSON.stringify(draft) !== baseline;
  const picked = state.skills.filter((skill) => chosen.includes(skill.name)).length;
  const groups = [group("project"), group("global")].filter((html) => html.length > 0).join("");
  const body = groups.length > 0
    ? groups
    : `<p class="hint">${state.skills.length === 0 ? "No skills in the library yet." : "No skill matches the filter."}</p>`;
  const unsaved = changed ? '<span class="unsaved">unsaved changes</span>' : "";
  return `<div class="toolbar"><h1>Profile edit</h1><span class="counts"><b>${chosen.length} skills</b> · ${draft.mcp.length} mcp</span>${unsaved}<span class="spacer"></span><button class="pill" id="profile-save-as">Save as new</button><button class="pill" id="profile-save">Save</button></div>
    ${form()}
    <div class="edit-summary"><span>catalog <b>${human(catalog)}</b></span><span>saved <b>${human(saved)}</b></span><span>mcp <b>${draft.mcp.length}</b></span></div>
    <div class="list"><div class="rows">${body}</div><div class="list-tail">${picked} selected, ${state.skills.length - picked} not selected</div></div>
    ${inspector(chosen.length, changed, catalog, saved, library)}`;
}
