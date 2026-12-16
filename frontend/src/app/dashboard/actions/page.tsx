"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  CheckCircle2,
  Clock3,
  Flag,
  Layers,
} from "lucide-react";
import { ActionCards } from "@/components/actions/action-cards";
import { PageIntro } from "@/components/shared/page-intro";
import { Pagination } from "@/components/shared/pagination";
import { StatTile } from "@/components/shared/stat-tile";
import { Select } from "@/components/ui/select";
import { useActions } from "@/hooks/use-actions";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { ActionQueryParams, ActionStatus } from "@/lib/types";

type TabId = "all" | "reply" | "other" | "overdue" | "snoozed" | "completed";

export default function ActionsPage() {
  const [tab, setTab] = useState<TabId>("all");
  const [priority, setPriority] = useState("");
  const [status, setStatus] = useState<ActionStatus | "">("pending");
  const [selected, setSelected] = useState<string[]>([]);
  const [counts, setCounts] = useState({
    pending: 0,
    completed: 0,
    reply: 0,
    other: 0,
    overdue: 0,
  });
  const [countsLoading, setCountsLoading] = useState(true);

  const listParams = useMemo((): ActionQueryParams => {
    const base: ActionQueryParams = {
      page_size: 10,
      min_priority: priority ? Number(priority) : undefined,
    };
    if (tab === "completed") {
      return { ...base, status: "completed" };
    }
    if (tab === "reply") {
      return {
        ...base,
        status: (status || "pending") as ActionStatus,
        action_type: "REPLY_REQUIRED",
      };
    }
    if (tab === "other") {
      return {
        ...base,
        status: (status || "pending") as ActionStatus,
        exclude_action_type: "REPLY_REQUIRED",
      };
    }
    if (tab === "overdue") {
      return { ...base, overdue: true };
    }
    if (tab === "snoozed") {
      return { ...base, include_snoozed: true, status: "pending" };
    }
    return {
      ...base,
      status: (status || "pending") as ActionStatus,
    };
  }, [tab, priority, status]);

  const {
    actions,
    loading,
    error,
    page,
    pages,
    total,
    pageSize,
    setPage,
    setPageSize,
    setParams,
    complete,
    dismiss,
    start,
    snooze,
    saveNotes,
    verifyDeadline,
    bulk,
    reload,
  } = useActions(listParams);

  const refreshCounts = useCallback(async () => {
    setCountsLoading(true);
    try {
      const [pending, completed, reply, other, overdue] = await Promise.all([
        api.actions({ status: "pending", page: 1, page_size: 1 }),
        api.actions({ status: "completed", page: 1, page_size: 1 }),
        api.actions({
          status: "pending",
          action_type: "REPLY_REQUIRED",
          page: 1,
          page_size: 1,
        }),
        api.actions({
          status: "pending",
          exclude_action_type: "REPLY_REQUIRED",
          page: 1,
          page_size: 1,
        }),
        api.actions({ overdue: true, page: 1, page_size: 1 }),
      ]);
      setCounts({
        pending: pending.total || 0,
        completed: completed.total || 0,
        reply: reply.total || 0,
        other: other.total || 0,
        overdue: overdue.total || 0,
      });
    } catch {
      /* keep previous */
    } finally {
      setCountsLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshCounts();
  }, [refreshCounts, actions.length]);

  useEffect(() => {
    setPage(1);
    setParams({ ...listParams, page: 1 });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab, priority, status]);

  const tabs: {
    id: TabId;
    label: string;
    count: number;
  }[] = [
    { id: "all", label: "All actions", count: counts.pending },
    { id: "reply", label: "Reply required", count: counts.reply },
    { id: "other", label: "Other action", count: counts.other },
    { id: "overdue", label: "Overdue", count: counts.overdue },
    { id: "snoozed", label: "Snoozed", count: 0 },
    { id: "completed", label: "Completed", count: counts.completed },
  ];

  return (
    <div className="space-y-6">
      <PageIntro
        eyebrow="Follow-up"
        title="Actions"
        description="Follow-ups detected on important mail that still need attention."
      />

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatTile
          value={countsLoading ? "—" : counts.pending}
          label="Pending actions"
          icon={Clock3}
        />
        <StatTile
          value={countsLoading ? "—" : counts.completed}
          label="Completed"
          icon={CheckCircle2}
          tone="success"
        />
        <StatTile
          value={countsLoading ? "—" : counts.reply}
          label="Reply required"
          icon={Flag}
          tone="danger"
        />
        <StatTile
          value={countsLoading ? "—" : counts.other}
          label="Other actions"
          icon={Layers}
          tone="neutral"
        />
      </div>

      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-wrap gap-2">
          {tabs.map(({ id, label, count }) => {
            const active = tab === id;
            return (
              <button
                key={id}
                type="button"
                onClick={() => setTab(id)}
                className={cn(
                  "inline-flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                  active
                    ? "bg-navy text-white"
                    : "border border-border bg-white text-navy hover:bg-surface"
                )}
              >
                {label}
                <span
                  className={cn(
                    "rounded-md px-1.5 py-0.5 text-[10px] font-semibold tabular-nums",
                    active ? "bg-white/15" : "bg-surface text-muted-foreground"
                  )}
                >
                  {count}
                </span>
              </button>
            );
          })}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Select
            aria-label="Priority filter"
            className="h-9 w-auto min-w-[8.5rem] bg-white px-3 text-sm"
            value={priority}
            onChange={(e) => setPriority(e.target.value)}
          >
            <option value="">Priority: All</option>
            <option value="75">High (75+)</option>
            <option value="45">Medium (45+)</option>
            <option value="20">Low (20+)</option>
          </Select>
          <Select
            aria-label="Status filter"
            className="h-9 w-auto min-w-[9rem] bg-white px-3 text-sm"
            value={status}
            onChange={(e) => setStatus(e.target.value as ActionStatus | "")}
            disabled={tab === "completed"}
          >
            <option value="pending">Status: Pending</option>
            <option value="in_progress">In progress</option>
            <option value="completed">Completed</option>
            <option value="dismissed">Dismissed</option>
            <option value="">Any status</option>
          </Select>
        </div>
      </div>

      {selected.length ? (
        <div className="panel flex flex-wrap items-center gap-2 px-4 py-3">
          <p className="text-sm text-navy">{selected.length} selected</p>
          <button
            type="button"
            className="rounded-lg bg-brand px-3 py-1.5 text-sm font-medium text-white"
            onClick={async () => {
              await bulk(selected, "completed");
              setSelected([]);
              void refreshCounts();
            }}
          >
            Complete selected
          </button>
          <button
            type="button"
            className="rounded-lg border border-border px-3 py-1.5 text-sm font-medium text-navy"
            onClick={async () => {
              await bulk(selected, "dismissed");
              setSelected([]);
              void refreshCounts();
            }}
          >
            Dismiss selected
          </button>
        </div>
      ) : null}

      <ActionCards
        actions={
          tab === "snoozed"
            ? actions.filter(
                (a) =>
                  a.snoozed_until &&
                  new Date(a.snoozed_until).getTime() > Date.now()
              )
            : actions
        }
        loading={loading}
        error={error}
        selectedIds={selected}
        onToggleSelect={(id) =>
          setSelected((prev) =>
            prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
          )
        }
        onComplete={async (id) => {
          await complete(id);
          void refreshCounts();
          void reload();
        }}
        onDismiss={async (id) => {
          await dismiss(id);
          void refreshCounts();
          void reload();
        }}
        onStart={async (id) => {
          await start(id);
          void refreshCounts();
        }}
        onSnooze={async (id, days) => {
          await snooze(id, days);
          void refreshCounts();
        }}
        onSaveNotes={async (id, notes) => {
          await saveNotes(id, notes);
        }}
        onVerifyDeadline={async (id, deadline) => {
          await verifyDeadline(id, deadline);
        }}
      />

      <Pagination
        page={page}
        pages={pages}
        total={total}
        pageSize={pageSize}
        onPageChange={setPage}
        onPageSizeChange={setPageSize}
        label="actions"
      />
    </div>
  );
}
