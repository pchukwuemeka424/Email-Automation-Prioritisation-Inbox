"use client";

import { useState } from "react";
import Link from "next/link";
import { Paperclip, Star } from "lucide-react";
import { EmptyState } from "@/components/ui/empty-state";
import { StatusChip } from "@/components/ui/status-chip";
import { AlertBanner } from "@/components/ui/alert-banner";
import type { EmailListItem } from "@/lib/types";
import { cn, formatRelative, priorityLabel } from "@/lib/utils";

function priorityBar(score: number | null | undefined, requiresAction: boolean) {
  if (requiresAction || (score != null && score >= 90)) return "bg-destructive";
  if (score != null && score >= 75) return "bg-warning";
  if (score != null && score >= 45) return "bg-brand";
  return "bg-slate-300";
}

function priorityBadge(email: EmailListItem) {
  if (email.requires_action) {
    return { label: "Action", tone: "danger" as const };
  }
  const label = email.classification
    ? email.classification.charAt(0) + email.classification.slice(1).toLowerCase()
    : priorityLabel(email.priority_score);
  if ((email.priority_score ?? 0) >= 90 || email.classification === "CRITICAL") {
    return { label, tone: "danger" as const };
  }
  if ((email.priority_score ?? 0) >= 75 || email.classification === "HIGH") {
    return { label, tone: "warning" as const };
  }
  return {
    label: label === "MEDIUM" || label === "Medium" ? "Medium" : label,
    tone: "brand" as const,
  };
}

export function EmailList({
  emails,
  loading,
  error,
  title,
}: {
  emails: EmailListItem[];
  loading?: boolean;
  error?: string | null;
  title?: string;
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
        title="No important emails yet"
        description="Promotions and spam are hidden. When medium, high, or critical mail arrives, it will show here."
      />
    );
  }

  return (
    <div className="panel overflow-hidden">
      {title ? (
        <div className="border-b border-border px-5 py-4">
          <h2 className="text-sm font-semibold text-navy">{title}</h2>
        </div>
      ) : null}
      <ul className="divide-y divide-border">
        {emails.map((email) => {
          const badge = priorityBadge(email);
          return (
            <li key={email.id} className="group relative">
              <div
                className={cn(
                  "absolute inset-y-0 left-0 w-1",
                  priorityBar(email.priority_score, email.requires_action)
                )}
              />
              <div className="flex items-start gap-3 px-4 py-3.5 pl-5 sm:gap-4 sm:px-5 sm:pl-6">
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
                      "rounded p-0.5 transition-colors",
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
                      className={cn(
                        "h-4 w-4",
                        starred[email.id] && "fill-current"
                      )}
                    />
                  </button>
                </div>

                <Link
                  href={`/dashboard/emails/${email.id}`}
                  className="min-w-0 flex-1"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="font-semibold text-navy group-hover:text-brand-deep">
                      {email.subject || "(No subject)"}
                    </p>
                    {email.has_attachments ? (
                      <Paperclip className="h-3.5 w-3.5 text-slate-400" />
                    ) : null}
                  </div>
                  <p className="mt-1 truncate text-sm text-muted-foreground">
                    {email.sender.name
                      ? `${email.sender.name} · ${email.sender.email}`
                      : email.sender.email}
                  </p>
                  {email.ai_summary || email.snippet ? (
                    <p className="mt-1.5 line-clamp-2 text-sm leading-relaxed text-slate-500">
                      {email.ai_summary || email.snippet}
                    </p>
                  ) : null}
                </Link>

                <div className="flex shrink-0 flex-col items-end gap-2 pt-0.5">
                  <StatusChip tone={badge.tone}>{badge.label}</StatusChip>
                  <span className="text-xs text-muted-foreground">
                    {formatRelative(email.received_at)}
                  </span>
                </div>
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
