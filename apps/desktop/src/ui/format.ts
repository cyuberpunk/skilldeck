import type { Skill } from "../engine";

export function short(value: string | null | undefined): string {
  return (value ?? "").slice(0, 7);
}

export function esc(value: string | null | undefined): string {
  return String(value ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

export function human(n: number): string {
  if (n >= 1_000_000) return (n / 1_000_000).toFixed(1) + "m";
  if (n >= 1000) return (n / 1000).toFixed(1) + "k";
  return String(n);
}

export function bytesTokens(bytes: number): number {
  return Math.round(bytes / 4);
}

export function folders(skill: Skill): number {
  return new Set([...skill.global, ...skill.project]).size;
}
