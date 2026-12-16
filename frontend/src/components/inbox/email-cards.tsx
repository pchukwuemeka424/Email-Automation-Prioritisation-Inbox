"use client";

import { useState } from "react";
import Link from "next/link";
import { Star } from "lucide-react";
import { EmptyState } from "@/components/ui/empty-state";
import { StatusChip } from "@/components/ui/status-chip";
import { AlertBanner } from "@/components/ui/alert-banner";
import type { EmailListItem } from "@/lib/types";
import { cn, formatRelative } from "@/lib/utils";

function chipFor(email: EmailListItem) {
  if (email.requires_action) {
    return { label: "Action required", tone: "danger" as const };
  }
  if (email.classification === "CRITICAL" || (email.priority_score ?? 0) >= 90) {
    return { label: "Critical", tone: "danger" as const };
  }
  if (email.classification === "HIGH" || (email.priority_score ?? 0) >= 75) {
    return { label: "High", tone: "warning" as const };
  }
  return { label: "Medium", tone: "brand" as const };
}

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
      <div className="panel px-4 py-16 text-center text-sm text-muted-foreground">
        Loading emails…
      </div>
    );
  }

  if (error) {
    return <AlertBanner>{error}</AlertBanner>;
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
    <ul className="panel divide-y divide-border overflow-hidden">
      {emails.map((email) => {
        const chip = chipFor(email);
        return (
          <li key={email.id} className="px-4 py-3.5 sm:px-5">
            <div className="flex items-start gap-3">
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

              <Link
                href={`/dashboard/emails/${email.id}`}
                className="min-w-0 flex-1"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <p className="font-semibold text-navy hover:text-brand-deep">
                    {email.subject || "(No subject)"}
                  </p>
                  <StatusChip tone={chip.tone}>{chip.label}</StatusChip>
                </div>
                <p className="mt-1 truncate text-sm text-muted-foreground">
                  {email.sender.name
                    ? `${email.sender.name} · ${email.sender.email}`
                    : email.sender.email}
                </p>
                {(email.ai_summary || email.snippet) && (
                  <p className="mt-1.5 line-clamp-2 text-sm leading-relaxed text-slate-500">
                    {email.ai_summary || email.snippet}
                  </p>
                )}
                <div className="mt-2 flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
                  {email.nearest_deadline ? (
                    <span className="font-medium text-accent-purple">
                      Due {formatRelative(email.nearest_deadline)}
                    </span>
                  ) : null}
                  <span>{formatRelative(email.received_at)}</span>
                </div>
              </Link>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
