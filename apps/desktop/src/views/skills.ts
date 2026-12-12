import type { Skill } from "../engine";
import { attachSkill, detachSkill, engine, loadSkills, openPath, sortedSkills, state } from "../engine";
import { chip, chipRow } from "../ui/chips";
import { emptyBlock } from "../ui/empty";
import { icon, scopeIcon } from "../ui/icons";
import { bytesTokens, esc, folders, human } from "../ui/format";
import { hair, kv, label } from "../ui/inspector";
import { tableHead, tableRow } from "../ui/table";

export async function load(): Promise<void> {
  await loadSkills();
}

// ---------------------------------------------------------------- skills

const ROW_LIMIT = 60;

function linkedRoots(skill: Skill): string[] {
  return [...new Set([...skill.project, ...skill.global])];
}

// Roots that exist for this skill's scope, whether or not the skill is in them.
function knownRoots(skill: Skill): string[] {
  const found = new Set<string>();
  for (const other of state.skills) {
    if (skill.scope !== "project") for (const root of other.global) found.add(root);
    if (skill.scope === "project" || skill.scope === "both") for (const root of other.project) found.add(root);
  }
  for (const agent of state.agents) {
    if (skill.scope !== "project" && agent.globalPath) found.add(agent.globalPath);
    if ((skill.scope === "project" || skill.scope === "both") && agent.projectPath) found.add(agent.projectPath);
  }
  const linked = linkedRoots(skill);
  const rest = [...found].filter((root) => !linked.includes(root)).sort();
  return [...linked, ...rest];
}

function folderRow(skill: Skill, root: string): string {
  const linked = linkedRoots(skill).includes(root);
  const link = linked && skill.links?.[root] === "link";
  const glyph = link ? icon("link-circle", 12) : icon("folder", 12);
  const kind = linked ? (link ? "link" : "dir") : "off";
  // Every root row keeps a live switch. A real folder reports what happened when
  // the engine refuses to unlink it, instead of a control that cannot be pressed.
  const toggle = `<button class="toggle" role="switch" aria-label="toggle ${esc(root)}" data-link-toggle="${esc(root)}" data-on="${linked}" data-link="${link}" aria-checked="${linked}"></button>`;
  return `<div class="folder"><span class="m">${glyph}</span><span class="p">${esc(root)}</span><span class="k">${kind}</span>${toggle}</div>`;
}

function groupHeader(key: string, items: Skill[]): string {
  if (key === "") return "";
  const roots = new Map<string, number>();
  const agents = new Set<string>();
  for (const skill of items) {
    for (const root of [...skill.global, ...skill.project]) roots.set(root, (roots.get(root) ?? 0) + 1);
    for (const owner of skill.owners ?? []) if (!owner.includes("/")) agents.add(owner);
  }
  // Global reads as one word. A repository group reads as the path it lives at,
  // so exactly one directory line is shown.
  const repoName = state.scope === "global" ? "" : (state.scope.split("/").filter(Boolean).pop() ?? "");
  const dir = key === "project" ? (repoName ? `/${esc(repoName)}/<span class="agents">&lt;agents&gt;</span>/skills` : "project") : key === "global" ? "global" : esc(key);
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
  const selected = state.skills.find((s) => s.name === state.selected.skills);
  const groups = new Map<string, Skill[]>();
  for (const skill of rows) {
    // Scope mode merges both into the repository group, because both means the skill is global and repo at once.
    // Scope mode has one repository group: both and pool skills live there.
    const scopeKey = skill.scope === "both" || skill.scope === "pool" ? "project" : skill.scope;
    const groupKey = state.group === "flat" ? "" : state.group === "collection" ? collectionKey(skill) : scopeKey;
    groups.set(groupKey, [...(groups.get(groupKey) ?? []), skill]);
  }

  const list = rows.length === 0
    ? emptyBlock("No skills yet.", "Import from an agent folder to fill the library, or press r to rescan.")
    : [...groups.entries()].map(([scope, items]) => {
        const head = groupHeader(scope, items);
        const body = items.slice(0, ROW_LIMIT).map((s) => {
          const mark = s.scope === "both" ? "both" : Object.keys(s.links ?? {}).length > 0 ? "link" : "";
          const attrs = `data-select="skills" data-name="${esc(s.name)}" data-selected="${s.name === state.selected.skills}"`;
          const glyph = mark === "both" ? scopeIcon("both", 12) : mark === "link" ? icon("link-circle", 12) : "";
          return tableRow("row", [
            `<span class="mark ${mark}"${mark === "link" ? ' title="linked: this agent folder points at the library copy"' : ""}>${s.favorite ? icon("heart2", 12) : glyph}</span>`,
            `<span class="name">${esc(s.name)}${s.scope === "pool" ? `<span class="suffix" title="on demand pool: loaded only when invoked">${scopeIcon("pool", 11)}</span>` : ""}</span>`,
            `<span class="where">${folders(s)} agent${folders(s) === 1 ? "" : "s"}</span>`,
            `<span class="cost">${human(bytesTokens(s.bytes))}</span>`,
          ], attrs);
        }).join("");
        const rest = items.length - ROW_LIMIT;
        const tail = rest > 0 ? `<p class="list-tail">${rest} more skills in this group</p>` : "";
        const closed = state.collapsed.includes(scope);
        return `<div class="group" data-closed="${closed}">${head}${closed ? "" : body}${closed ? "" : tail}</div>`;
      }).join("");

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
    ${label(`folders · ${roots.length}`)}
    <div class="insp-list">${roots.map((root) => folderRow(selected, root)).join("")}</div>
    <p class="hint">Toggling a root links or unlinks that one root. The library copy is never deleted.</p>
    ${label(`active in · ${linked} of ${roots.length}`)}
    <div class="insp-actions">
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
    <div class="list">${tableHead("list-head", ["", "skill", "folders", "cost"])}<div class="rows">${list}</div></div>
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
