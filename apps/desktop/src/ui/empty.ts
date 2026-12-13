// Empty and error blocks shared by every list, so the copy stays in one place.

export function emptyBlock(message: string, detail = ""): string {
  return `<div class="empty"><p>${message}</p>${detail ? `<p class="hint">${detail}</p>` : ""}</div>`;
}

export function errorBlock(message: string): string {
  return `<div class="error-banner" role="alert"><span class="label">engine error</span><span class="text">${message}</span><button class="pill" id="error-retry">Retry</button></div>`;
}
