"use client";

import { useState } from "react";
import Link from "next/link";
import { MoreHorizontal, Star } from "lucide-react";
import { EmptyState } from "@/components/ui/empty-state";
import type { EmailListItem } from "@/lib/types";
import { cn, formatRelative } from "@/lib/utils";

export function EmailCards({
  emails,
  loading,
  error,
}: {
  emails: EmailListItem[];
  loading?: boolean;
  error?: string | null;
}) {
  const [selected, setSelected] = useState<Record<string, boolean>>({});
  const [starred, setStarred] = useState<Record<string, boolean>>({});

  if (loading) {
    return (
      <div className="rounded-2xl border border-border bg-white px-4 py-16 text-center text-sm text-muted-foreground shadow-card">
        Loading emails…
      </div>
    );
  }

  if (error) {
    return (
      <p className="rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
        {error}
      </p>
    );
  }

  if (!emails.length) {
    return (
      <EmptyState
        title="No emails in this view"
        description="Try another tab or reset filters. Promotions stay filtered out."
      />
    );
  }

  return (
    <ul className="space-y-3">
      {emails.map((email) => (
        <li
          key={email.id}
          className="rounded-2xl border border-border bg-white p-4 shadow-card transition-shadow hover:shadow-panel sm:p-5"
        >
          <div className="flex items-start gap-3 sm:gap-4">
            <div className="flex shrink-0 items-center gap-2 pt-1">
              <input
                type="checkbox"
                checked={!!selected[email.id]}
                onChange={() =>
                  setSelected((s) => ({ ...s, [email.id]: !s[email.id] }))
                }
                className="h-4 w-4 rounded border-border text-brand focus:ring-brand"
                aria-label={`Select ${email.subject || "email"}`}
              />
              <button
                type="button"
                className={cn(
                  "rounded p-0.5",
                  starred[email.id]
                    ? "text-brand"
                    : "text-slate-300 hover:text-brand"
                )}
                onClick={() =>
                  setStarred((s) => ({ ...s, [email.id]: !s[email.id] }))
                }
                aria-label={starred[email.id] ? "Unstar" : "Star"}
              >
                <Star
                  className={cn("h-4 w-4", starred[email.id] && "fill-current")}
                />
              </button>
            </div>

            <Link href={`/dashboard/emails/${email.id}`} className="min-w-0 flex-1">
              <p className="font-semibold text-navy hover:text-brand">
                {email.subject || "(No subject)"}
              </p>
              <p className="mt-1 truncate text-sm text-muted-foreground">
                {email.sender.name
                  ? `${email.sender.name} · ${email.sender.email}`
                  : email.sender.email}
              </p>
              {(email.ai_summary || email.snippet) && (
                <p className="mt-2 line-clamp-2 text-sm leading-relaxed text-slate-500">
                  {email.ai_summary || email.snippet}
                </p>
              )}
            </Link>

            <div className="flex shrink-0 flex-col items-end gap-3">
              {email.requires_action ? (
                <span className="rounded-full bg-red-50 px-2.5 py-1 text-[11px] font-semibold text-accent-red">
                  Action Required
                </span>
              ) : email.classification === "CRITICAL" ||
                (email.priority_score ?? 0) >= 90 ? (
                <span className="rounded-full bg-red-50 px-2.5 py-1 text-[11px] font-semibold text-accent-red">
                  Critical
                </span>
              ) : email.classification === "HIGH" ||
                (email.priority_score ?? 0) >= 75 ? (
                <span className="rounded-full bg-orange-50 px-2.5 py-1 text-[11px] font-semibold text-warning">
                  High
                </span>
              ) : (
                <span className="rounded-full bg-brand-faint px-2.5 py-1 text-[11px] font-semibold text-brand-deep">
                  Medium
                </span>
              )}
              <div className="flex items-center gap-2">
                {email.nearest_deadline ? (
                  <span className="text-xs font-medium text-accent-purple">
                    Due {formatRelative(email.nearest_deadline)}
                  </span>
                ) : null}
                <span className="text-xs text-muted-foreground">
                  {formatRelative(email.received_at)}
                </span>
                <Link
                  href={`/dashboard/emails/${email.id}`}
                  className="rounded-lg p-1 text-slate-400 hover:bg-surface hover:text-navy"
                  aria-label="More"
                >
                  <MoreHorizontal className="h-4 w-4" />
                </Link>
              </div>
            </div>
          </div>
        </li>
      ))}
    </ul>
  );
}
