// CheckRow from DESIGN.md section 5: 18 px box, radius 6, label plus an optional hint.
import { esc } from "./format";

export function checkboxRow(input: {
  name: string;
  label: string;
  hint?: string;
  checked: boolean;
  scope: "global" | "project";
}): string {
  const hint = input.hint ? `<span class="hint">${esc(input.hint)}</span>` : "";
  return `<label class="checkrow" data-check="${esc(input.name)}" data-check-scope="${input.scope}"><input type="checkbox" aria-label="${esc(input.label)}"${input.checked ? " checked" : ""}><span class="label">${esc(input.label)}</span>${hint}</label>`;
}
