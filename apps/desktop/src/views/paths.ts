import type { ConfigData } from "../engine";
import { configRead, configWrite, openPath, state } from "../engine";
import { esc } from "../ui/format";
import { hair, kv, label } from "../ui/inspector";

type Scope = "global" | "project";

// The engine owns the file; this screen mirrors the last read, plus what was
// typed, so a refused add keeps the field filled after a re-render.
let data: ConfigData = { path: "", global: [], project: [], problems: [] };
const drafts: Record<Scope, string> = { global: "", project: "" };

export async function load(): Promise<void> {
  data = await configRead();
}

function refusal(entry: string): string | null {
  if (entry.length === 0) return "A path is required before adding it.";
  if (entry.startsWith("/")) return "A path must be relative, so it cannot start with a slash.";
  if (entry.startsWith("~")) return "A path must be relative, so it cannot start with a tilde.";
  if (entry.includes("..")) return "A path must stay inside the home or the repo, so it cannot contain a parent reference.";
  return null;
}

function note(written: ConfigData["write"], scope: Scope, entry: string): void {
  if (!written) return;
  state.notice = written.change === "unchanged"
    ? entry + " is already listed as a " + scope + " root, so nothing changed."
    : entry + " " + written.change + " as a " + scope + " root.";
}

export async function add(scope: "global" | "project", entry: string): Promise<boolean> {
  drafts[scope] = entry;
  const value = entry.trim();
  const problem = refusal(value);
  if (problem) {
    state.error = problem;
    return false;
  }
  state.error = "";
  try {
    const written = await configWrite("add", scope, value);
    note(written.write, scope, written.write?.entry ?? value);
    drafts[scope] = "";
    await load();
    return true;
  } catch (err) {
    state.error = String(err);
    return false;
  }
}

// The config file lives next to the read model; opening it is an OS action.
export async function openConfig(): Promise<void> {
  try {
    await openPath(data?.path ?? "");
    state.notice = `opened ${data?.path ?? ""}`;
  } catch (err) {
    state.error = String(err);
  }
}

export async function remove(scope: "global" | "project", entry: string): Promise<void> {
  state.error = "";
  try {
    const written = await configWrite("remove", scope, entry);
    state.notice = (written.write?.entry ?? entry) + " removed from " + scope + " roots.";
    await load();
  } catch (err) {
    state.error = String(err);
  }
}

function entryRow(scope: Scope, entry: string): string {
  // The .row grid has four columns, so the scope labels the path as well.
  return `<div class="row"><span class="meta">·</span><span class="path">${esc(entry)}</span><span class="meta">${scope}</span><button class="pill" data-remove="${esc(entry)}" data-scope="${scope}">remove</button></div>`;
}

function addRow(scope: Scope): string {
  return `<div class="edit-form"><div class="edit-row"><input class="edit-input" id="add-${scope}" value="${esc(drafts[scope])}" placeholder="relative path, e.g. .myskills/skills" autocomplete="off" spellcheck="false"><button class="pill" id="add-${scope}-submit">Add</button></div></div>`;
}

function group(scope: Scope): string {
  const entries = scope === "global" ? data.global : data.project;
  const count = entries.length === 1 ? "1 entry" : entries.length + " entries";
  const head = `<div class="section"><span class="path">${scope} roots</span><span class="meta">${count}</span></div>`;
  return `<div class="group">${head}${entries.map((entry) => entryRow(scope, entry)).join("")}${addRow(scope)}</div>`;
}

function ignored(): string {
  if (data.problems.length === 0) return "";
  const items = data.problems
    .map((problem) => `<div class="folder"><span class="m">·</span><span class="p">${esc(problem)}</span><span class="k">ignored</span></div>`)
    .join("");
  return `<p class="hint">Ignored by the engine. These entries stay in the file untouched until you fix them there.</p><div class="insp-list">${items}</div>`;
}

function inspector(): string {
  const file = data.path.length > 0 ? esc(data.path) : "not created yet";
  return `<aside class="insp">
    ${label("config")}
    ${kv("file", file)}
    ${hair()}
    ${label("rules")}
    <div class="insp-list">
      <div class="folder"><span class="m">·</span><span class="p">relative paths only, no leading slash, no tilde</span></div>
      <div class="folder"><span class="m">·</span><span class="p">no parent reference in the path</span></div>
      <div class="folder"><span class="m">·</span><span class="p">a duplicate add is reported as unchanged</span></div>
      <div class="folder"><span class="m">·</span><span class="p">removing a path that is not listed fails</span></div>
    </div>
    ${hair()}
    <p class="hint">Entries the engine ignores stay in the file untouched. This screen only adds and removes the paths it lists.</p>
  </aside>`;
}

export function render(): string {
  const empty = data.global.length === 0 && data.project.length === 0 && data.problems.length === 0;
  const blank = `<div class="empty">No custom paths yet. The config file does not exist until the first save, which creates it with mode 0600.</div>`;
  const toolbar = `<div class="toolbar"><button class="pill" data-back="agents">← Agents</button><h1>Custom paths</h1><span class="counts"><b>${data.global.length} global</b> · ${data.project.length} project</span><span class="spacer"></span><button class="pill" id="show-config">Show config</button></div>`;
  return `${toolbar}
    <div class="list"><div class="rows">${empty ? blank : ""}${group("global")}${group("project")}${ignored()}</div></div>
    ${inspector()}`;
}
