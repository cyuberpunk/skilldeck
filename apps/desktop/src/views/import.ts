import type { ImportItem } from "../engine";
import { importItems, loadAgents, loadSkills, state } from "../engine";
import { chip } from "../ui/chips";
import { esc } from "../ui/format";
import { hair, kv, label } from "../ui/inspector";
import { tableHead } from "../ui/table";

// The dry run owns the list. A real run fills outcomes so the inspector can
// report what the engine did even after the list refreshes.
let items: ImportItem[] = [];
let picked = new Set<string>();
let outcomes: ImportItem[] = [];

const scopeRank: Record<string, number> = { global: 0, project: 1 };

function keyOf(item: ImportItem): string {
  return item.name + "\u0000" + item.dir;
}

function canImport(item: ImportItem): boolean {
  return item.action === "would-import";
}

function isPath(value: string): boolean {
  return value.includes("/") || value.includes("\\");
}

function scopeRepo(): string {
  return state.scope === "global" ? "." : state.scope;
}

async function refresh(): Promise<void> {
  const rows = await importItems(true, scopeRepo());
  items = rows;
  picked = new Set([...picked].filter((key) => rows.some((item) => canImport(item) && keyOf(item) === key)));
}

export async function load(): Promise<void> {
  outcomes = [];
  try {
    await refresh();
  } catch (err) {
    items = [];
    picked = new Set();
    state.error = String(err);
  }
}

export function toggle(name: string, dir: string): void {
  const item = items.find((row) => row.name === name && row.dir === dir);
  if (!item || !canImport(item)) return;
  const key = keyOf(item);
  if (picked.has(key)) picked.delete(key);
  else picked.add(key);
}

export function selectedCount(): number {
  return items.filter((item) => canImport(item) && picked.has(keyOf(item))).length;
}

export async function run(): Promise<void> {
  if (selectedCount() === 0) return;
  const names = [...new Set(items.filter((item) => canImport(item) && picked.has(keyOf(item))).map((item) => item.name))];
  try {
    outcomes = await importItems(false, scopeRepo(), names);
    const adopted = outcomes.filter((item) => item.action === "import" || item.action === "link").length;
    const conflicts = outcomes.filter((item) => item.conflict).length;
    state.notice = adopted + " adopted, " + conflicts + " left as conflicts";
  } catch (err) {
    outcomes = [];
    state.error = String(err);
    return;
  }
  try {
    await loadSkills();
    await loadAgents();
  } catch (err) {
    state.error = String(err);
  }
  try {
    await refresh();
  } catch (err) {
    state.error = String(err);
  }
}

function rowOf(item: ImportItem): string {
  const checked = picked.has(keyOf(item));
  const box = canImport(item)
    ? `<input type="checkbox" aria-label="import ${esc(item.name)}" data-import-check="${esc(item.name)}" data-import-dir="${esc(item.dir)}"${checked ? " checked" : ""}>`
    : "<span></span>";
  const note = item.conflict ? chip(esc(item.reason ?? "conflict"), "accent") : esc(item.reason ?? "");
  // A div row, not a button: an input inside a button is invalid markup and the
  // accessibility tree drops the checkbox, so the candidate cannot be picked.
  return `<div class="row import" data-selected="${checked}">${[
    box,
    esc(item.name),
    `<span class="path">${esc(item.dir)}</span>`,
    `<span class="meta">${esc(item.action)}</span>`,
    note,
  ].join("")}</div>`;
}

function groups(): string {
  const scopes: string[] = [];
  for (const item of items) if (!scopes.includes(item.scope)) scopes.push(item.scope);
  const ordered = scopes.sort((a, b) => (scopeRank[a] ?? 9) - (scopeRank[b] ?? 9) || a.localeCompare(b));
  return ordered.map((scope) => {
    const rows = items.filter((item) => item.scope === scope);
    const head = `<div class="section"><span class="path">${esc(scope)}</span><span class="meta">${rows.length} ${rows.length === 1 ? "folder" : "folders"}</span></div>`;
    return `<div class="group">${head}${rows.map(rowOf).join("")}</div>`;
  }).join("");
}

export function render(): string {
  const total = items.length;
  const conflicts = items.filter((item) => item.conflict).length;
  const importable = items.filter(canImport).length;
  const linked = items.filter((item) => item.action === "would-link" || item.action === "ok").length;
  const selected = selectedCount();

  const runPill = selected > 0
    ? '<button class="pill" id="import-run">Import selected</button>'
    : "";

  const tabs = `<div class="seg"><button data-add-tab="add-source" data-on="false">From URL / Folder</button><button data-add-tab="import" data-on="true">Import local agents</button></div>`;
  const toolbar = `<div class="toolbar"><button class="pill" data-back="skills">← Skills</button><h1>Add Skill</h1>${tabs}<span class="counts"><b>${total} candidates</b> · ${conflicts} conflicts</span><span class="spacer"></span><button class="pill" id="import-dry-run">Rescan</button>${runPill}</div>`;

  const stats = `<div class="stats">
      <div class="stat"><span class="label">candidates</span><span class="value">${total}</span><span class="hint">folders outside the library</span></div>
      <div class="stat"><span class="label">importable</span><span class="value">${importable}</span><span class="hint">ready to adopt</span></div>
      <div class="stat"><span class="label">already linked</span><span class="value">${linked}</span><span class="hint">same content, nothing to do</span></div>
      <div class="stat"><span class="label">conflicts</span><span class="value">${conflicts}</span><span class="hint">name taken by different content</span></div>
    </div>`;

  const list = `<div class="list">${tableHead("import-head", ["", "skill", "folder", "action", "note"])}<div class="rows">${groups()}</div></div>`;

  const empty = `<div class="empty">Nothing is waiting to be imported. Run it from a repo that still has real skill folders.</div>`;

  const backup = outcomes.map((item) => item.reason).find((reason): reason is string => reason !== null && isPath(reason));
  const outcomeRows = outcomes.length > 0
    ? outcomes.map((item) => `<div class="folder"><span class="m">·</span><span class="p">${esc(item.name)}</span><span class="k">${esc(item.action)}</span></div>`).join("")
    : '<p class="hint">No real run yet. A dry run only lists what would happen.</p>';

  const insp = `
    ${label("import")}
    <p class="hint">Import moves the folder into the library, keeps a copy under the backup root, then replaces the agent entry with a link. A folder whose name already exists with different content is reported and left untouched.</p>
    ${hair()}
    ${label("outcomes")}
    ${outcomeRows}
    ${backup ? kv("backup root", esc(backup)) : ""}`;

  return `${toolbar}${total === 0 ? empty : stats + list}<aside class="insp">${insp}</aside>`;
}
