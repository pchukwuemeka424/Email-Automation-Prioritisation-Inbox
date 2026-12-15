import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatDate(iso: string | Date | null | undefined): string {
  if (!iso) return "—";
  const d = typeof iso === "string" ? new Date(iso) : iso;
  if (Number.isNaN(d.getTime())) return "—";
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(d);
}

export function formatRelative(iso: string | Date): string {
  const d = typeof iso === "string" ? new Date(iso) : iso;
  const diff = d.getTime() - Date.now();
  const abs = Math.abs(diff);
  const rtf = new Intl.RelativeTimeFormat(undefined, { numeric: "auto" });
  if (abs < 60_000) return rtf.format(Math.round(diff / 1000), "second");
  if (abs < 3_600_000) return rtf.format(Math.round(diff / 60_000), "minute");
  if (abs < 86_400_000) return rtf.format(Math.round(diff / 3_600_000), "hour");
  return rtf.format(Math.round(diff / 86_400_000), "day");
}

export function priorityLabel(score: number | null | undefined): string {
  if (score == null) return "Unknown";
  if (score >= 90) return "Critical";
  if (score >= 75) return "High";
  if (score >= 45) return "Medium";
  if (score >= 20) return "Low";
  return "Unimportant";
}

export function priorityColor(score: number | null | undefined): string {
  if (score == null) return "bg-slate-200 text-slate-700";
  if (score >= 90) return "bg-red-50 text-destructive";
  if (score >= 75) return "bg-orange-50 text-warning";
  if (score >= 45) return "bg-amber-50 text-amber-700";
  if (score >= 20) return "bg-brand-faint text-brand";
  return "bg-slate-100 text-slate-600";
}