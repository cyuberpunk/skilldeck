import { loadVersions, state } from "../engine";
import { esc, short } from "../ui/format";

export async function load(): Promise<void> {
  await loadVersions();
}

// ---------------------------------------------------------------- versions

export function render(): string {
  const data = state.versions;
  const items = data ? Object.entries(data.items) : [];
  const selected = items.find(([name]) => name === state.selected.versions);
  const order: Record<string, number> = { outdated: 0, unpinned: 1, current: 2, "local-only": 3 };
  const rows = [...items].sort((a, b) => (order[a[1].status] ?? 9) - (order[b[1].status] ?? 9) || a[0].localeCompare(b[0]));
  const body = rows.map(([name, item]) => `<button class="ver" data-select="versions" data-name="${esc(name)}" data-selected="${name === state.selected.versions}">` +
    `<span class="vname">${esc(name)}</span><span class="src">${esc(item.source ?? "local")}</span>` +
    `<span class="change">${esc(short(item.pinned))} → ${esc(short(item.head))}</span>` +
    `<span class="state" data-state="${esc(item.status)}">${esc(item.status)}</span></button>`).join("");
  const counts = data?.counts ?? {};
  const insp = selected ? `
    <p class="insp-label">inspector</p><h2>${esc(selected[0])}</h2>
    <div class="chips"><span class="chip accent">${esc(selected[1].status)}</span>${selected[1].source ? `<span class="chip">${esc(selected[1].source)}</span>` : ""}</div>
    <div class="hair"></div>
    <div class="kv"><span class="k">local commit</span><span class="v">${esc(short(selected[1].pinned) || "—")}</span></div>
    <div class="kv"><span class="k">upstream commit</span><span class="v">${esc(short(selected[1].head) || "—")}</span></div>
    <div class="kv"><span class="k">checked</span><span class="v">${data ? new Date(data.checkedAt * 1000).toLocaleString() : "—"}</span></div>
    ${selected[1].note ? `<p class="hint">${esc(selected[1].note)}</p>` : ""}`
    : `<p class="hint">Select a skill.</p>`;
  return `<div class="toolbar"><h1>Versions</h1><span class="counts"><b>${counts.outdated ?? 0} updates</b> · ${items.length} sources</span></div>
    <div class="stats">
      <div class="stat"><span class="label">sources</span><span class="value">${items.length}</span><span class="hint">tracked by blob sha</span></div>
      <div class="stat"><span class="label">updates</span><span class="value">${counts.outdated ?? 0}</span><span class="hint">available now</span></div>
      <div class="stat"><span class="label">up to date</span><span class="value">${counts.current ?? 0}</span><span class="hint">checked upstream</span></div>
      <div class="stat"><span class="label">local only</span><span class="value">${counts["local-only"] ?? 0}</span><span class="hint">no upstream repo</span></div>
    </div>
    <div class="list"><div class="ver-head"><span>skill</span><span>source</span><span>change</span><span>state</span></div><div class="rows">${body}</div></div>
    <aside class="insp">${insp}</aside>`;
}
