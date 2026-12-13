import { describe, expect, it } from "vitest";

import { chip, chipRow } from "./chips";

describe("chip", () => {
  it("defaults to a plain chip", () => {
    expect(chip("global")).toBe('<span class="chip">global</span>');
    expect(chip("global", "plain")).toBe('<span class="chip">global</span>');
  });

  it("adds the accent class for the accent tone", () => {
    expect(chip("pdf", "accent")).toBe('<span class="chip accent">pdf</span>');
  });
});

describe("chipRow", () => {
  it("wraps the chips in a div", () => {
    expect(chipRow([chip("global"), chip("pdf", "accent")])).toBe(
      '<div class="chips"><span class="chip">global</span><span class="chip accent">pdf</span></div>',
    );
  });

  it("renders an empty wrapper with no chips", () => {
    expect(chipRow([])).toBe('<div class="chips"></div>');
  });
});
