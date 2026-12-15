import type { VersionDiff, VersionItem } from "../engine";
import { loadVersions, state, versionPin, versionUpdate } from "../engine";
import { chip, chipRow } from "../ui/chips";
import { emptyBlock } from "../ui/empty";
import { esc, short } from "../ui/format";
import { hair, kv, label } from "../ui/inspector";
import { tableHead, tableRow } from "../ui/table";

type Bucket = { key: string; title: string; items: Array<[string, VersionItem]> };

// The dry run and the confirmed action share one preview, so the button the
// user sees after previewing is the same list they approved.
let preview: VersionDiff | null = null;

export async function load(): Promise<void> {
  await loadVersions();
}

export async function refresh(): Promise<void> {
  try {
    await loadVersions(true);
    const outdated = state.versions?.counts.outdated ?? 0;
    state.notice = outdated
      ? `checked upstream: ${outdated} ${outdated === 1 ? "update" : "updates"} available`
      : "checked upstream: everything is up to date";
    state.error = "";
  } catch (err) {
    state.error = String(err);
  }
}

export async function previewUpdate(name: string): Promise<void> {
  try {
    preview = await versionUpdate(name, true);
  } catch (err) {
    state.error = String(err);
  }
}

export async function applyUpdate(name: string): Promise<void> {
  try {
    const res = await versionUpdate(name, false);
    preview = res.updated ? null : res;
    state.notice = res.updated ? `updated ${name}` : `nothing to update for ${name}`;
  } catch (err) {
    state.error = String(err);
  }
  await loadVersions();
}

export async function pin(name: string): Promise<void> {
  try {
    await versionPin(name, false);
    state.notice = `pinned ${name} at upstream head`;
  } catch (err) {
    state.error = String(err);
  }
  await loadVersions();
}

function bucketOf(status: string): string {
  if (status === "outdated" || status === "unknown") return "updates";
  if (status === "pinned") return "pinned";
  if (status === "current") return "current";
  return "local";
}

function groups(items: Array<[string, VersionItem]>): Bucket[] {
  const buckets: Bucket[] = [
    { key: "updates", title: "updates available", items: [] },
    { key: "current", title: "up to date", items: [] },
    { key: "pinned", title: "pinned", items: [] },
    { key: "local", title: "local only", items: [] },
  ];
  for (const entry of items) {
    const bucket = buckets.find((b) => b.key === bucketOf(entry[1].status)) ?? buckets[3];
    bucket.items.push(entry);
  }
  return buckets.filter((b) => b.items.length > 0);
}

export function render(): string {
  const data = state.versions;
  const items = data ? Object.entries(data.items) : [];
  const selected = items.find(([name]) => name === state.selected.versions);
  const counts = data?.counts ?? {};
  const body = groups(items).map((bucket) => {
    const head = `<div class="section"><span class="path">${esc(bucket.title)}</span><span class="meta">${bucket.items.length} ${bucket.items.length === 1 ? "skill" : "skills"}</span></div>`;
    const rows = bucket.items.map(([name, item]) => tableRow("ver", [
      `<span class="vname">${esc(name)}</span>`,
      `<span class="src">${esc(item.source ?? "local")}</span>`,
      `<span class="change">${esc(short(item.pinned) || "—")} → ${esc(short(item.head) || "—")}</span>`,
      `<span class="state" data-state="${esc(item.status)}">${esc(item.status)}</span>`,
    ], `data-select="versions" data-name="${esc(name)}" data-selected="${name === state.selected.versions}"`)).join("");
    return `<div class="group">${head}${rows}</div>`;
  }).join("");

  const diff = preview && selected && preview.name === selected[0] ? preview : null;
  const isLocalOnly = selected ? selected[1].status === "local-only" : false;
  const isPinned = selected ? selected[1].status === "pinned" : false;
  const actions = selected
    ? (isLocalOnly
      ? '<p class="hint">Local skill with no upstream repository.</p>'
      : `<div class="insp-actions">
          ${diff
            ? `<button class="pill" id="apply-update" data-name="${esc(selected[0])}" style="justify-content:center">Apply update (${diff.changed.length} ${diff.changed.length === 1 ? "file" : "files"})</button>`
            : `<button class="pill" id="preview-update" data-name="${esc(selected[0])}" style="justify-content:center">Preview update</button>`}
          ${isPinned ? "" : `<button class="pill" id="pin-version" data-name="${esc(selected[0])}" style="justify-content:center">Pin at head</button>`}
        </div>`)
    : "";

  const insp = selected ? `
    ${label("inspector")}
    <h2>${esc(selected[0])}</h2>
    ${chipRow([
      chip(esc(selected[1].status), selected[1].status === "outdated" ? "accent" : "plain"),
      selected[1].source ? chip(esc(selected[1].source)) : "",
    ])}
    ${hair()}
    ${kv("local commit", esc(short(selected[1].pinned)) || "not recorded")}
    ${kv("upstream commit", esc(short(selected[1].head)) || "unknown")}
    ${kv("checked", data ? new Date(data.checkedAt * 1000).toLocaleString() : "never")}
    ${selected[1].note ? `<p class="hint">${esc(selected[1].note)}</p>` : ""}
    ${diff ? `${label(`changed files · ${diff.changed.length}`)}${diff.changed.length === 0
        ? '<p class="hint">Nothing differs from upstream head.</p>'
        : diff.changed.map((file) => `<div class="folder"><span class="m">·</span><span class="p">${esc(file)}</span><span class="k">file</span></div>`).join("")}` : ""}
    <p class="hint">Update replaces the folder and keeps the old copy under the backup root. A local change blocks it.</p>
    <div class="spacer"></div>
    ${actions}`
    : `<p class="hint">Select a skill to inspect it.</p>`;

  return `<div class="toolbar"><h1>Versions</h1><span class="counts"><b>${counts.outdated ?? 0} updates</b> · ${items.length} sources</span><span class="spacer"></span><button class="pill" id="versions-refresh">Check now</button></div>
    <div class="stats">
      <div class="stat"><span class="label">updates</span><span class="value">${counts.outdated ?? 0}</span><span class="hint">available now</span></div>
      <div class="stat"><span class="label">up to date</span><span class="value">${counts.current ?? 0}</span><span class="hint">matches upstream</span></div>
      <div class="stat"><span class="label">pinned</span><span class="value">${counts.pinned ?? 0}</span><span class="hint">held at a sha</span></div>
      <div class="stat"><span class="label">local only</span><span class="value">${counts["local-only"] ?? 0}</span><span class="hint">no upstream repo</span></div>
    </div>
    <div class="list">${tableHead("ver-head", ["skill", "source", "change", "state"])}<div class="rows">${items.length === 0 ? emptyBlock("No sources tracked yet.", "Install a skill from a repository, then press r.") : body}</div></div>
    <aside class="insp">${insp}</aside>`;
}

export function visibleNames(): string[] {
  const items = state.versions ? Object.entries(state.versions.items) : [];
  return groups(items).flatMap((bucket) => bucket.items.map(([name]) => name));
}
