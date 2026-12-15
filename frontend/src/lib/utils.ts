import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function label(v?: string | null): string {
  if (!v) return "";
  return v.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export function fmtDate(v?: string | null, withTime = false): string {
  if (!v) return "—";
  const d = new Date(v);
  if (isNaN(d.getTime())) return "—";
  return d.toLocaleString(undefined, withTime
    ? { year: "numeric", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }
    : { year: "numeric", month: "short", day: "numeric" });
}

export function timeAgo(v?: string | null): string {
  if (!v) return "";
  const s = Math.round((Date.now() - new Date(v).getTime()) / 1000);
  if (s < 60) return "just now";
  const m = Math.round(s / 60);
  if (m < 60) return `${m} min ago`;
  const h = Math.round(m / 60);
  if (h < 24) return `${h} h ago`;
  const d = Math.round(h / 24);
  if (d < 30) return `${d} d ago`;
  return fmtDate(v);
}

export function money(min?: number | null, max?: number | null, currency?: string | null, freq?: string | null): string {
  if (min == null && max == null) return "";
  const f = (n: number) => n.toLocaleString();
  const range = min != null && max != null && min !== max ? `${f(min)}–${f(max)}` : f((min ?? max) as number);
  return `${currency || ""} ${range}${freq ? " / " + label(freq).toLowerCase() : ""}`.trim();
}

export function scoreTone(score?: number | null): "green" | "amber" | "red" | "gray" {
  if (score == null) return "gray";
  if (score >= 75) return "green";
  if (score >= 50) return "amber";
  return "red";
}

/** Password policy mirrored from the backend (backend remains authoritative). */
export function passwordProblems(pw: string): string[] {
  const out: string[] = [];
  if (pw.length < 10) out.push("at least 10 characters");
  const classes = [/[a-z]/, /[A-Z]/, /[0-9]/, /[^A-Za-z0-9]/].filter((r) => r.test(pw)).length;
  if (classes < 3) out.push("3 of: lowercase, uppercase, digit, symbol");
  return out;
}
