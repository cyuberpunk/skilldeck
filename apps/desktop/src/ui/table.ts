// Table primitives. Head is 40 px, every body row is 36 px (DESIGN.md 3.3).

export function tableHead(className: string, labels: string[]): string {
  return `<div class="${className}">${labels.map((label) => `<span>${label}</span>`).join("")}</div>`;
}

export function tableRow(className: string, cells: string[], attrs = ""): string {
  return `<button class="${className}"${attrs ? " " + attrs : ""}>${cells.join("")}</button>`;
}
