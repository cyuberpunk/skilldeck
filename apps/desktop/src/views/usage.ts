import { loadUsage, state } from "../engine";
import { esc } from "../ui/format";

export async function load(): Promise<void> {
  await loadUsage();
}

// ---------------------------------------------------------------- usage

export function render(): string {
  const counts = state.usage?.counts ?? {};
  const entries = Object.entries(counts).sort((a, b) => b[1] - a[1]);
  const total = entries.reduce((sum, [, n]) => sum + n, 0);
  const top = entries.slice(0, 40);
  const max = top[0]?.[1] ?? 1;
  const body = top.map(([name, n]) => `<div class="use"><span>${esc(name)}</span><span class="calls">${n} calls</span>` +
    `<span class="bar"><span style="width:${Math.round((n / max) * 100)}%"></span></span>` +
    `<span class="share">${total ? Math.round((n / total) * 100) : 0}%</span></div>`).join("");
  return `<div class="toolbar"><h1>Usage</h1><span class="counts"><b>${total} calls</b> · window ${esc(state.usage?.window ?? "30d")}</span></div>
    <div class="stats">
      <div class="stat"><span class="label">calls</span><span class="value">${total}</span><span class="hint">explicit skill invocations</span></div>
      <div class="stat"><span class="label">skills used</span><span class="value">${entries.length}</span><span class="hint">distinct names</span></div>
      <div class="stat"><span class="label">top skill</span><span class="value">${top[0] ? esc(top[0][0]) : "—"}</span><span class="hint">${top[0] ? top[0][1] + " calls" : "no calls yet"}</span></div>
      <div class="stat"><span class="label">window</span><span class="value">${esc(state.usage?.window ?? "30d")}</span><span class="hint">from session transcripts</span></div>
    </div>
    <div class="list"><div class="use-head"><span>skill</span><span>calls</span><span>share</span><span></span></div><div class="rows">${body}</div></div>
    <aside class="insp"><p class="insp-label">note</p><p class="hint">Counts come from session transcripts on disk. Cost is not estimated here; the engine reports calls, not invoices.</p></aside>`;
}
