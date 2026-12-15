import { beforeEach, describe, expect, it } from "vitest";

Object.defineProperty(globalThis, "localStorage", {
  value: { getItem: () => null, setItem: () => undefined, removeItem: () => undefined },
  configurable: true,
});
Object.defineProperty(globalThis, "document", {
  value: { getElementById: () => null },
  configurable: true,
});

const { state } = await import("../engine");
const favourites = await import("./favourites");
const onboarding = await import("./onboarding");
const versions = await import("./versions");
const usage = await import("./usage");
const addSource = await import("./add-source");
const importView = await import("./import");

beforeEach(() => {
  state.skills = [];
  state.agents = [];
  state.repos = [];
  state.versions = null;
  state.usage = null;
  state.scope = "global";
  state.usageWindow = 30;
  state.error = "";
  state.notice = "";
  state.selected.versions = "";
  state.selected.usage = "";
});

describe("desktop view UX contracts", () => {
  it("renders Favourites title instead of Skills", () => {
    const html = favourites.render();
    expect(html).toContain("<h1>Favourites</h1>");
    expect(html).not.toContain("<h1>Skills</h1>");
  });

  it("walks through all 4 steps of the interactive guide", () => {
    onboarding.open(0);
    const step0 = onboarding.render();
    expect(step0).toContain("How skilldeck works");
    expect(step0).toContain("~/.agents/library/skills");
    expect(step0).toContain("id=\"onboarding-next\"");

    onboarding.nextStep();
    const step1 = onboarding.render();
    expect(step1).toContain("Your machine scan");
    expect(step1).toContain("agents detected");

    onboarding.nextStep();
    const step2 = onboarding.render();
    expect(step2).toContain("Add your projects");
    expect(step2).toContain('id="onboarding-browse"');

    onboarding.nextStep();
    const step3 = onboarding.render();
    expect(step3).toContain("Daily workflow");
    expect(step3).toContain('data-onboarding-target="add-source"');
    expect(step3).toContain("Add from URL / Folder");
    expect(step3).toContain('id="onboarding-done"');
  });

  it("hides update and pin actions for local-only skills and hides pin for pinned skills", () => {
    state.versions = {
      checkedAt: 1700000000,
      counts: { "local-only": 1, pinned: 1, outdated: 1 },
      items: {
        hand: { status: "local-only", source: null, pinned: "", head: "", note: "" },
        held: { status: "pinned", source: "acme/skills", pinned: "abc1234", head: "def5678", note: "" },
        stale: { status: "outdated", source: "acme/skills", pinned: "abc1234", head: "def5678", note: "" },
      },
    };

    state.selected.versions = "hand";
    const localHtml = versions.render();
    expect(localHtml).toContain('id="versions-refresh"');
    expect(localHtml).not.toContain('id="preview-update"');
    expect(localHtml).not.toContain('id="pin-version"');

    state.selected.versions = "held";
    const pinnedHtml = versions.render();
    expect(pinnedHtml).toContain('id="preview-update"');
    expect(pinnedHtml).not.toContain('id="pin-version"');

    state.selected.versions = "stale";
    const staleHtml = versions.render();
    expect(staleHtml).toContain('id="preview-update"');
    expect(staleHtml).toContain('id="pin-version"');
  });

  it("places Export CSV and window switcher in Usage toolbar with calls column", () => {
    state.usage = {
      window: "30d",
      days: [],
      counts: { alpha: 3 },
      totals: { calls: 3, tokensIn: 1000, tokensOut: 200, cacheRead: 400, cacheHits: 2, sessions: 1 },
      topSkills: [{ name: "alpha", calls: 3 }],
      sessions: [{ id: "sess-12345678", when: 1700000000, calls: 3, tokensIn: 1000, tokensOut: 200, cacheHit: 0.4, transcript: "/tmp/s.jsonl" }],
    };
    state.selected.usage = "sess-12345678";
    const html = usage.render();
    const toolbarEnd = html.indexOf("<div class=\"stats\">");
    const inspStart = html.indexOf("<aside class=\"insp\">");
    expect(html.slice(0, toolbarEnd)).toContain('id="export-usage"');
    expect(html.slice(0, toolbarEnd)).toContain('data-usage-window="7"');
    expect(html.slice(0, toolbarEnd)).toContain('data-usage-window="90"');
    expect(html.slice(inspStart)).not.toContain('id="export-usage"');
    expect(html.slice(inspStart)).toContain("top skills · all sessions");
    expect(html).toContain('<span class="calls">3</span>');
  });

  it("renders unified Add Skill tabs and Back button on both add-source and import views", () => {
    const addHtml = addSource.render();
    const impHtml = importView.render();
    expect(addHtml).toContain("<h1>Add Skill</h1>");
    expect(addHtml).toContain('data-back="skills"');
    expect(addHtml).toContain('data-add-tab="add-source" data-on="true"');
    expect(addHtml).toContain('data-add-tab="import" data-on="false"');
    expect(impHtml).toContain("<h1>Add Skill</h1>");
    expect(impHtml).toContain('data-back="skills"');
    expect(impHtml).toContain('data-add-tab="import" data-on="true"');
  });
});
