"use client";

import Link from "next/link";
import { Check, ListTodo, X } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { AlertBanner } from "@/components/ui/alert-banner";
import type { ActionItem } from "@/lib/types";
import { formatDate, priorityColor } from "@/lib/utils";

export function ActionList({
  actions,
  loading,
  error,
  onComplete,
  onDismiss,
  onSnooze,
}: {
  actions: ActionItem[];
  loading?: boolean;
  error?: string | null;
  onComplete?: (id: string) => void;
  onDismiss?: (id: string) => void;
  onSnooze?: (id: string) => void;
}) {
  if (loading) {
    return (
      <div className="panel px-4 py-16 text-center text-sm text-muted-foreground">
        Loading actions…
      </div>
    );
  }

  if (error) {
    return <AlertBanner>{error}</AlertBanner>;
  }

  if (!actions.length) {
    return (
      <EmptyState
        icon={ListTodo}
        title="No upcoming deadlines"
        description="Dates extracted from mail that still need attention will appear here."
      />
    );
  }

  return (
    <ul className="space-y-3">
      {actions.map((action) => (
        <li key={action.id} className="panel p-4 sm:p-5">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="secondary">
                  {action.action_type.replace(/_/g, " ")}
                </Badge>
                <Badge variant="outline">{action.status}</Badge>
                {action.deadline_verified ? (
                  <Badge variant="success">Verified deadline</Badge>
                ) : null}
              </div>
              <p className="mt-2.5 font-semibold text-navy">
                {action.description}
              </p>
              {action.subject ? (
                <p className="mt-1 text-sm text-muted-foreground">
                  Re: {action.subject}
                </p>
              ) : null}
              {action.ai_explanation ? (
                <p className="mt-2 text-sm leading-relaxed text-navy/80">
                  {action.ai_explanation}
                </p>
              ) : null}
              <div className="mt-3 flex flex-wrap gap-3 text-xs text-muted-foreground">
                {action.deadline ? (
                  <span>Deadline: {formatDate(action.deadline)}</span>
                ) : null}
                <Link
                  href={`/dashboard/emails/${action.email_id}`}
                  className="font-medium text-brand-deep hover:underline"
                >
                  View email
                </Link>
              </div>
            </div>
            <div className="flex shrink-0 flex-col items-start gap-2 sm:items-end">
              <span
                className={`rounded-md px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide ${priorityColor(action.priority)}`}
              >
                Priority {action.priority}
              </span>
              {action.status === "pending" || action.status === "in_progress" ? (
                <div className="flex gap-2">
                  {onComplete ? (
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      className="gap-1"
                      onClick={() => onComplete(action.id)}
                    >
                      <Check className="h-3.5 w-3.5" />
                      Complete
                    </Button>
                  ) : null}
                  {onSnooze ? (
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      className="gap-1"
                      onClick={() => onSnooze(action.id)}
                    >
                      Snooze
                    </Button>
                  ) : null}
                  {onDismiss ? (
                    <Button
                      type="button"
                      size="sm"
                      variant="ghost"
                      className="gap-1 text-muted-foreground"
                      onClick={() => onDismiss(action.id)}
                    >
                      <X className="h-3.5 w-3.5" />
                      Dismiss
                    </Button>
                  ) : null}
                </div>
              ) : null}
            </div>
          </div>
        </li>
      ))}
    </ul>
  );
}
