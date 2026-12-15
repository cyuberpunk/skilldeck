import { loadUsage, openPath, saveText, state } from "../engine";
import { chip, chipRow } from "../ui/chips";
import { emptyBlock } from "../ui/empty";
import { esc, human } from "../ui/format";
import { hair, kv, label } from "../ui/inspector";
import { tableHead, tableRow } from "../ui/table";

export async function load(): Promise<void> {
  await loadUsage();
}

export async function setWindow(days: 7 | 30 | 90): Promise<void> {
  try {
    await loadUsage(days);
    state.notice = `showing usage for ${days}d`;
    state.error = "";
  } catch (err) {
    state.error = String(err);
  }
}

function percent(ratio: number | null): string {
  return ratio === null ? "not recorded" : `${Math.round(ratio * 100)}%`;
}

function when(stamp: number): string {
  return stamp ? new Date(stamp * 1000).toLocaleString() : "unknown";
}

function dayOf(stamp: number): string {
  return stamp ? new Date(stamp * 1000).toLocaleDateString() : "unknown";
}

function shortId(id: string): string {
  return id.length > 12 ? id.slice(0, 8) : id;
}

function clock(stamp: number): string {
  return stamp ? new Date(stamp * 1000).toLocaleTimeString() : "unknown";
}

export function render(): string {
  const data = state.usage;
  const totals = data?.totals;
  const sessions = data?.sessions ?? [];
  const selected = sessions.find((s) => s.id === state.selected.usage);
  const calls = totals?.calls ?? 0;
  const tokens = (totals?.tokensIn ?? 0) + (totals?.tokensOut ?? 0);
  // Cache hit rate is measured on input tokens: cached reads against all input.
  const cacheRatio = totals && totals.cacheRead + totals.tokensIn > 0
    ? totals.cacheRead / (totals.cacheRead + totals.tokensIn)
    : null;

  const byDay = new Map<string, typeof sessions>();
  for (const session of sessions) {
    const day = dayOf(session.when);
    byDay.set(day, [...(byDay.get(day) ?? []), session]);
  }
  const body = [...byDay.entries()].slice(0, 14).map(([day, rows]) => {
    const head = `<div class="section"><span class="path">${esc(day)}</span><span class="meta">${rows.length} ${rows.length === 1 ? "session" : "sessions"} · ${human(rows.reduce((n, s) => n + s.tokensIn + s.tokensOut, 0))} tok</span></div>`;
    const list = rows.slice(0, 12).map((s) => tableRow("use", [
      `<span class="sname">${esc(shortId(s.id))}</span>`,
      `<span class="strans">${esc(clock(s.when))}</span>`,
      `<span class="calls">${s.calls}</span>`,
      `<span class="share">${human(s.tokensIn + s.tokensOut)}</span>`,
    ], `data-select="usage" data-name="${esc(s.id)}" data-selected="${s.id === state.selected.usage}"`)).join("");
    const rest = rows.length - 12;
    return `<div class="group">${head}${list}${rest > 0 ? `<p class="list-tail">${rest} more sessions this day</p>` : ""}</div>`;
  }).join("");

  const insp = selected ? `
    ${label("session")}
    <h2>${esc(selected.id)}</h2>
    ${chipRow([chip(esc(when(selected.when))), selected.calls > 0 ? chip(`${selected.calls} calls`, "accent") : chip("no skill calls")])}
    ${hair()}
    ${kv("tokens in", human(selected.tokensIn))}
    ${kv("tokens out", human(selected.tokensOut))}
    ${kv("cache hit", percent(selected.cacheHit))}
    ${kv("tokens per call", selected.calls > 0 ? human(Math.round((selected.tokensIn + selected.tokensOut) / selected.calls)) : "no calls")}
    ${hair()}
    ${label(`top skills · all sessions (${data?.window ?? `${state.usageWindow}d`})`)}
    <div class="insp-list">
      ${(data?.topSkills ?? []).slice(0, 6).map((s) => `<div class="folder"><span class="m">·</span><span class="p">${esc(s.name)}</span><span class="k">${s.calls} ${s.calls === 1 ? "call" : "calls"}</span></div>`).join("") || '<p class="hint">No skill calls in this window.</p>'}
    </div>
    <p class="hint">Counts only skills invoked through the skill tool, not skills loaded from the catalog. No currency anywhere.</p>
    <div class="insp-actions">
      <button class="pill" id="open-transcript" data-path="${esc(selected.transcript)}" style="justify-content:center">Open transcript</button>
    </div>`
    : `<p class="hint">Select a session.</p>`;

  const winSeg = `<div class="seg">${([7, 30, 90] as const).map((days) => `<button data-usage-window="${days}" data-on="${state.usageWindow === days}">${days}d</button>`).join("")}</div>`;
  const scopeNote = state.scope === "global" ? "" : " · this project";
  return `<div class="toolbar"><h1>Usage</h1><span class="counts"><b>${calls} ${calls === 1 ? "call" : "calls"}</b> · ${esc(data?.window ?? `${state.usageWindow}d`)}${scopeNote}</span><span class="spacer"></span>${winSeg}<button class="pill" id="export-usage">Export CSV</button></div>
    <div class="stats">
      <div class="stat"><span class="label">calls</span><span class="value">${calls}</span><span class="hint">skill invocations</span></div>
      <div class="stat"><span class="label">tokens</span><span class="value">${human(tokens)}</span><span class="hint">in and out</span></div>
      <div class="stat"><span class="label">sessions</span><span class="value">${totals?.sessions ?? 0}</span><span class="hint">transcripts read</span></div>
      <div class="stat"><span class="label">cache hit</span><span class="value">${percent(cacheRatio)}</span><span class="hint">of input tokens</span></div>
    </div>
    <div class="list">${tableHead("use-head", ["session", "when", "calls", "tokens"])}<div class="rows">${sessions.length === 0 ? emptyBlock("No sessions in this window.", "Run an agent session that calls a skill, then press r.") : body}</div></div>
    <aside class="insp">${insp}</aside>`;
}

export function visibleNames(): string[] {
  const sessions = state.usage?.sessions ?? [];
  const byDay = new Map<string, typeof sessions>();
  for (const session of sessions) {
    const day = dayOf(session.when);
    byDay.set(day, [...(byDay.get(day) ?? []), session]);
  }
  return [...byDay.entries()].slice(0, 14).flatMap(([, rows]) => rows.slice(0, 12).map((s) => s.id));
}

export function csv(): string {
  const data = state.usage;
  const lines = ["id,when,calls,tokensIn,tokensOut,cacheHit"];
  for (const s of data?.sessions ?? []) {
    lines.push([s.id, new Date(s.when * 1000).toISOString(), s.calls, s.tokensIn, s.tokensOut, s.cacheHit ?? ""].join(","));
  }
  return lines.join("\n") + "\n";
}

export async function exportCsv(): Promise<void> {
  try {
    const path = await saveText("skilldeck-usage.csv", csv());
    state.notice = `wrote ${path}`;
  } catch (err) {
    state.error = String(err);
  }
}

export async function openTranscript(path: string): Promise<void> {
  try {
    await openPath(path);
    state.notice = `opened ${path}`;
  } catch (err) {
    state.error = String(err);
  }
}
