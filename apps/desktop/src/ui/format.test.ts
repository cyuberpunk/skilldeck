import { describe, expect, it } from "vitest";

import { bytesTokens, esc, folders, human, short } from "./format";
import type { Skill } from "../engine";

function skill(global: string[], project: string[]): Skill {
  return {
    name: "x",
    scope: "both",
    loaded: true,
    global,
    project,
    owner: "",
    owners: [],
    favorite: false,
    tags: [],
    bytes: 0,
    source: "",
  bodyBytes: 0,
    links: {},
  };
}

describe("short", () => {
  it("keeps the first seven characters", () => {
    expect(short("abcdefghij")).toBe("abcdefg");
    expect(short("abcdefg")).toBe("abcdefg");
    expect(short("abc")).toBe("abc");
  });

  it("returns an empty string for nothing", () => {
    expect(short(null)).toBe("");
    expect(short(undefined)).toBe("");
  });
});

describe("esc", () => {
  it("escapes the four HTML characters", () => {
    expect(esc('<a href="/x?a=1&b=2">')).toBe("&lt;a href=&quot;/x?a=1&amp;b=2&quot;&gt;");
  });

  it("escapes ampersands first so entities are escaped again", () => {
    expect(esc("&amp;")).toBe("&amp;amp;");
  });

  it("returns an empty string for nothing", () => {
    expect(esc(null)).toBe("");
    expect(esc(undefined)).toBe("");
  });
});

describe("human", () => {
  it("prints small numbers as they are", () => {
    expect(human(0)).toBe("0");
    expect(human(999)).toBe("999");
  });

  it("uses one decimal and a k suffix from one thousand", () => {
    expect(human(1000)).toBe("1.0k");
    expect(human(1500)).toBe("1.5k");
    expect(human(12500)).toBe("12.5k");
    expect(human(999999)).toBe("1000.0k");
  });

  it("uses one decimal and an m suffix from one million", () => {
    expect(human(1000000)).toBe("1.0m");
    expect(human(1250000)).toBe("1.3m");
  });
});

describe("bytesTokens", () => {
  it("rounds a quarter of the byte count", () => {
    expect(bytesTokens(0)).toBe(0);
    expect(bytesTokens(2)).toBe(1);
    expect(bytesTokens(4)).toBe(1);
    expect(bytesTokens(6)).toBe(2);
    expect(bytesTokens(1000)).toBe(250);
  });
});

describe("folders", () => {
  it("counts the union of global and project folders", () => {
    expect(folders(skill([], []))).toBe(0);
    expect(folders(skill(["a"], []))).toBe(1);
    expect(folders(skill(["a", "b"], ["b", "c"]))).toBe(3);
  });
});
