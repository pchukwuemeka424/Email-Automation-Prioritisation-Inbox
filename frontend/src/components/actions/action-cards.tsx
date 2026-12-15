"use client";

import Link from "next/link";
import {
  Check,
  ClipboardList,
  ExternalLink,
  MoreVertical,
  Reply,
  Layers,
  X,
} from "lucide-react";
import { EmptyState } from "@/components/ui/empty-state";
import type { ActionItem } from "@/lib/types";
import { cn, formatRelative } from "@/lib/utils";

function typeLabel(type: string): string {
  return type.replace(/_/g, " ");
}

function priorityMeta(score: number): { label: string; dot: string } {
  if (score >= 75) return { label: "High", dot: "bg-accent-red" };
  if (score >= 45) return { label: "Medium", dot: "bg-brand" };
  return { label: "Low", dot: "bg-success" };
}

function TypeIcon({ type }: { type: string }) {
  const Icon = type === "REPLY_REQUIRED" ? Reply : Layers;
  return (
    <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-brand-faint text-brand-deep">
      <Icon className="h-5 w-5" aria-hidden />
    </div>
  );
}

export function ActionCards({
  actions,
  loading,
  error,
  onComplete,
  onDismiss,
}: {
  actions: ActionItem[];
  loading?: boolean;
  error?: string | null;
  onComplete?: (id: string) => void;
  onDismiss?: (id: string) => void;
}) {
  if (loading) {
    return (
      <div className="rounded-2xl border border-border bg-white px-4 py-16 text-center text-sm text-muted-foreground shadow-card">
        Loading actions…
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

  if (!actions.length) {
    return (
      <EmptyState
        icon={ClipboardList}
        title="No actions in this view"
        description="When important mail needs a follow-up, it will appear here."
      />
    );
  }

  return (
    <ul className="space-y-3">
      {actions.map((action) => {
        const pri = priorityMeta(action.priority);
        const open =
          action.status === "pending" || action.status === "in_progress";
        return (
          <li
            key={action.id}
            className="rounded-2xl border border-border bg-white p-4 shadow-card sm:p-5"
          >
            <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
              <div className="flex min-w-0 flex-1 gap-3 sm:gap-4">
                <TypeIcon type={action.action_type} />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-full bg-brand-faint px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wide text-brand-deep">
                      {typeLabel(action.action_type)}
                    </span>
                    <span className="rounded-full bg-surface px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wide text-muted-foreground">
                      {action.status}
                    </span>
                  </div>
                  <p className="mt-2 font-semibold text-navy">
                    {action.description}
                  </p>
                  {action.subject ? (
                    <p className="mt-1 text-sm text-muted-foreground">
                      Re: {action.subject}
                    </p>
                  ) : null}
                  {action.ai_explanation ? (
                    <p className="mt-2 text-sm leading-relaxed text-slate-500">
                      {action.ai_explanation}
                    </p>
                  ) : null}
                  <Link
                    href={`/dashboard/emails/${action.email_id}?from=actions`}
                    className="mt-3 inline-flex items-center gap-1.5 text-sm font-medium text-brand hover:underline"
                  >
                    View email
                    <ExternalLink className="h-3.5 w-3.5" />
                  </Link>
                </div>
              </div>

              <div className="flex shrink-0 flex-col gap-3 sm:flex-row sm:items-start lg:flex-col lg:items-end">
                <div className="sm:min-w-[5.5rem]">
                  <p className="text-[11px] font-medium uppercase tracking-wide text-muted-foreground">
                    Priority
                  </p>
                  <p className="mt-1 flex items-center gap-2 text-sm font-semibold text-navy">
                    <span className={cn("h-2 w-2 rounded-full", pri.dot)} />
                    {pri.label}
                  </p>
                </div>

                <div className="flex flex-col items-stretch gap-2 sm:items-end">
                  {open ? (
                    <div className="flex flex-wrap items-center gap-2">
                      {onComplete ? (
                        <button
                          type="button"
                          onClick={() => onComplete(action.id)}
                          className="inline-flex h-9 items-center gap-1.5 rounded-full bg-brand px-3.5 text-sm font-medium text-white hover:bg-brand-soft"
                        >
                          <Check className="h-4 w-4" />
                          Complete
                        </button>
                      ) : null}
                      {onDismiss ? (
                        <button
                          type="button"
                          onClick={() => onDismiss(action.id)}
                          className="inline-flex h-9 items-center gap-1.5 rounded-full border border-border bg-white px-3.5 text-sm font-medium text-navy hover:bg-surface"
                        >
                          <X className="h-4 w-4" />
                          Dismiss
                        </button>
                      ) : null}
                      <Link
                        href={`/dashboard/emails/${action.email_id}?from=actions`}
                        className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-border text-slate-400 hover:bg-surface hover:text-navy"
                        aria-label="More"
                      >
                        <MoreVertical className="h-4 w-4" />
                      </Link>
                    </div>
                  ) : null}
                  <p className="text-xs text-muted-foreground">
                    Detected {formatRelative(action.created_at)}
                  </p>
                </div>
              </div>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
