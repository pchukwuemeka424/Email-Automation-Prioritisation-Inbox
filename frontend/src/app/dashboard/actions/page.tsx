"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  CheckCircle2,
  ClipboardList,
  Clock3,
  Flag,
  Layers,
  SlidersHorizontal,
} from "lucide-react";
import { ActionCards } from "@/components/actions/action-cards";
import { Pagination } from "@/components/shared/pagination";
import { Select } from "@/components/ui/select";
import { useActions } from "@/hooks/use-actions";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { ActionQueryParams, ActionStatus } from "@/lib/types";

type TabId = "all" | "reply" | "other" | "completed";

function MetricCard({
  value,
  label,
  icon: Icon,
  tone,
}: {
  value: number | string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  tone: string;
}) {
  return (
    <div className="flex items-center gap-4 rounded-2xl border border-border bg-white p-4 shadow-card">
      <div
        className={cn(
          "flex h-12 w-12 shrink-0 items-center justify-center rounded-xl",
          tone
        )}
      >
        <Icon className="h-5 w-5" aria-hidden />
      </div>
      <div>
        <p className="text-2xl font-bold tabular-nums text-navy">{value}</p>
        <p className="text-sm text-muted-foreground">{label}</p>
      </div>
    </div>
  );
}

export default function ActionsPage() {
  const [tab, setTab] = useState<TabId>("all");
  const [priority, setPriority] = useState("");
  const [status, setStatus] = useState<ActionStatus | "">("pending");
  const [counts, setCounts] = useState({
    pending: 0,
    completed: 0,
    reply: 0,
    other: 0,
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
    reload,
  } = useActions(listParams);

  const refreshCounts = useCallback(async () => {
    setCountsLoading(true);
    try {
      const [pending, completed, reply, other] = await Promise.all([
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
      ]);
      setCounts({
        pending: pending.total || 0,
        completed: completed.total || 0,
        reply: reply.total || 0,
        other: other.total || 0,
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
    { id: "all", label: "All Actions", count: counts.pending },
    { id: "reply", label: "Reply Required", count: counts.reply },
    { id: "other", label: "Other Action", count: counts.other },
    { id: "completed", label: "Completed", count: counts.completed },
  ];

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex items-start gap-3">
        <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-brand-faint text-brand-deep">
          <ClipboardList className="h-5 w-5" aria-hidden />
        </div>
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-navy">
            Actions
          </h1>
          <p className="mt-1.5 max-w-2xl text-sm text-muted-foreground sm:text-base">
            Follow-ups detected on important mail that still need your attention.
          </p>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          value={countsLoading ? "—" : counts.pending}
          label="Pending Actions"
          icon={Clock3}
          tone="bg-brand-faint text-brand-deep"
        />
        <MetricCard
          value={countsLoading ? "—" : counts.completed}
          label="Completed"
          icon={CheckCircle2}
          tone="bg-emerald-50 text-success"
        />
        <MetricCard
          value={countsLoading ? "—" : counts.reply}
          label="Reply Required"
          icon={Flag}
          tone="bg-red-50 text-accent-red"
        />
        <MetricCard
          value={countsLoading ? "—" : counts.other}
          label="Other Actions"
          icon={Layers}
          tone="bg-violet-50 text-accent-purple"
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
                  "inline-flex items-center gap-2 rounded-full px-3.5 py-2 text-sm font-medium transition-colors",
                  active
                    ? "bg-brand text-white shadow-panel"
                    : "border border-border bg-white text-navy hover:bg-surface"
                )}
              >
                {label}
                <span
                  className={cn(
                    "rounded-full px-1.5 py-0.5 text-[10px] font-semibold tabular-nums",
                    active ? "bg-white/20" : "bg-surface text-muted-foreground"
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
            className="h-9 w-auto min-w-[8.5rem] rounded-full bg-white px-3 text-sm"
            value={priority}
            onChange={(e) => setPriority(e.target.value)}
          >
            <option value="">Priority: All</option>
            <option value="75">High (75+)</option>
            <option value="45">Medium (45+)</option>
            <option value="20">Low (20+)</option>
          </Select>
          <Select
            className="h-9 w-auto min-w-[9rem] rounded-full bg-white px-3 text-sm"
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
          <button
            type="button"
            className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-border bg-white text-slate-500 hover:bg-surface hover:text-navy"
            aria-label="Filters"
            title="Filters"
          >
            <SlidersHorizontal className="h-4 w-4" />
          </button>
        </div>
      </div>

      <ActionCards
        actions={actions}
        loading={loading}
        error={error}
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
