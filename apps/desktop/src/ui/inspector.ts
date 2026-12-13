// Inspector scaffolding. Values arrive already escaped.

export function label(text: string): string {
  return `<p class="insp-label">${text}</p>`;
}

export function hair(): string {
  return '<div class="hair"></div>';
}

export function kv(key: string, value: string): string {
  return `<div class="kv"><span class="k">${key}</span><span class="v">${value}</span></div>`;
}
