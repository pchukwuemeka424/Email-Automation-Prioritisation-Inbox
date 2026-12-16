"use client";

import { useState } from "react";
import Link from "next/link";
import {
  Check,
  ClipboardList,
  Clock3,
  ExternalLink,
  Layers,
  Play,
  Reply,
  X,
} from "lucide-react";
import { EmptyState } from "@/components/ui/empty-state";
import { AlertBanner } from "@/components/ui/alert-banner";
import { StatusChip } from "@/components/ui/status-chip";
import type { ActionItem } from "@/lib/types";
import { cn, formatDate, formatRelative } from "@/lib/utils";

function SuggestedReplyControls({ action }: { action: ActionItem }) {
  const [text, setText] = useState(action.suggested_reply || "");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  return (
    <div className="mt-3 space-y-2">
      <textarea
        className="min-h-[160px] w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm leading-relaxed text-navy focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20"
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder="Copy-only suggested reply"
      />
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          className="h-8 rounded-lg border border-border px-3 text-xs font-medium text-navy hover:bg-surface"
          disabled={busy}
          onClick={() => {
            setBusy(true);
            void import("@/lib/api")
              .then(({ api }) => api.suggestedReplyForAction(action.id))
              .then((res) => setText(res.suggested_reply))
              .finally(() => setBusy(false));
          }}
        >
          {busy ? "Generating…" : "Generate reply"}
        </button>
        <button
          type="button"
          className="h-8 rounded-lg bg-brand px-3 text-xs font-medium text-white hover:bg-brand-deep"
          onClick={() => void navigator.clipboard.writeText(text)}
        >
          Copy reply
        </button>
      </div>
      <div className="flex flex-col gap-2 sm:flex-row">
        <input
          className="h-8 flex-1 rounded-lg border border-border bg-surface px-3 text-xs"
          placeholder="Escalate with a note"
          value={note}
          onChange={(e) => setNote(e.target.value)}
        />
        <button
          type="button"
          className="h-8 rounded-lg border border-border px-3 text-xs font-medium text-navy hover:bg-surface"
          onClick={() =>
            void import("@/lib/api").then(({ api }) =>
              api.escalateAction(action.id, note || "Needs executive attention")
            )
          }
        >
          Escalate
        </button>
      </div>
    </div>
  );
}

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
  selectedIds,
  onToggleSelect,
  onComplete,
  onDismiss,
  onStart,
  onSnooze,
  onSaveNotes,
  onVerifyDeadline,
}: {
  actions: ActionItem[];
  loading?: boolean;
  error?: string | null;
  selectedIds?: string[];
  onToggleSelect?: (id: string) => void;
  onComplete?: (id: string) => void;
  onDismiss?: (id: string) => void;
  onStart?: (id: string) => void;
  onSnooze?: (id: string, days: number) => void;
  onSaveNotes?: (id: string, notes: string) => void;
  onVerifyDeadline?: (id: string, deadline: string) => void;
}) {
  const [notesDraft, setNotesDraft] = useState<Record<string, string>>({});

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
        const snoozed =
          action.snoozed_until &&
          new Date(action.snoozed_until).getTime() > Date.now();
        return (
          <li
            key={action.id}
            className="panel p-4 sm:p-5"
          >
            <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
              <div className="flex min-w-0 flex-1 gap-3 sm:gap-4">
                {onToggleSelect ? (
                  <input
                    type="checkbox"
                    className="mt-3 h-4 w-4 rounded border-border"
                    checked={selectedIds?.includes(action.id) || false}
                    onChange={() => onToggleSelect(action.id)}
                    aria-label={`Select ${action.description}`}
                  />
                ) : null}
                <TypeIcon type={action.action_type} />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusChip>{typeLabel(action.action_type)}</StatusChip>
                    <StatusChip tone="neutral">
                      {action.status.replace(/_/g, " ")}
                    </StatusChip>
                    {snoozed ? (
                      <StatusChip tone="amber">
                        Snoozed until {formatDate(action.snoozed_until!)}
                      </StatusChip>
                    ) : null}
                  </div>
                  <p className="mt-2 font-semibold text-navy">
                    {action.description}
                  </p>
                  {action.subject ? (
                    <p className="mt-1 text-sm text-muted-foreground">
                      Re: {action.subject}
                    </p>
                  ) : null}
                  {action.deadline ? (
                    <p className="mt-1 text-xs text-muted-foreground">
                      Deadline: {formatDate(action.deadline)}
                      {action.deadline_verified ? " · verified" : " · unverified"}
                      {onVerifyDeadline && !action.deadline_verified ? (
                        <button
                          type="button"
                          className="ml-2 font-medium text-brand-deep hover:underline"
                          onClick={() => onVerifyDeadline(action.id, action.deadline!)}
                        >
                          Verify
                        </button>
                      ) : null}
                    </p>
                  ) : null}
                  <SuggestedReplyControls action={action} />
                  {action.ai_explanation ? (
                    <p className="mt-2 text-sm leading-relaxed text-slate-500">
                      {action.ai_explanation}
                    </p>
                  ) : null}
                  {action.suggested_resolution ? (
                    <p className="mt-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
                      Suggested resolution
                      {action.suggested_resolution_reason
                        ? `: ${action.suggested_resolution_reason}`
                        : ". Confirm before completing."}
                    </p>
                  ) : null}
                  {onSaveNotes ? (
                    <div className="mt-3 flex flex-col gap-2 sm:flex-row">
                      <input
                        value={
                          notesDraft[action.id] ?? action.user_notes ?? ""
                        }
                        onChange={(e) =>
                          setNotesDraft((prev) => ({
                            ...prev,
                            [action.id]: e.target.value,
                          }))
                        }
                        placeholder="Add a note for this action"
                        className="h-9 flex-1 rounded-lg border border-border bg-surface px-3 text-sm text-navy"
                      />
                      <button
                        type="button"
                        className="h-9 rounded-lg border border-border px-3 text-sm font-medium text-navy hover:bg-surface"
                        onClick={() =>
                          onSaveNotes(
                            action.id,
                            notesDraft[action.id] ?? action.user_notes ?? ""
                          )
                        }
                      >
                        Save note
                      </button>
                    </div>
                  ) : null}
                  <Link
                    href={`/dashboard/emails/${action.email_id}?from=actions`}
                    className="mt-3 inline-flex items-center gap-1.5 text-sm font-medium text-brand-deep hover:underline"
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
                      {onStart && action.status === "pending" ? (
                        <button
                          type="button"
                          onClick={() => onStart(action.id)}
                          className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-border bg-white px-3.5 text-sm font-medium text-navy hover:bg-surface"
                        >
                          <Play className="h-4 w-4" />
                          Start
                        </button>
                      ) : null}
                      {onComplete ? (
                        <button
                          type="button"
                          onClick={() => onComplete(action.id)}
                          className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-brand px-3.5 text-sm font-medium text-white hover:bg-brand-deep"
                        >
                          <Check className="h-4 w-4" />
                          Complete
                        </button>
                      ) : null}
                      {onSnooze ? (
                        <button
                          type="button"
                          onClick={() => onSnooze(action.id, 1)}
                          className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-border bg-white px-3.5 text-sm font-medium text-navy hover:bg-surface"
                        >
                          <Clock3 className="h-4 w-4" />
                          Snooze
                        </button>
                      ) : null}
                      {onDismiss ? (
                        <button
                          type="button"
                          onClick={() => onDismiss(action.id)}
                          className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-border bg-white px-3.5 text-sm font-medium text-navy hover:bg-surface"
                        >
                          <X className="h-4 w-4" />
                          Dismiss
                        </button>
                      ) : null}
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
