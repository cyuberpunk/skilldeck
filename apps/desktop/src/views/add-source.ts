import type { AddFound, AddResult } from "../engine";
import { addSource, loadSkills, state } from "../engine";
import { esc, human } from "../ui/format";
import { hair, kv, label } from "../ui/inspector";

// The dry run owns the list. The typed source lives here so a shell re-render
// keeps the field filled while the next fetch is on its way.
let input = "";
let current: AddResult | null = null;
let picked = new Set<string>();

function rows(): AddFound[] {
  return current ? current.found : [];
}

function canPick(item: AddFound): boolean {
  return item.action === "would-add";
}

async function preview(): Promise<void> {
  try {
    const next = await addSource(input, true);
    current = next;
    picked = new Set([...picked].filter((name) => next.found.some((item) => canPick(item) && item.name === name)));
  } catch (err) {
    current = null;
    picked = new Set();
    state.error = String(err);
  }
}

export async function fetch(source: string): Promise<void> {
  input = source;
  state.error = "";
  await preview();
}

export function toggle(name: string): void {
  const item = rows().find((row) => row.name === name);
  if (!item || !canPick(item)) return;
  if (picked.has(name)) picked.delete(name);
  else picked.add(name);
}

export function selectedCount(): number {
  return rows().filter((item) => canPick(item) && picked.has(item.name)).length;
}

export async function add(): Promise<void> {
  const names = [...new Set(rows().filter((item) => canPick(item) && picked.has(item.name)).map((item) => item.name))];
  if (names.length === 0) return;
  state.error = "";
  try {
    const done = await addSource(input, false, names);
    const added = done.found.filter((item) => item.action === "add").length;
    state.notice = added + (added === 1 ? " skill added to the library" : " skills added to the library");
  } catch (err) {
    state.error = String(err);
    return;
  }
  try {
    await loadSkills();
  } catch (err) {
    state.error = String(err);
  }
  await preview();
}

export function result(): AddResult | null {
  return current;
}

function kindLabel(): string {
  return current && current.kind === "git" ? "git source" : "folder source";
}

function rowOf(item: AddFound): string {
  const checked = picked.has(item.name);
  const box = canPick(item)
    ? `<input type="checkbox" aria-label="add ${esc(item.name)}" data-add-check="${esc(item.name)}"${checked ? " checked" : ""}>`
    : "<span></span>";
  // A div row, not a button: an input inside a button is invalid markup and the
  // accessibility tree drops the checkbox, so the candidate cannot be picked.
  return `<div class="row add">${box}${esc(item.name)}<span class="path">${esc(item.path)}</span><span class="meta">${esc(item.action)}</span></div>`;
}

function group(title: string, items: AddFound[]): string {
  if (items.length === 0) return "";
  const head = `<div class="section"><span class="path">${title}</span><span class="meta">${items.length} ${items.length === 1 ? "skill" : "skills"}</span></div>`;
  return `<div class="group">${head}${items.map(rowOf).join("")}</div>`;
}

function list(): string {
  const found = rows().filter((item) => item.action === "would-add" || item.action === "add");
  const skipped = rows().filter((item) => item.action === "skip");
  const body = [group("found", found), group("skipped", skipped)].filter((html) => html.length > 0).join("");
  if (body.length === 0) return '<p class="hint">Nothing in that source looks like a skill folder.</p>';
  return `<div class="list"><div class="rows">${body}</div></div>`;
}

function inspector(): string {
  const found = rows();
  const would = found.filter(canPick).length;
  const skipped = found.filter((item) => item.action === "skip").length;
  const sourceRow = current
    ? kv("source", `${esc(current.source)} <span class="meta">${esc(current.kind)}</span>`)
    : kv("source", esc(input) || "none");
  return `<aside class="insp">
    ${label("source")}
    ${sourceRow}
    ${hair()}
    ${label("result")}
    ${kv("found", human(found.length))}
    ${kv("would add", human(would))}
    ${kv("skipped", human(skipped))}
    ${hair()}
    <p class="hint">Add only copies the skill into the library and never links anything, so the skill starts as off.</p>
  </aside>`;
}

export function render(): string {
  const total = rows().length;
  const selected = selectedCount();
  const runPill = selected > 0 ? '<button class="pill" id="add-run">Add selected</button>' : "";
  const tabs = `<div class="seg"><button data-add-tab="add-source" data-on="true">From URL / Folder</button><button data-add-tab="import" data-on="false">Import local agents</button></div>`;
  const toolbar = `<div class="toolbar"><button class="pill" data-back="skills">← Skills</button><h1>Add Skill</h1>${tabs}<span class="counts"><b>${kindLabel()}</b> · ${total} found</span><span class="spacer"></span><button class="pill" id="add-fetch">Fetch</button>${runPill}</div>`;

  const form = `<div class="edit-form"><div class="edit-row"><span class="edit-label">source</span><input class="edit-input" id="add-source" value="${esc(input)}" placeholder="local folder path or git url" autocomplete="off" spellcheck="false"></div></div>`;

  const cloned = current && current.cloned
    ? '<p class="hint">cloned into a temporary folder and removed afterwards</p>'
    : "";

  const empty = `<div class="empty">Paste a local folder path or a git URL above, then press Fetch. Nothing is copied until you pick skills and press Add selected.</div>`;

  return `${toolbar}${form}${cloned}${current === null ? empty : list()}${inspector()}`;
}
