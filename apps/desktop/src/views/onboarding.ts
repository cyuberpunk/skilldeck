import { importItems, loadAgents, loadRepos, loadSkills, state } from "../engine";
import { chip } from "../ui/chips";
import { esc } from "../ui/format";

const SKIP_KEY = "skilldeck-onboarding-skip";

// The dry run reports what would be imported without writing anything, so this
// count is the engine answer, not a guess from the screen.
let importable = 0;

export function shouldShow(): boolean {
  return state.skills.length === 0 && state.repos.length === 0 && state.profiles.length === 0 && localStorage.getItem(SKIP_KEY) === null;
}

export async function load(): Promise<void> {
  importable = 0;
  state.error = "";
  try {
    await loadAgents();
    await loadSkills();
    await loadRepos();
    const rows = await importItems(true);
    importable = rows.filter((item) => item.action === "would-import").length;
  } catch (err) {
    // The card shows this instead of the counts, so a broken engine is visible
    // before the first click rather than after it.
    state.error = String(err);
  }
}

export async function skip(): Promise<void> {
  localStorage.setItem(SKIP_KEY, "1");
  state.notice = "Onboarding skipped. Import is still in the sidebar when you want it.";
}

function plural(n: number, one: string, many: string): string {
  return n + " " + (n === 1 ? one : many);
}

function counts(): string {
  const agents = state.agents.length;
  const repos = state.repos.length;
  const names = state.agents.map((agent) => chip(esc(agent.name))).join("");
  const rows = [
    '<div class="folder"><span class="m">1</span><span class="p">Found ' + plural(agents, "agent", "agents") + "</span></div>",
    names.length > 0 ? '<div class="chips">' + names + "</div>" : "",
    '<div class="folder"><span class="m">2</span><span class="p">' + plural(importable, "skill folder", "skill folders") + " can be imported</span></div>",
    '<div class="folder"><span class="m">3</span><span class="p">Choose a repository</span><span class="k">' + repos + " known</span></div>",
  ];
  return '<div class="insp-list">' + rows.join("") + "</div>";
}

export function render(): string {
  const body = state.error ? '<p class="hint">' + esc(state.error) + "</p>" : counts();
  return '<section class="onboarding">' +
    "<h1>skilldeck</h1>" +
    '<p class="hint">One library holds every skill, and each agent folder only links to it, so a skill is installed once and every agent shares it.</p>' +
    body +
    '<div class="insp-actions">' +
    '<button class="pill" id="onboarding-continue" data-tone="primary">Continue to import</button>' +
    '<button class="pill" id="onboarding-skip">Skip for now</button>' +
    "</div>" +
    '<p class="hint">The library lives in ~/.agents/library/skills. Agent folders only link to it.</p>' +
    "</section>";
}
