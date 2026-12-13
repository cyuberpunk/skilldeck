import type { LinkScope, LinkTarget, Skill } from "../engine";
import { adoptFolder, archiveSkill, attachSkill, cleanupSkill, copySkill, detachSkill, engine, loadArchived, loadSkills, openPath, pruneLinks, purgeSkill, sortedSkills, state, unarchiveSkill } from "../engine";
import { chip, chipRow } from "../ui/chips";
import { emptyBlock } from "../ui/empty";
import { icon, scopeIcon } from "../ui/icons";
import { bytesTokens, esc, folders, human } from "../ui/format";
import { hair, kv, label } from "../ui/inspector";
import { tableHead } from "../ui/table";

export async function load(): Promise<void> {
  await loadSkills();
  await loadArchived();
}

// ---------------------------------------------------------------- skills

const ROW_LIMIT = 60;

// Link changes are staged here and written by the Sync bar, never applied on
// click (Babak 2): the reader sees what will change before anything moves.
type Staged = { name: string; root: string; scope: LinkScope; on: boolean; repo: string };
const staged: Staged[] = [];

function panelScope(): LinkScope {
  return state.scope === "global" ? "global" : "project";
}

function repoFor(scope: LinkScope): string {
  return scope === "project" ? state.scope : ".";
}

function fallbackPath(scope: LinkScope, root: string): string {
  if (scope === "project" && state.scope !== "global") return state.scope.replace(/\/$/, "") + "/" + root;
  const owner = state.agents.find((agent) => agent.globalPath === root && agent.home);
  return owner?.home ? owner.home.replace(/\/$/, "") + "/" + root : root;
}

// Older engines report links by root only, which cannot tell a home folder from
// its repository twin. targets is preferred; the fallback keeps the page alive.
function targetsOf(skill: Skill): LinkTarget[] {
  if (skill.targets && skill.targets.length > 0) return skill.targets;
  const out: LinkTarget[] = [];
  for (const root of skill.global) out.push({ root, scope: "global", kind: skill.links?.[root] === "link" ? "link" : "dir", path: fallbackPath("global", root) });
  for (const root of skill.project) out.push({ root, scope: "project", kind: skill.links?.[root] === "link" ? "link" : "dir", path: fallbackPath("project", root) });
  return out;
}

function targetAt(skill: Skill, scope: LinkScope, root: string): LinkTarget | undefined {
  return targetsOf(skill).find((target) => target.scope === scope && target.root === root);
}

function stageLink(name: string, root: string, scope: LinkScope, on: boolean): void {
  const skill = state.skills.find((item) => item.name === name);
  const current = Boolean(skill && targetAt(skill, scope, root));
  const at = staged.findIndex((change) => change.name === name && change.root === root && change.scope === scope);
  if (at >= 0) staged.splice(at, 1);
  if (on !== current) staged.push({ name, root, scope, on, repo: repoFor(scope) });
}

export function stagedChanges(): Staged[] {
  return staged;
}

function stagedFor(name: string, root: string, scope: LinkScope): Staged | undefined {
  return staged.find((change) => change.name === name && change.root === root && change.scope === scope);
}

export function discardStaged(): void {
  staged.length = 0;
  state.notice = "discarded staged link changes";
}

export async function applyStaged(): Promise<void> {
  if (staged.length === 0) return;
  const done: string[] = [];
  const failed: string[] = [];
  for (const change of [...staged]) {
    try {
      const result = change.on
        ? await attachSkill(change.name, change.root, change.scope, change.repo)
        : await detachSkill(change.name, change.root, change.scope, change.repo);
      const text = result.actions.join(" ");
      staged.splice(staged.indexOf(change), 1);
      if (text.includes("skip real dir")) failed.push(change.root + " is a real folder, not a link");
      else done.push((change.on ? "linked " : "off ") + change.root + (change.scope === "project" ? " in this project" : ""));
    } catch (err) {
      failed.push(change.root + ": " + String(err));
    }
  }
  const count = done.length + " change" + (done.length === 1 ? "" : "s");
  state.notice = failed.length ? "synced " + count + ", " + failed.length + " skipped" : "synced " + count;
  if (failed.length > 0) state.error = failed.join("; ");
  await load();
}

// Roots this skill could live in for the panel that is open: the repositories
// agents use in a project, the installed agents' home roots in global scope.
function knownRoots(skill: Skill): string[] {
  const scope = panelScope();
  const found = new Set<string>();
  for (const agent of state.agents) {
    const root = scope === "project" ? agent.projectPath : agent.globalPath;
    if (root) found.add(root);
  }
  const own = targetsOf(skill).filter((target) => target.scope === scope).map((target) => target.root);
  const rest = [...found].filter((root) => !own.includes(root)).sort();
  return [...new Set([...own, ...rest])];
}

// The row reads as the agent that owns the root: claude, grok, devin. Agents share
// .agents/skills, so a shared root falls back to its own folder name.
function rootLabel(root: string): string {
  const owners = state.agents.filter((agent) => agent.globalPath === root || agent.projectPath === root);
  if (owners.length === 1) return owners[0].name.split(" ")[0].toLowerCase();
  const parts = root.split("/").filter(Boolean);
  const folder = parts.length > 1 ? parts[parts.length - 2] : parts[0] ?? root;
  return folder.replace(/^./, "");
}

// Where a skill actually lives, as the two facts the list has to show: it is a real
// folder here, a link, or a copy that also sits in the global roots.
type Kind = "source" | "link" | "both" | "dupe" | "global" | "pool" | "off" | "broken" | "archived" | "orphan" | "none";

function kindOf(skill: Skill): Kind {
  const targets = targetsOf(skill);
  const projectDirs = targets.filter((target) => target.scope === "project" && target.kind === "dir");
  const projectLinks = targets.filter((target) => target.scope === "project" && target.kind === "link");
  const hasGlobal = targets.some((target) => target.scope === "global");
  // A real folder in the project next to a global entry is the duplicate data state:
  // two copies of the same skill instead of one copy and a link.
  if (projectDirs.length > 0 && hasGlobal) return "dupe";
  if (projectDirs.length > 0) return "source";
  if (projectLinks.length > 0 && hasGlobal) return "both";
  if (projectLinks.length > 0) return "link";
  if (skill.scope === "broken") return "broken";
  if (skill.scope === "pool") return "pool";
  if (skill.scope === "archived") return "archived";
  if (skill.scope === "orphan") return "orphan";
  if (skill.scope === "off") return "off";
  if (skill.global.length > 0) return "global";
  return "none";
}

const KIND_MEANING: Record<Kind, string> = {
  source: "source, a real folder in this project",
  link: "symlink in this project",
  both: "linked from global, already installed globally",
  dupe: "duplicate data, copied in project and global, not symlinked",
  global: "global only",
  pool: "staged in the on-demand pool, not linked yet",
  off: "in the library, linked nowhere",
  broken: "a link points at a folder that is missing",
  archived: "in the archive, restorable",
  orphan: "recorded in state but not found in the library",
  none: "not linked anywhere",
};

const KIND_LABEL: Record<Kind, string> = {
  source: "project source",
  link: "symlink",
  both: "linked from global",
  dupe: "duplicate",
  global: "global",
  pool: "pool",
  off: "off",
  broken: "broken",
  archived: "archived",
  orphan: "orphan",
  none: "library",
};

const KIND_TONE: Record<Kind, string> = {
  source: "source",
  link: "link",
  both: "both",
  dupe: "dupe",
  global: "global",
  pool: "pool",
  off: "off",
  broken: "broken",
  archived: "off",
  orphan: "off",
  none: "off",
};

// The one mark per row: the same vocabulary the skill tree legend uses.
function markSvg(kind: Kind, size = 12): string {
  if (kind === "source" || kind === "dupe") return scopeIcon("project", size);
  if (kind === "link") return icon("link4", size);
  if (kind === "both") return scopeIcon("both", size);
  if (kind === "global") return scopeIcon("global", size);
  if (kind === "pool") return scopeIcon("pool", size);
  if (kind === "broken") return scopeIcon("broken", size);
  return scopeIcon("off", size);
}

function pin(skill: Skill): string {
  const kind = kindOf(skill);
  const dot = kind === "dupe" ? '<span class="dupdots"></span>' : "";
  return `<span class="pin" data-tone="${KIND_TONE[kind]}" title="${esc(KIND_MEANING[kind])}">${dot}${markSvg(kind)}</span>`;
}

function agentCount(skill: Skill): number {
  return folders(skill);
}

function agentLabel(skill: Skill): string {
  const count = agentCount(skill);
  return `${count} agent${count === 1 ? "" : "s"}`;
}

function repoName(): string {
  return state.scope === "global" ? "" : (state.scope.split("/").filter(Boolean).pop() ?? "");
}

// The project header names the real folder set on disk, which is how the reader
// checks it against the tree: ~/repo/{.agents, .claude}/skills.
function projectPath(items: Skill[]): string {
  const roots = new Set<string>();
  for (const item of items) for (const root of item.project) roots.add(root);
  const names = [...roots]
    .map((root) => root.split("/").filter(Boolean).slice(-2, -1)[0] ?? "")
    .filter(Boolean)
    .sort();
  const repo = repoName();
  const folder = names.length ? `{${names.join(", ")}}` : "{.agents}";
  return `~/${repo || "project"}/${folder}/skills`;
}

function groupHeader(key: string, title: string, items: Skill[], path = ""): string {
  const total = items.reduce((sum, item) => sum + bytesTokens(item.bytes), 0);
  const count = `${items.length} skill${items.length === 1 ? "" : "s"}`;
  const meta = key === "project" ? count
    : key === "pool" ? `${count} · on demand`
    : key === "off" ? `${count} · library only`
    : key === "broken" ? `${count} · link target missing`
    : `${count} · ${human(total)} tok`;
  const shown = path || title;
  return `<div class="section" data-collapse="${esc(key)}" data-scope="${["global", "pool", "off", "broken", "orphan", "archived"].includes(key)}"><span class="path">${esc(shown)}</span><span class="meta">${esc(meta)}</span></div>`;
}

// Collection groups are the source the skill came from, with the original
// capitalization kept: obra/superpowers, anthropics/skills, local (hand-written).
function collectionKey(skill: Skill): string {
  return skill.owner || "local (hand-written)";
}

function segButton(group: string, text: string): string {
  return `<button data-group="${group}" data-on="${state.group === group}">${text}</button>`;
}

function row(skill: Skill, withTree: boolean): string {
  const kind = kindOf(skill);
  const selected = skill.name === state.selected.skills;
  const attrs = `data-select="skills" data-name="${esc(skill.name)}" data-selected="${selected}"`;
  return `<button class="row" ${attrs} data-kind="${kind}" data-tree="${withTree}">
    <span class="row-selbg" aria-hidden="true"></span>
    <span class="name">${skill.favorite ? `<span class="star">${icon("heart2", 12)}</span>` : ""}${esc(skill.name)}</span>
    <span class="where">${esc(agentLabel(skill))}</span>
    <span class="cost">${human(bytesTokens(skill.bytes))}</span>
    ${pin(skill)}
  </button>`;
}

function archivedBlock(): string {
  if (state.archived.length === 0) return "";
  const rows = state.archived.map((item) => `<div class="folder archived-row"><span class="m">${scopeIcon("off", 12)}</span><span class="p">${esc(item.name)}</span><span class="k">${chip(item.exists ? "archived" : "missing")}</span><div class="archived-actions"><button class="pill" data-archived="enable" data-name="${esc(item.name)}">Enable</button><button class="pill" data-archived="purge" data-name="${esc(item.name)}">Purge</button></div></div>`).join("");
  const head = `<div class="section"><span class="path">archived</span><span class="meta">${state.archived.length} skill${state.archived.length === 1 ? "" : "s"} · restorable</span></div>`;
  return `<div class="group archived">${head}${rows}</div>`;
}

const FLAT_LEGEND = `<div class="flat-legend">
  <span class="fl-item"><span class="fl-ic dupe"><span class="dupdots"></span>${scopeIcon("project", 12)}</span>Duplicate data, copied in project and global, not symlinked</span>
  <span class="fl-item"><span class="fl-ic both">${scopeIcon("both", 12)}</span>Linked from global, already installed globally</span>
  <span class="fl-item"><span class="fl-ic source">${scopeIcon("project", 12)}</span>Source, real folder in this project</span>
  <span class="fl-item"><span class="fl-ic link">${icon("link4", 12)}</span>Symlink, a link to a source skill</span>
</div>`;

// The explicit sync stop: nothing staged is written until this button, and a
// staged count is the only thing that lights it up.
function syncBar(): string {
  const n = staged.length;
  return `<div class="syncbar" data-staged="${n}">
    <span class="sync-dot" aria-hidden="true"></span>
    <span class="sync-state">${n === 0 ? "in sync" : n + " change" + (n === 1 ? "" : "s") + " staged"}</span>
    <span class="sync-hint">${n === 0 ? "Link changes are staged here, then written by Sync." : "Toggle a root or turn a skill off, then press Sync."}</span>
    <span class="spacer"></span>
    ${n ? '<button class="pill" data-sync="discard">Discard</button>' : ""}
    <button class="pill sync-apply" data-sync="apply"${n ? "" : " disabled"}>${n ? "Sync " + n : "Sync"}</button>
  </div>`;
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

  const groups = new Map<string, { title: string; path: string; items: Skill[] }>();
  if (state.group === "flat") {
    groups.set("", { title: "", path: "", items: [...rows].sort((a, b) => a.name.localeCompare(b.name)) });
  } else if (state.group === "collection") {
    for (const skill of rows) {
      const key = "c:" + collectionKey(skill);
      const hit = groups.get(key);
      if (hit) hit.items.push(skill);
      else groups.set(key, { title: collectionKey(skill), path: "", items: [skill] });
    }
  } else {
    // Scope mode: the project group takes both and project, because both means the
    // skill is installed globally and in this repository at once.
    for (const skill of rows) {
      const key = skill.scope === "both" ? "project" : skill.scope;
      const hit = groups.get(key);
      if (hit) hit.items.push(skill);
      else groups.set(key, { title: key, path: "", items: [skill] });
    }
  }

  const order = ["project", "global", "pool", "off", "broken", "orphan", "archived"];
  const entries = [...groups.entries()].sort((a, b) => {
    if (state.group === "flat") return 0;
    if (state.group === "collection") {
      const na = a[0] === "c:local (hand-written)" ? 1 : 0;
      const nb = b[0] === "c:local (hand-written)" ? 1 : 0;
      return na - nb || a[0].localeCompare(b[0]);
    }
    const ia = order.indexOf(a[0]);
    const ib = order.indexOf(b[0]);
    return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib);
  });

  const list = rows.length === 0
    ? emptyBlock("No skills yet.", "Import from an agent folder to fill the library, or press r to rescan.")
    : entries.map(([key, group]) => {
        const head = state.group === "flat" ? "" : groupHeader(key, group.title, group.items, key === "project" ? projectPath(group.items) : "");
        const closed = state.collapsed.includes(key);
        const shown = group.items.slice(0, ROW_LIMIT);
        const body = shown.map((skill) => row(skill, state.group !== "flat")).join("");
        const rest = group.items.length - ROW_LIMIT;
        const tail = rest > 0 ? `<p class="list-tail">${rest} more skills in this list</p>` : "";
        return `<div class="group" data-closed="${closed}">${head}${closed ? "" : body}${closed ? "" : tail}</div>`;
      }).join("");

  const legend = state.group === "flat" ? FLAT_LEGEND : "";
  const archived = state.group === "scope" ? archivedBlock() : "";
  const filterbar = `<div class="filterbar"><label class="search"><input id="query" placeholder="Search skills, tags, agents" value="${esc(state.query)}"><kbd>/</kbd></label><span class="spacer"></span><div class="seg">${segButton("scope", "Scope")}${segButton("collection", "Collection")}${segButton("flat", "Flat")}</div></div>`;

  return `<div class="toolbar skills-toolbar"><h1>Skills</h1><span class="counts"><b>${on} on</b> · ${state.skills.length - on} off · ${rows.length} shown</span><span class="spacer"></span><button class="pill skills-add" id="open-import">${icon("plus", 12)} Add Skill</button></div>
    ${syncBar()}
    <div class="stats">
      <div class="stat"><span class="label">catalog cost</span><span class="value">${human(catalog)}</span><span class="hint">tokens per session start</span></div>
      <div class="stat"><span class="label">mcp schemas</span><span class="value">${human(mcpTokens)}</span><span class="hint">${mcpOn} of ${state.mcp.length} servers on</span></div>
      <div class="stat"><span class="label">agent folders</span><span class="value">${state.agents.length}</span><span class="hint">detected on this machine</span></div>
      <div class="stat"><span class="label">updates</span><span class="value">${outdated}</span><span class="hint">of ${sources} sources checked</span></div>
    </div>
    ${filterbar}
    ${broken > 0 ? `<div class="warn-strip"><span>${broken} skill links point at a missing library copy</span><button class="pill" data-prune="all">Remove dangling links</button></div>` : ""}
    <div class="list skills-list">${tableHead("list-head", ["skill", "agents", "cost", ""])}<div class="rows">${list}</div>${archived}${legend}</div>
    ${inspector(selected)}`;
}

// ---------------------------------------------------------------- inspector

// The Inspector | Skill tree switch is a radio pair, so the choice has to be
// remembered outside the DOM or every re-render drops the reader back to Inspector.
const PANEL_KEY = "skilldeck-skills-panel";

function panelChoice(): "inspector" | "tree" {
  return localStorage.getItem(PANEL_KEY) === "tree" ? "tree" : "inspector";
}

if (typeof document !== "undefined" && typeof document.addEventListener === "function") {
  document.addEventListener("click", (event) => {
    const label = (event.target as HTMLElement | null)?.closest?.("label[for^='panel-']");
    if (!label) return;
    localStorage.setItem(PANEL_KEY, label.getAttribute("for") === "panel-tree" ? "tree" : "inspector");
  });
}

function inspector(selected: Skill | undefined): string {
  const choice = panelChoice();
  const tabs = state.scope === "global" ? "" : `<input class="panel-radio" type="radio" name="skills-panel" id="panel-inspector"${choice === "inspector" ? " checked" : ""}><input class="panel-radio" type="radio" name="skills-panel" id="panel-tree"${choice === "tree" ? " checked" : ""}>
    <div class="panel-tabs"><label for="panel-inspector">Inspector</label><label for="panel-tree">Skill tree</label></div>`;

  const body = selected
    ? `<div class="panel inspector-panel">${inspectorBody(selected)}</div>`
    : `<div class="panel inspector-panel"><p class="hint">Select a skill to inspect it.</p></div>`;
  const tree = state.scope === "global" ? "" : `<div class="panel tree-panel">${treeBody()}</div>`;

  return `<aside class="insp"><div class="skills-insp">${tabs}${body}${tree}</div></aside>`;
}

function inspectorBody(skill: Skill): string {
  const scope = panelScope();
  const targets = targetsOf(skill);
  const activeTargets = targets.filter((target) => target.scope === scope);
  const roots = knownRoots(skill);
  const kind = kindOf(skill);
  const openTarget = activeTargets[0] ?? targets[0];
  const targetPath = openTarget?.path ?? "";
  const storedIn = targetPath || "not linked yet";
  const activeRows = roots.map((root) => {
    const target = targetAt(skill, scope, root);
    const isLinked = Boolean(target);
    const isLink = target?.kind === "link";
    const pending = stagedFor(skill.name, root, scope);
    const shownOn = pending ? pending.on : isLinked;
    const toggle = `<button class="toggle" role="switch" aria-label="toggle ${esc(root)}" data-link-toggle="${esc(root)}" data-link-scope="${scope}" data-on="${shownOn}" data-link="${isLink}" aria-checked="${shownOn}" data-pending="${Boolean(pending)}"></button>`;
    return `<div class="folder" data-pending="${Boolean(pending)}"><span class="p agent">${esc(rootLabel(root))}</span><span class="k root">${esc(root)}</span>${toggle}</div>`;
  }).join("");
  const linkCount = targets.filter((target) => target.kind === "link").length;
  const adopt = adoptTarget();

  const resolve = kind === "dupe"
    ? `<div class="dupe-banner"><span>${esc(KIND_MEANING.dupe)}</span><button class="pill" data-manage="cleanup">Resolve duplicate</button></div>`
    : "";

  return `${label("inspector")}
    <h2>${esc(skill.name)}</h2>
    ${chipRow([chip(esc(KIND_LABEL[kind]), "accent"), skill.owner ? chip(esc(skill.owner)) : "", skill.favorite ? chip("favorite", "accent") : ""])}
    ${resolve}
    ${hair()}
    ${kv("catalog, per session", `${human(bytesTokens(skill.bytes))} tok`)}
    ${kv("body, only when invoked", `${human(bytesTokens(skill.bodyBytes))} tok`)}
    ${skill.tags.length ? kv("tags", skill.tags.map(esc).join(", ")) : ""}
    ${hair()}
    ${label(`active in · ${activeTargets.length} of ${roots.length}`)}
    <div class="insp-list">${activeRows || '<p class="hint">No agent root carries this skill yet.</p>'}</div>
    <div class="stored"><span>stored in</span><span class="path">${esc(storedIn)}</span></div>
    <p class="hint">Toggling links the skill into that folder. Off removes the link, the skill stays in your library.</p>
    <button class="pill add-agent" id="add-agent-root">${icon("plus", 12)} Add another agent</button>
    ${hair()}
    <div class="insp-actions">
      <button class="pill" data-manage="off-everywhere"${linkCount === 0 ? " disabled" : ""}>Turn off everywhere</button>
      <button class="pill" data-manage="uninstall">Archive</button>
      <button class="pill" data-manage="adopt" data-root="${esc(adopt.root)}" data-root-scope="${adopt.scope}"${adopt.root ? "" : " disabled"}>Adopt real folder</button>
      <button class="pill" data-manage="copy-link">Copy as link</button>
      <button class="pill" data-manage="copy-folder">Copy as folder</button>
      <button class="pill" data-manage="cleanup">Cleanup</button>
      <button class="pill" id="open-skill-folder" data-path="${esc(targetPath)}"${targetPath ? "" : " disabled"}>${icon("redo-circle", 12)} Open folder</button>
    </div>
    <div class="spacer"></div>
    <button class="pill" id="favorite" style="justify-content:center">${skill.favorite ? "Remove favorite" : "Mark favorite"}</button>`;
}

function kindAt(skill: Skill, scope: LinkScope, root: string): Kind {
  const target = targetAt(skill, scope, root);
  if (!target) return "none";
  if (scope === "project") {
    const global = targetsOf(skill).some((item) => item.scope === "global");
    if (target.kind === "dir") return global ? "dupe" : "source";
    return global ? "both" : "link";
  }
  return kindOf(skill);
}

function treeNode(root: string): string {
  const items = state.skills.filter((skill) => Boolean(targetAt(skill, "project", root))).sort((a, b) => a.name.localeCompare(b.name));
  if (items.length === 0) return "";
  const head = `<div class="tfolder"><span class="m">${icon("folder", 12)}</span><span class="p">${esc(root)}</span><span class="n">${items.length}</span></div>`;
  const kids = items.map((skill) => {
    const kind = kindAt(skill, "project", root);
    const dupe = kind === "dupe";
    const suffix = dupe || kind === "source" ? icon("box2", 12) : kind === "both" ? scopeIcon("both", 12) : icon("link4", 12);
    return `<button class="tskill" data-select="skills" data-name="${esc(skill.name)}" data-selected="${skill.name === state.selected.skills}" data-tone="${dupe ? "dupe" : kind}"><span class="n">${esc(skill.name)}</span>${dupe ? '<span class="dupdots"></span>' : ""}<span class="sfx">${suffix}</span></button>`;
  }).join("");
  return `<div class="tnode">${head}<div class="tkids">${kids}</div></div>`;
}

function treeBody(): string {
  const roots = new Set(state.agents.map((agent) => agent.projectPath).filter(Boolean));
  for (const skill of state.skills) {
    for (const target of targetsOf(skill)) if (target.scope === "project") roots.add(target.root);
  }
  const nodes = [...roots].sort().map(treeNode).join("");
  const repo = repoName();
  const legend = `<div class="tree-legend">
    <p class="tleg-h">legend</p>
    <div class="tleg"><span class="tleg-ic dupe"><span class="dupdots"></span>${icon("box2", 12)}</span><span><b>Duplicate data</b> copied in project &amp; global, not symlinked</span></div>
    <div class="tleg"><span class="tleg-ic both">${scopeIcon("both", 12)}</span><span><b>Linked from global</b> already installed globally</span></div>
    <div class="tleg"><span class="tleg-ic source">${icon("box2", 12)}</span><span><b>Source</b> local folder in this project</span></div>
    <div class="tleg"><span class="tleg-ic link">${icon("link4", 12)}</span><span><b>Symlink</b> a link to a source skill</span></div>
  </div>`;
  return `${label("project folders")}
    <p class="tree-root">~/${esc(repo || "project")}/</p>
    <div class="tree">${nodes || '<p class="hint">No project skill root has skills yet.</p>'}</div>
    ${legend}`;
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

export async function toggleFavorite(name: string): Promise<void> {
  const skill = state.skills.find((s) => s.name === name);
  try {
    await engine(["favorite", name, skill?.favorite ? "off" : "on"]);
  } catch (err) {
    state.error = String(err);
  }
  await loadSkills();
}

// One click stages the opposite of what the row shows; Sync writes it.
export async function toggleLink(name: string, root: string, on: boolean, scope: LinkScope = panelScope()): Promise<void> {
  stageLink(name, root, scope, !on);
  state.notice = `staged ${on ? "off" : "link"} ${root}${scope === "project" ? " in this project" : ""}, press Sync to write it`;
}

// Every root the skill currently sits in, staged off. The library copy stays,
// and a real project folder is reported as skipped by Sync, never deleted.
export async function turnOffEverywhere(name: string): Promise<void> {
  const skill = state.skills.find((item) => item.name === name);
  if (!skill) return;
  const targets = targetsOf(skill).filter((target) => target.kind === "link");
  for (const target of targets) stageLink(name, target.root, target.scope, false);
  state.notice = targets.length === 0
    ? "no links to turn off, the library copy is already unlinked"
    : `staged off for ${targets.length} root${targets.length === 1 ? "" : "s"}, press Sync to write it`;
}

export async function openFolder(path: string): Promise<void> {
  try {
    await openPath(path);
    state.notice = `opened ${path}`;
  } catch (err) {
    state.error = String(err);
  }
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
    const res = await pruneLinks(undefined, false, repoArg());
    state.notice = `removed ${res.count} dangling link${res.count === 1 ? "" : "s"}`;
  } catch (err) {
    state.error = String(err);
  }
  await load();
}

export function adoptTarget(): { root: string; scope: LinkScope } {
  const selected = state.skills.find((item) => item.name === state.selected.skills);
  if (!selected) return { root: "", scope: panelScope() };
  const real = targetsOf(selected).filter((target) => target.kind === "dir");
  const pick = real.find((target) => target.scope === panelScope()) ?? real[0];
  return { root: pick?.root ?? "", scope: pick?.scope ?? panelScope() };
}

export async function adoptRoot(name: string, root: string, scope: LinkScope = panelScope()): Promise<void> {
  try {
    const res = await adoptFolder(name, root, repoFor(scope), scope);
    state.notice = res.moved ? `adopted ${root} into the library` : `nothing to adopt in ${root}`;
  } catch (err) {
    state.error = String(err);
  }
  await load();
}

export async function copyToRoot(name: string, mode: "link" | "copy"): Promise<void> {
  const scope = panelScope();
  try {
    await copySkill(name, addRoot(), mode, repoFor(scope), scope);
    state.notice = `${mode === "copy" ? "copied" : "linked"} ${name} to ${addRoot()}`;
  } catch (err) {
    state.error = String(err);
  }
  await load();
}

// The kept root is the global one, so a duplicate project copy collapses into a
// symlink to the library. A root whose content differs is skipped, never overwritten.
export async function cleanupRoots(name: string, apply: boolean): Promise<void> {
  const skill = state.skills.find((item) => item.name === name);
  const keep = (skill && targetsOf(skill).find((target) => target.scope === "global")?.root) ?? addRoot();
  try {
    const res = await cleanupSkill(name, keep, repoArg() ?? ".", !apply);
    const lines = res.changed.map((change) => `${change.root}: ${change.action}`).join("; ");
    state.notice = `${apply ? "cleaned" : "plan"} ${res.name}, kept ${res.kept}: ${lines}`;
  } catch (err) {
    state.error = String(err);
  }
  await load();
}
