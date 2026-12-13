import { beforeEach, describe, expect, it } from "vitest";

import type { Skill } from "../engine";

// engine.ts reads browser globals while it initialises, so give node the two it
// touches before the module is imported.
Object.defineProperty(globalThis, "localStorage", {
  value: { getItem: () => null, setItem: () => undefined, removeItem: () => undefined },
  configurable: true,
});
Object.defineProperty(globalThis, "document", {
  value: { getElementById: () => null },
  configurable: true,
});

const { state } = await import("../engine");
const { closeRepair, discardStaged, openRepair, render, repairVisible, stagedChanges, toggleLink, turnOffAllGlobal, turnOffEverywhere, visibleSkillNames } = await import("./skills");

function skill(name: string, patch: Partial<Skill> = {}): Skill {
  return {
    name,
    scope: "off",
    loaded: false,
    global: [],
    project: [],
    owner: "local (hand-written)",
    owners: [],
    favorite: false,
    tags: [],
    bytes: 400,
    source: "",
    bodyBytes: 100,
    links: {},
    ...patch,
  };
}

function reset(): void {
  closeRepair();
  discardStaged();
  state.skills = [];
  state.agents = [];
  state.archived = [];
  state.mcp = [];
  state.versions = null;
  state.group = "scope";
  state.collapsed = [];
  state.query = "";
  state.scope = "global";
  state.protectedSkills = [];
  state.selected.skills = "";
}

describe("skills render", () => {
  beforeEach(reset);

  it("marks every scope in the list, duplicates included", () => {
    state.scope = "/project/franplus";
    state.skills = [
      skill("copied", { scope: "both", global: [".agents/skills"], project: [".agents/skills"], links: { ".agents/skills": "dir" } }),
      skill("authored", { scope: "project", project: [".agents/skills"], links: { ".agents/skills": "dir" } }),
      skill("linked", { scope: "project", project: [".claude/skills"], links: { ".claude/skills": "link" } }),
      skill("fromglobal", { scope: "both", global: [".agents/skills"], project: [".claude/skills"], links: { ".agents/skills": "link", ".claude/skills": "link" } }),
      skill("globalone", { scope: "global", global: [".agents/skills"], links: { ".agents/skills": "link" } }),
    ];
    const html = render();
    expect(html).toContain('data-tone="dupe"');
    expect(html).toContain('data-tone="source"');
    expect(html).toContain('data-tone="link"');
    expect(html).toContain('data-tone="both"');
    expect(html).toContain('data-tone="global"');
    expect(html).toContain("Duplicate data");
  });

  it("groups the project copy under the repository header, not under pool", () => {
    state.scope = "/project/franplus";
    state.skills = [skill("p", { scope: "project", project: [".agents/skills"], links: { ".agents/skills": "dir" } })];
    const html = render();
    expect(html).toContain("~/franplus/{.agents}/skills");
    expect(html).not.toContain(">pool<");
  });

  it("groups collection by the source label with its original capitalization", () => {
    state.group = "collection";
    state.skills = [
      skill("a", { owner: "obra/superpowers" }),
      skill("b", { owner: "obra/superpowers" }),
      skill("c", { owner: "local (hand-written)" }),
    ];
    const html = render();
    expect(html).toContain("obra/superpowers");
    expect(html).toContain("local (hand-written)");
    expect(html.indexOf("obra/superpowers")).toBeLessThan(html.indexOf("local (hand-written)"));
  });

  it("renders one flat alphabetical list with the scope legend", () => {
    state.group = "flat";
    state.scope = "/project/franplus";
    state.skills = [
      skill("zeta", { scope: "project", project: [".agents/skills"], links: { ".agents/skills": "dir" } }),
      skill("alpha", { scope: "global", global: [".agents/skills"], links: { ".agents/skills": "link" } }),
    ];
    const html = render();
    expect(html).toContain("flat-legend");
    expect(html.indexOf("alpha")).toBeLessThan(html.indexOf("zeta"));
    expect(html).not.toContain("data-collapse");
  });

  it("stages a link change until Sync, then renders the pending row", async () => {
    state.scope = "global";
    state.selected.skills = "linked";
    state.skills = [skill("linked", { scope: "global", global: [".agents/skills"], links: { ".agents/skills": "link" } })];
    await toggleLink("linked", ".agents/skills", true, "global");
    const html = render();
    expect(html).toContain('data-staged="1"');
    expect(html).toContain("1 change staged");
    expect(html).toContain('data-pending="true"');
    expect(html).toContain("Sync 1");
  });

  it("keeps the same relative root separate in project and global", async () => {
    state.scope = "/project/franplus";
    state.selected.skills = "twin";
    state.skills = [skill("twin", {
      scope: "both",
      global: [".agents/skills"],
      project: [".agents/skills"],
      links: { ".agents/skills": "link" },
      targets: [
        { root: ".agents/skills", scope: "global", kind: "link", path: "/home/u/.agents/skills/twin" },
        { root: ".agents/skills", scope: "project", kind: "link", path: "/project/franplus/.agents/skills/twin" },
      ],
    })];
    await toggleLink("twin", ".agents/skills", true, "project");
    expect(stagedChanges()).toHaveLength(1);
    expect(stagedChanges()[0]).toMatchObject({ root: ".agents/skills", scope: "project", on: false, repo: "/project/franplus" });
    await toggleLink("twin", ".agents/skills", true, "global");
    expect(stagedChanges().map((change) => change.scope).sort()).toEqual(["global", "project"]);
    expect(stagedChanges().find((change) => change.scope === "global")?.repo).toBe(".");
    const html = render();
    expect(html).toContain('data-link-scope="project"');
    expect(html).toContain("/project/franplus/.agents/skills/twin");
    expect(html).toContain("2 changes staged");
  });

  it("stages both scopes when turning a skill off everywhere", async () => {
    state.scope = "/project/franplus";
    state.skills = [skill("twin", {
      scope: "both",
      global: [".agents/skills"],
      project: [".claude/skills"],
      targets: [
        { root: ".agents/skills", scope: "global", kind: "link", path: "/home/u/.agents/skills/twin" },
        { root: ".claude/skills", scope: "project", kind: "link", path: "/project/franplus/.claude/skills/twin" },
      ],
    })];
    await turnOffEverywhere("twin");
    expect(stagedChanges()).toHaveLength(2);
    expect(stagedChanges().map((change) => change.scope).sort()).toEqual(["global", "project"]);
  });

  it("draws a project root from targets even without an installed agent", () => {
    state.scope = "/project/franplus";
    state.skills = [skill("hidden", {
      scope: "project",
      project: [".codex/skills"],
      links: { ".codex/skills": "link" },
      targets: [{ root: ".codex/skills", scope: "project", kind: "link", path: "/project/franplus/.codex/skills/hidden" }],
    })];
    const html = render();
    expect(html).toContain(".codex/skills");
    expect(html).toContain('data-tone="link"');
  });

  it("switches the inspector between the merged active in list and the skill tree", () => {
    state.scope = "/project/franplus";
    state.selected.skills = "authored";
    state.agents = [
      { key: "claude", name: "Claude Code", installed: true, binary: "claude", manager: "", version: "", home: "", skillRoots: [], skills: 1, mcp: 0, globalPath: ".agents/skills", projectPath: ".claude/skills" },
      { key: "grok", name: "Grok", installed: true, binary: "grok", manager: "", version: "", home: "", skillRoots: [], skills: 0, mcp: 0, globalPath: ".agents/skills", projectPath: ".grok/skills" },
    ];
    state.skills = [skill("authored", {
      scope: "project",
      project: [".claude/skills"],
      links: { ".claude/skills": "dir" },
      targets: [{ root: ".claude/skills", scope: "project", kind: "dir", path: "/project/franplus/.claude/skills/authored" }],
    })];
    const html = render();
    expect(html).toContain("active in · 1 of");
    expect(html).toContain("stored in");
    expect(html).toContain('data-link-scope="project"');
    expect(html).toContain("/project/franplus/.claude/skills/authored");
    expect(html).toContain("panel-tree");
    expect(html).toContain("Duplicate data");
    expect(html).not.toContain(">dir<");
    expect(html).not.toContain(">link<");
  });

  it("refuses to stage a real folder as a link", async () => {
    state.scope = "/project/franplus";
    state.selected.skills = "impeccable";
    state.agents = [
      { key: "claude", name: "Claude Code", installed: true, binary: "claude", manager: "", version: "", home: "", skillRoots: [], skills: 1, mcp: 0, globalPath: ".agents/skills", projectPath: ".claude/skills" },
    ];
    state.skills = [skill("impeccable", {
      scope: "both",
      global: [".agents/skills"],
      project: [".claude/skills"],
      links: { ".agents/skills": "link", ".claude/skills": "dir" },
      targets: [
        { root: ".agents/skills", scope: "global", kind: "link", path: "/home/u/.agents/skills/impeccable" },
        { root: ".claude/skills", scope: "project", kind: "dir", path: "/project/franplus/.claude/skills/impeccable" },
      ],
    })];
    const html = render();
    expect(html).toContain('data-real="true"');
    expect(html).toContain('disabled aria-disabled="true"');
    await toggleLink("impeccable", ".claude/skills", true, "project");
    expect(stagedChanges()).toHaveLength(0);
    expect(state.notice).toContain("real folder");
  });

  it("walks the keyboard in the order the groups paint", () => {
    state.scope = "/project/franplus";
    state.group = "scope";
    state.skills = [
      skill("zeta", { scope: "project", project: [".agents/skills"], links: { ".agents/skills": "dir" } }),
      skill("alpha", { scope: "global", global: [".agents/skills"], links: { ".agents/skills": "link" } }),
      skill("beta", { scope: "both", global: [".agents/skills"], project: [".agents/skills"], links: { ".agents/skills": "dir" } }),
    ];
    expect(visibleSkillNames()).toEqual(["beta", "zeta", "alpha"]);
    state.collapsed = ["global"];
    expect(visibleSkillNames()).toEqual(["beta", "zeta"]);
    state.group = "flat";
    expect(visibleSkillNames()).toEqual(["alpha", "beta", "zeta"]);
  });

  it("opens the repair panel and stages every global link off", async () => {
    state.scope = "global";
    state.skills = [
      skill("linked", { scope: "global", global: [".agents/skills"], links: { ".agents/skills": "link" } }),
      skill("second", { scope: "global", global: [".claude/skills"], links: { ".claude/skills": "link" } }),
    ];
    openRepair();
    const html = render();
    expect(repairVisible()).toBe(true);
    expect(html).toContain("Repair &amp; maintain");
    expect(html).toContain("Turn off all global");
    expect(html).toContain('aria-expanded="true"');
    await turnOffAllGlobal();
    expect(repairVisible()).toBe(false);
    expect(stagedChanges()).toHaveLength(2);
    expect(stagedChanges().every((change) => change.scope === "global" && change.on === false)).toBe(true);
    expect(state.notice).toContain("staged off for 2 global links");
  });

  it("keeps whitelisted tools on during a bulk off", async () => {
    state.scope = "global";
    state.protectedSkills = ["linked"];
    state.skills = [
      skill("linked", { scope: "global", global: [".agents/skills"], links: { ".agents/skills": "link" } }),
      skill("second", { scope: "global", global: [".claude/skills"], links: { ".claude/skills": "link" } }),
    ];
    await turnOffAllGlobal();
    expect(stagedChanges()).toHaveLength(1);
    expect(stagedChanges()[0].name).toBe("second");
    expect(state.notice).toContain("kept 1 protected tool");
  });

  it("says which tools it kept when nothing is left to stage", async () => {
    state.scope = "global";
    state.protectedSkills = ["linked"];
    state.skills = [
      skill("linked", { scope: "global", global: [".agents/skills"], links: { ".agents/skills": "link" } }),
    ];
    await turnOffAllGlobal();
    expect(stagedChanges()).toHaveLength(0);
    expect(state.notice).toContain("kept 1 protected tool");
  });

  it("offers project repair only outside the global scope", () => {
    state.scope = "/project/franplus";
    openRepair();
    const html = render();
    expect(html).toContain("Repair project");
    expect(html).not.toContain("Turn off all global");
  });
});
