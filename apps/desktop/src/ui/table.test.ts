import { describe, expect, it } from "vitest";

import { tableHead, tableRow } from "./table";

describe("tableHead", () => {
  it("renders a div with one span per label", () => {
    expect(tableHead("row head", ["Name", "Scope"])).toBe(
      '<div class="row head"><span>Name</span><span>Scope</span></div>',
    );
  });

  it("renders an empty div with no labels", () => {
    expect(tableHead("row head", [])).toBe('<div class="row head"></div>');
  });
});

describe("tableRow", () => {
  it("renders a button with the cells joined verbatim", () => {
    expect(tableRow("row", ['<span class="name">a</span>', "<span>b</span>"])).toBe(
      '<button class="row"><span class="name">a</span><span>b</span></button>',
    );
  });

  it("leaves the opening tag alone when there are no attrs", () => {
    expect(tableRow("row", ["a"], "")).toBe('<button class="row">a</button>');
    expect(tableRow("row", ["a"])).toBe('<button class="row">a</button>');
  });

  it("puts attrs after the class and before the closing bracket", () => {
    expect(tableRow("row", ["a"], 'data-name="pdf"')).toBe(
      '<button class="row" data-name="pdf">a</button>',
    );
  });
});
