import { importItems, loadAgents, loadRepos, loadSkills, state } from "../engine";
import { chip } from "../ui/chips";
import { esc } from "../ui/format";
import { icon } from "../ui/icons";

const DONE_KEY = "skilldeck-guide-done";
const LEGACY_SKIP_KEY = "skilldeck-onboarding-skip";

export type GuideStep = 0 | 1 | 2 | 3;

const STEPS: Array<{ title: string; subtitle: string }> = [
  { title: "How skilldeck works", subtitle: "One library, shared links, explicit Sync." },
  { title: "Your machine scan", subtitle: "Agents, skills, and folders detected right now." },
  { title: "Add your projects", subtitle: "Link skills globally or per repository." },
  { title: "Daily workflow", subtitle: "The four actions you will actually use." },
];

let step: GuideStep = 0;
let importable = 0;
let conflicts = 0;

export function currentStep(): GuideStep {
  return step;
}

export function setStep(next: number): void {
  const clamped = Math.max(0, Math.min(STEPS.length - 1, Math.trunc(next)));
  step = clamped as GuideStep;
}

export function nextStep(): void {
  setStep(step + 1);
}

export function prevStep(): void {
  setStep(step - 1);
}

export function open(start: GuideStep = 0): void {
  step = start;
}

// Auto-show once on first launch even if the user already has skills or repos
// on disk, because existing users still need the mental model.
export function shouldShow(): boolean {
  return localStorage.getItem(DONE_KEY) === null && localStorage.getItem(LEGACY_SKIP_KEY) === null;
}

export async function load(): Promise<void> {
  importable = 0;
  conflicts = 0;
  state.error = "";
  try {
    await loadAgents();
    await loadSkills();
    await loadRepos();
    const rows = await importItems(true);
    importable = rows.filter((item) => item.action === "would-import").length;
    conflicts = rows.filter((item) => item.conflict).length;
  } catch (err) {
    state.error = String(err);
  }
}

export async function finish(): Promise<void> {
  localStorage.setItem(DONE_KEY, "1");
  localStorage.setItem(LEGACY_SKIP_KEY, "1");
  state.notice = "Guide saved. Press ? or click the help icon anytime to reopen it.";
}

export async function skip(): Promise<void> {
  localStorage.setItem(DONE_KEY, "1");
  localStorage.setItem(LEGACY_SKIP_KEY, "1");
  state.notice = "Guide dismissed. Press ? or click the help icon in the top bar anytime.";
}

function plural(n: number, one: string, many: string): string {
  return `${n} ${n === 1 ? one : many}`;
}

function stepper(): string {
  const items = STEPS.map((entry, idx) => {
    const done = idx < step;
    const active = idx === step;
    return `<button type="button" class="guide-step" data-guide-step="${idx}" data-active="${active}" data-done="${done}">` +
      `<span class="guide-num">${done ? icon("check", 11) : idx + 1}</span>` +
      `<span class="guide-title">${esc(entry.title)}</span>` +
      "</button>";
  }).join("");
  return `<nav class="guide-stepper" aria-label="Guide steps">${items}</nav>`;
}

function stepConcept(): string {
  return `<div class="guide-diagram">
      <div class="guide-node">
        <span class="guide-k">1 · library (single copy)</span>
        <b>~/.agents/library/skills</b>
        <p>Every installed skill lives here once. Turning a skill off never deletes it from your library.</p>
      </div>
      <div class="guide-arrow" aria-hidden="true">→</div>
      <div class="guide-node">
        <span class="guide-k">2 · links (global or project)</span>
        <b>.claude/skills · .dsh/skills · .agents/skills</b>
        <p>Agents only receive symlinks. Turn a skill on globally for every repo, or per project for one repo.</p>
      </div>
      <div class="guide-arrow" aria-hidden="true">→</div>
      <div class="guide-node">
        <span class="guide-k">3 · stage &amp; sync</span>
        <b>Review changes, then click Sync</b>
        <p>Toggles stage changes first so you see the exact delta before anything touches disk.</p>
      </div>
    </div>
    <div class="guide-glossary">
      <div><b>Global</b><span>Active in every project on this machine.</span></div>
      <div><b>Project</b><span>Active only inside the repo picked in the top bar.</span></div>
      <div><b>Protected</b><span>Whitelist: stays on across profile switches and bulk off.</span></div>
      <div><b>Profile</b><span>Saved preset of skills + MCP servers you can switch in one click.</span></div>
    </div>`;
}

function stepScan(): string {
  const agents = state.agents.length;
  const on = state.skills.filter((s) => s.loaded).length;
  const names = state.agents.map((agent) => chip(esc(agent.name))).join("");
  const importCta = importable > 0
    ? `<button class="pill" data-guide-go="import" data-tone="primary">Import ${plural(importable, "folder", "folders")} into library</button>`
    : `<button class="pill" data-guide-go="add-source">Add skill from URL / Folder</button>`;
  return `<div class="guide-metrics">
      <div class="guide-metric"><b>${agents}</b><span>agents detected</span></div>
      <div class="guide-metric"><b>${state.skills.length}</b><span>skills in library (${on} active)</span></div>
      <div class="guide-metric"><b>${importable}</b><span>local folders ready to import</span></div>
    </div>
    ${names ? `<div class="chips">${names}</div>` : `<p class="hint">No agent folders found yet. Install an agent or add a custom path later.</p>`}
    <div class="guide-callout">
      <p>${importable > 0
        ? `Found ${plural(importable, "real skill folder", "real skill folders")} outside the library${conflicts > 0 ? ` (${plural(conflicts, "conflict", "conflicts")})` : ""}. Importing moves each into the library and replaces it with a symlink.`
        : "All detected agent folders are already clean. You can install new skills from GitHub or a local folder anytime."}</p>
      ${importCta}
    </div>`;
}

function stepRepos(): string {
  const repoRows = state.repos.slice(0, 5).map((repo) => {
    const label = repo.path.replace(/^\/Users\/[^/]+/, "~");
    return `<div class="folder"><span class="m">${icon("folder", 12)}</span><span class="p">${esc(label)}</span><button class="pill" data-guide-repo="${esc(repo.path)}">Open project</button></div>`;
  }).join("");
  const more = state.repos.length > 5 ? `<p class="hint">+${state.repos.length - 5} more repos available in the top scope switcher.</p>` : "";
  return `<p class="guide-lead">Use the <b>scope chip</b> in the top bar (or press <code>⌘O</code>) to switch between <b>global</b> and any project repository.</p>
    <div class="folder onboarding-repo"><span class="m">${icon("plus", 12)}</span><span class="p">Add a project folder</span><span class="k">${state.repos.length} known</span><button class="pill" id="onboarding-browse">Choose folder</button></div>
    ${repoRows ? `<div class="insp-list guide-repos">${repoRows}</div>${more}` : `<p class="hint">No repositories tracked yet. You can add one now or stay in Global scope.</p>`}`;
}

function stepWorkflow(): string {
  const target = importable > 0 ? "import" : "add-source";
  const cta = importable > 0 ? "Continue to import" : "Add from URL / Folder";
  return `<div class="guide-tasks">
      <div class="guide-task">
        <b>1. Turn a skill on or off</b>
        <p>Click any skill in <b>Skills</b>, flip the <b>Global</b> or <b>This project</b> quick switch in the right panel, then click <b>Sync</b>.</p>
        <button class="pill" data-guide-go="skills">Open Skills</button>
      </div>
      <div class="guide-task">
        <b>2. Install or import skills</b>
        <p>Use <b>+ Add Skill</b> to fetch from a GitHub repo / local folder, or import existing folders from your agents.</p>
        <button class="pill" id="onboarding-continue" data-onboarding-target="${target}">${cta}</button>
      </div>
      <div class="guide-task">
        <b>3. Control MCP prompt cost</b>
        <p>Open <b>MCP</b> to see exact token cost per server before toggling it on.</p>
        <button class="pill" data-guide-go="mcp">Open MCP</button>
      </div>
      <div class="guide-task">
        <b>4. Save a reusable Profile</b>
        <p>Once your active skills feel right, save them as a <b>Profile</b> to switch setups in one click.</p>
        <button class="pill" data-guide-go="profiles">Open Profiles</button>
      </div>
    </div>
    <p class="hint">Shortcuts: <code>1-7</code> switch views · <code>⌘O</code> switch scope · <code>/</code> search · <code>↑/↓</code> move selection · <code>?</code> reopen this guide.</p>`;
}

function bodyFor(active: GuideStep): string {
  if (state.error) return `<p class="hint">${esc(state.error)}</p>`;
  if (active === 0) return stepConcept();
  if (active === 1) return stepScan();
  if (active === 2) return stepRepos();
  return stepWorkflow();
}

export function render(): string {
  const meta = STEPS[step];
  const first = step === 0;
  const last = step === STEPS.length - 1;
  return `<section class="onboarding"><div class="onboarding-card">
    <div class="guide-head">
      <div><p class="guide-eyebrow">interactive guide · step ${step + 1} of ${STEPS.length}</p><h1>${esc(meta.title)}</h1><p class="hint">${esc(meta.subtitle)}</p></div>
      <button class="pill" id="onboarding-skip">${last ? "Close" : "Skip guide"}</button>
    </div>
    ${stepper()}
    <div class="guide-body">${bodyFor(step)}</div>
    <div class="guide-foot">
      <button class="pill" id="onboarding-prev"${first ? " disabled" : ""}>← Back</button>
      <span class="spacer"></span>
      ${last
        ? `<button class="pill" id="onboarding-done" data-tone="primary">Start using skilldeck</button>`
        : `<button class="pill" id="onboarding-next" data-tone="primary">Next: ${esc(STEPS[step + 1].title)} →</button>`}
    </div>
  </div></section>`;
}
