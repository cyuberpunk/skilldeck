import type { Skill } from "../engine";
import { adoptFolder, archiveSkill, attachSkill, cleanupSkill, copySkill, detachSkill, engine, loadArchived, loadSkills, openPath, pruneLinks, purgeSkill, sortedSkills, state, unarchiveSkill } from "../engine";
import { chip, chipRow } from "../ui/chips";
import { emptyBlock } from "../ui/empty";
import { icon, scopeIcon } from "../ui/icons";
import { bytesTokens, esc, folders, human } from "../ui/format";
import { hair, kv, label } from "../ui/inspector";
import { tableHead, tableRow } from "../ui/table";

export async function load(): Promise<void> {
  await loadSkills();
  await loadArchived();
}

// ---------------------------------------------------------------- skills

const ROW_LIMIT = 60;

function linkedRoots(skill: Skill): string[] {
  return [...new Set([...skill.project, ...skill.global])];
}

// Roots this skill could live in: the repositories agents use for a project skill,
// the installed agents' global roots for a global one.
function knownRoots(skill: Skill): string[] {
  const found = new Set<string>();
  const project = skill.scope === "project" || skill.scope === "both";
  for (const agent of state.agents) {
    const root = project ? agent.projectPath : agent.globalPath;
    if (root) found.add(root);
  }
  const linked = linkedRoots(skill);
  const rest = [...found].filter((root) => !linked.includes(root)).sort();
  return [...linked, ...rest];
}

// FOLDERS lists every root the skill could live in and how it lives there.
function folderRow(skill: Skill, root: string): string {
  const linked = linkedRoots(skill).includes(root);
  const link = linked && skill.links?.[root] === "link";
  const glyph = link ? icon("link-circle", 12) : icon("folder", 12);
  const kind = linked ? (link ? "link" : "dir") : "off";
  return `<div class="folder"><span class="m">${glyph}</span><span class="p">${esc(root)}</span><span class="k">${kind}</span></div>`;
}

// ACTIVE IN lists every root that could carry the skill, with the switch.
function activeRowFor(skill: Skill, root: string): string {
  const linked = linkedRoots(skill).includes(root);
  const link = linked && skill.links?.[root] === "link";
  const toggle = `<button class="toggle" role="switch" aria-label="toggle ${esc(root)}" data-link-toggle="${esc(root)}" data-on="${linked}" data-link="${link}" aria-checked="${linked}"></button>`;
  return `<div class="folder"><span class="p agent">${esc(rootLabel(root))}</span><span class="k root">${esc(root)}</span>${toggle}</div>`;
}

// The row reads as the agent that owns the root: claude, grok, devin. Agents share
// .agents/skills, so a shared root falls back to its own folder name.
function rootLabel(root: string): string {
  const owners = state.agents.filter((agent) => agent.globalPath === root || agent.projectPath === root);
  if (owners.length === 1) return owners[0].name.split(" ")[0].toLowerCase();
  const parts = root.split("/").filter(Boolean);
  const folder = parts.length > 1 ? parts[parts.length - 2] : parts[0] ?? root;
  return folder.replace(/^\./, "");
}


function groupHeader(key: string, items: Skill[]): string {
  if (key === "") return "";
  const roots = new Map<string, number>();
  const agents = new Set<string>();
  for (const skill of items) {
    for (const root of [...skill.global, ...skill.project]) roots.set(root, (roots.get(root) ?? 0) + 1);
    for (const owner of skill.owners ?? []) if (!owner.includes("/")) agents.add(owner);
  }
  // Project reads as the real path with the agents that carry it; global is one word.
  const repoName = state.scope === "global" ? "" : (state.scope.split("/").filter(Boolean).pop() ?? "");
  // Folder names, not product names, so the header reads like the paths on disk.
  const carrying = [...new Set(items.flatMap((item) => linkedRoots(item)))]
    .map((root) => root.split("/").filter(Boolean)[0]?.replace(/^\./, "") ?? "")
    .filter((name) => name && name !== "agents")
    .sort();
  const projectDir = `/project${repoName ? "/" + esc(repoName) : ""}/${carrying.length ? esc(carrying.join(",")) : "<agents>"}/skills`;
  const dir = key === "project" ? projectDir : key === "global" ? "GLOBAL" : esc(key);
  const total = items.reduce((sum, item) => sum + bytesTokens(item.bytes), 0);
  return `<div class="section"><span class="path">${dir}</span><span class="meta">${items.length} skills · ${human(total)} tok</span></div>`;
}

// Collection groups read as owner/bundle, lower case with dashes for spaces.
function collectionKey(skill: Skill): string {
  const raw = (skill.source || skill.owner || "local").toLowerCase().trim();
  const cleaned = raw.replace(/^https?:\/\/[^/]+\//, "").replace(/\.git$/, "");
  const parts = cleaned.split("/").filter(Boolean);
  const tail = parts.length >= 2 ? parts.slice(-2).join("/") : cleaned;
  return tail.replace(/\s+/g, "-").replace(/[()]/g, "").replace(/-+/g, "-").replace(/^-|-$/g, "") || "local";
}

function segButton(group: string, label: string): string {
  return `<button data-group="${group}" data-on="${state.group === group}">${label}</button>`;
}

export function render(): string {
  const rows = sortedSkills();
  const on = state.skills.filter((s) => s.loaded).length;
  const catalog = state.skills.reduce((sum, s) => sum + bytesTokens(s.bytes), 0);
  const enabledMcp = state.mcp.filter((m) => m.enabled);
  const mcpOn = enabledMcp.length;
  const mcpTokens = enabledMcp.reduce((sum, m) => sum + (m.tokens ?? 0), 0);
  const outdated = state.versions?.counts.outdated ?? 0;
  const sources = state.versions ? Object.keys(state.versions.items).length : 0;
  const broken = state.skills.filter((s) => s.scope === "broken").length;
  const selected = state.skills.find((s) => s.name === state.selected.skills);
  const groups = new Map<string, Skill[]>();
  for (const skill of rows) {
    // Scope mode merges both into the repository group, because both means the skill is global and repo at once.
    // Scope mode has one repository group: both and pool skills live there.
    const scopeKey = skill.scope === "both" || skill.scope === "pool" ? "project" : skill.scope;
    const groupKey = state.group === "flat" ? "" : state.group === "collection" ? collectionKey(skill) : scopeKey;
    groups.set(groupKey, [...(groups.get(groupKey) ?? []), skill]);
  }

  const archivedGroup = state.archived.length === 0 ? "" : `<div class="group archived"><div class="section"><span class="path">archived</span><span class="meta">${state.archived.length} skills · restorable</span></div>${state.archived.map((row) => `<div class="folder archived-row"><span class="m">${scopeIcon("off", 12)}</span><span class="p">${esc(row.name)}</span><span class="k">${chip(row.exists ? "archived" : "missing")}</span><button class="pill" data-archived="enable" data-name="${esc(row.name)}">Enable</button><button class="pill" data-archived="purge" data-name="${esc(row.name)}">Purge</button></div>`).join("")}</div>`;
  const list = rows.length === 0
    ? emptyBlock("No skills yet.", "Import from an agent folder to fill the library, or press r to rescan.")
    : [...groups.entries()].map(([scope, items]) => {
        const head = groupHeader(scope, items);
        const shown = items.slice(0, ROW_LIMIT);
        const body = shown.map((s) => {
          const mark = s.scope === "both" ? "both" : Object.keys(s.links ?? {}).length > 0 ? "link" : "";
          const attrs = `data-select="skills" data-name="${esc(s.name)}" data-selected="${s.name === state.selected.skills}"`;
          const glyph = mark === "both" ? scopeIcon("both", 12) : mark === "link" ? icon("link-circle", 12) : "";
          return tableRow("row", [
            `<span class="name"><span class="mark ${mark}"${mark === "link" ? ' title="linked: this agent folder points at the library copy"' : ""}>${s.favorite ? icon("heart2", 12) : glyph}</span>${esc(s.name)}${s.scope === "pool" ? `<span class="suffix" title="on demand pool: loaded only when invoked">${scopeIcon("pool", 11)}</span>` : ""}</span>`,
            `<span class="where">${folders(s)} folder${folders(s) === 1 ? "" : "s"}</span>`,
            `<span class="cost">${human(bytesTokens(s.bytes))}</span>`,
          ], attrs);
        }).join("") + archivedGroup;
        const rest = items.length - ROW_LIMIT;
        const tail = rest > 0 ? `<p class="list-tail">${rest} more skills in this group</p>` : "";
        const closed = state.collapsed.includes(scope);
        return `<div class="group" data-closed="${closed}">${head}${closed ? "" : body}${closed ? "" : tail}</div>`;
      }).join("");



  const rootPicker = `<div class="edit-form"><label class="label" for="add-root">new skills land in</label><input class="edit-input" id="add-root" value="${esc(addRoot())}"><button class="pill" id="save-add-root">Save root</button></div>`;
  const roots = selected ? knownRoots(selected) : [];
  const linked = selected ? linkedRoots(selected).length : 0;
  const target = selected ? (linkedRoots(selected)[0] ?? "") : "";
  const bodyBytes = selected?.bodyBytes ?? 0;

  const insp = selected ? `
    ${label("inspector")}
    <h2>${esc(selected.name)}</h2>
    ${chipRow([
      chip(esc(selected.scope), "accent"),
      selected.owner ? chip(esc(selected.owner)) : "",
      selected.favorite ? chip("favorite", "accent") : "",
    ])}
    ${hair()}
    ${kv("catalog, per session", `${human(bytesTokens(selected.bytes))} tok`)}
    ${kv("body, only when invoked", `${human(bytesTokens(bodyBytes))} tok`)}
    ${selected.tags.length ? kv("tags", selected.tags.map(esc).join(", ")) : ""}
    ${hair()}
    ${label(`folders · ${linkedRoots(selected).length}`)}
    <div class="insp-list">${linkedRoots(selected).length === 0 ? '<p class="hint">Not linked anywhere yet, library only.</p>' : linkedRoots(selected).map((root) => folderRow(selected, root)).join("")}</div>
    ${label(`active in · ${linked} of ${roots.length}`)}
    <div class="insp-list">${roots.map((root) => activeRowFor(selected, root)).join("")}</div>
    <p class="hint">Toggling links the skill into that folder. Off removes the link, the skill stays in your library.</p>
    ${rootPicker}
    <div class="insp-actions">
      <button class="pill" data-manage="disable">Disable</button>
      <button class="pill" data-manage="adopt" data-root="${esc(adoptTarget())}">Adopt real folder</button>
      <button class="pill" data-manage="copy-link">Copy as link</button>
      <button class="pill" data-manage="copy-folder">Copy as folder</button>
      <button class="pill" data-manage="cleanup">Cleanup</button>
      <button class="pill" data-manage="uninstall">Uninstall</button>
      <button class="pill" id="add-agent-root">Add another agent</button>
      <button class="pill" id="open-skill-folder" data-path="${esc(target)}">${icon("redo-circle", 12)} Open folder</button>
      <button class="pill" id="open-import">Import</button>
    </div>
    <div class="spacer"></div>
    <button class="pill" id="favorite" style="justify-content:center">${selected.favorite ? "Remove favorite" : "Mark favorite"}</button>`
    : `<p class="hint">Select a skill to inspect it.</p>`;

  return `<div class="toolbar"><h1>Skills</h1><span class="counts"><b>${on} on</b> · ${state.skills.length - on} off · ${rows.length} shown</span><span class="spacer"></span><label class="search"><input id="query" placeholder="Search skills, tags, owners" value="${esc(state.query)}"><kbd>/</kbd></label><div class="seg">${segButton("scope", "Scope")}${segButton("collection", "Collection")}${segButton("flat", "Flat")}</div></div>
    <div class="stats">
      <div class="stat"><span class="label">catalog cost</span><span class="value">${human(catalog)}</span><span class="hint">tokens per session start</span></div>
      <div class="stat"><span class="label">mcp schemas</span><span class="value">${human(mcpTokens)}</span><span class="hint">${mcpOn} of ${state.mcp.length} servers on</span></div>
      <div class="stat"><span class="label">agent folders</span><span class="value">${state.agents.length}</span><span class="hint">detected on this machine</span></div>
      <div class="stat"><span class="label">updates</span><span class="value">${outdated}</span><span class="hint">of ${sources} sources checked</span></div>
    </div>
    ${broken > 0 ? `<div class="warn-strip"><span>${broken} skill links point at a missing library copy</span><button class="pill" data-prune="all">Remove dangling links</button></div>` : ""}
    <div class="list">${tableHead("list-head", ["skill", "folders", "cost"])}<div class="rows">${list}</div></div>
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

export async function toggleLink(name: string, root: string, on: boolean, link = true): Promise<void> {
  try {
    const res = on ? await detachSkill(name, root) : await attachSkill(name, root);
    state.notice = res.actions[0] ?? "";
    if (!link && !res.actions.length) {
      state.notice = `${root} is a real folder, not a link, so there is nothing to detach`;
    }
  } catch (err) {
    state.error = String(err);
  }
  await loadSkills();
}

export async function openFolder(path: string): Promise<void> {
  try {
    await openPath(path);
    state.notice = `opened ${path}`;
  } catch (err) {
    state.error = String(err);
  }
}

// ---------------------------------------------------------------- management

const DEFAULT_ROOT = ".agents/skills";

export function addRoot(): string {
  return localStorage.getItem("skilldeck-add-root") ?? DEFAULT_ROOT;
}

export function saveAddRoot(root: string): void {
  localStorage.setItem("skilldeck-add-root", root);
  state.notice = `new skills land in ${root}`;
}

function repoArg(): string | undefined {
  return state.scope === "global" ? undefined : state.scope;
}

export async function disableSkill(name: string): Promise<void> {
  try {
    const res = await archiveSkill(name, repoArg());
    state.notice = `archived ${res.name} to ${res.path}`;
  } catch (err) {
    state.error = String(err);
  }
  await load();
}

export async function enableSkill(name: string): Promise<void> {
  try {
    const res = await unarchiveSkill(name, repoArg());
    const skipped = res.skipped?.length ? ` skipped ${res.skipped.join(", ")}` : "";
    state.notice = `restored ${res.name}${skipped}`;
  } catch (err) {
    state.error = String(err);
  }
  await load();
}

export async function purgeArchived(name: string): Promise<void> {
  try {
    const res = await purgeSkill(name, true);
    state.notice = `purged ${res.name}`;
  } catch (err) {
    state.error = String(err);
  }
  await load();
}

export async function pruneBrokenLinks(): Promise<void> {
  try {
    const res = await pruneLinks();
    state.notice = `removed ${res.count} dangling link${res.count === 1 ? "" : "s"}`;
  } catch (err) {
    state.error = String(err);
  }
  await load();
}

export function adoptTarget(): string {
  const selected = state.skills.find((item) => item.name === state.selected.skills);
  if (!selected) return "";
  return knownRoots(selected).find((root) => selected.links?.[root] !== "link" && linkedRoots(selected).includes(root)) ?? "";
}

export async function adoptRoot(name: string, root: string): Promise<void> {
  try {
    const res = await adoptFolder(name, root);
    state.notice = res.moved ? `adopted ${root} into the library` : `nothing to adopt in ${root}`;
  } catch (err) {
    state.error = String(err);
  }
  await load();
}

export async function copyToRoot(name: string, mode: "link" | "copy"): Promise<void> {
  try {
    await copySkill(name, addRoot(), mode);
    state.notice = `${mode === "copy" ? "copied" : "linked"} ${name} to ${addRoot()}`;
  } catch (err) {
    state.error = String(err);
  }
  await load();
}

export async function cleanupRoots(name: string, apply: boolean): Promise<void> {
  try {
    const res = await cleanupSkill(name, addRoot(), ".", !apply);
    const lines = res.changed.map((change) => `${change.root}: ${change.action}`).join("; ");
    state.notice = `${apply ? "cleaned" : "plan"} ${res.name}, kept ${res.kept}: ${lines}`;
  } catch (err) {
    state.error = String(err);
  }
  await load();
}
