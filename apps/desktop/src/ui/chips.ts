// Chips carry a scope or a tag. Labels arrive already escaped.

export function chip(label: string, tone: "plain" | "accent" = "plain"): string {
  return `<span class="chip${tone === "accent" ? " accent" : ""}">${label}</span>`;
}

export function chipRow(items: string[]): string {
  return `<div class="chips">${items.join("")}</div>`;
}
