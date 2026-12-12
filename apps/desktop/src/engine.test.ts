import { beforeEach, describe, expect, it } from "vitest";

import type { Skill } from "./engine";

// engine.ts reads browser globals while it initialises, so give node the two
// it touches before the module is imported. The module itself is real.
Object.defineProperty(globalThis, "localStorage", {
  value: { getItem: () => null, setItem: () => undefined, removeItem: () => undefined },
  configurable: true,
});
Object.defineProperty(globalThis, "document", {
  value: { getElementById: () => null },
  configurable: true,
});

const { sortedSkills, state } = await import("./engine");

function skill(name: string, scope: string, tags: string[] = [], owner = ""): Skill {
  return {
    name,
    scope,
    loaded: true,
    global: [],
    project: [],
    owner,
    owners: owner ? [owner] : [],
    favorite: false,
    tags,
    bytes: 0,
    source: "",
  bodyBytes: 0,
    links: {},
  };
}

const ordered: Skill[] = [
  skill("zeta", "project"),
  skill("gamma", "global"),
  skill("beta", "both"),
  skill("alpha", "global"),
  skill("delta", "pool"),
  skill("omega", "ghost"),
];

const searchable: Skill[] = [
  skill("pdf-tools", "project", ["pdf"], "acme"),
  skill("csv-kit", "global", ["data"], "globex"),
  skill("chart", "global", ["pdf"], "initech"),
];

beforeEach(() => {
  state.query = "";
});

describe("sortedSkills ordering", () => {
  it("orders by scope rank, then by name", () => {
    state.skills = ordered;

    expect(sortedSkills().map((s) => s.name)).toEqual([
      "beta",
      "alpha",
      "gamma",
      "zeta",
      "delta",
      "omega",
    ]);
  });

  it("leaves the state list in its original order", () => {
    state.skills = ordered;
    sortedSkills();

    expect(state.skills.map((s) => s.name)).toEqual([
      "zeta",
      "gamma",
      "beta",
      "alpha",
      "delta",
      "omega",
    ]);
  });
});

describe("sortedSkills query filtering", () => {
  beforeEach(() => {
    state.skills = searchable;
  });

  it("matches the name", () => {
    state.query = "csv";

    expect(sortedSkills().map((s) => s.name)).toEqual(["csv-kit"]);
  });

  it("matches the owner", () => {
    state.query = "acme";

    expect(sortedSkills().map((s) => s.name)).toEqual(["pdf-tools"]);
  });

  it("lowercases the query before comparing, so owner and name match in any case", () => {
    state.query = "GLOBEX";

    expect(sortedSkills().map((s) => s.name)).toEqual(["csv-kit"]);
  });

  it("matches a tag and keeps the scope ordering", () => {
    state.query = "pdf";

    expect(sortedSkills().map((s) => s.name)).toEqual(["chart", "pdf-tools"]);
  });

  it("returns nothing when no field matches", () => {
    state.query = "nope";

    expect(sortedSkills()).toEqual([]);
  });

  it("returns everything in order for an empty query", () => {
    expect(sortedSkills().map((s) => s.name)).toEqual(["chart", "csv-kit", "pdf-tools"]);
  });
});
