"use client";

import { Suspense, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  AlertTriangle,
  CalendarDays,
  Inbox,
  Mail,
  Search,
} from "lucide-react";
import { EmailCards } from "@/components/inbox/email-cards";
import { InboxHero } from "@/components/inbox/inbox-hero";
import { AutomationPanel } from "@/components/inbox/automation-panel";
import { MetricCards } from "@/components/inbox/metric-cards";
import { Pagination } from "@/components/shared/pagination";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Spinner } from "@/components/ui/spinner";
import { useEmails } from "@/hooks/use-emails";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { EmailQueryParams } from "@/lib/types";

type TabId = "important" | "actions" | "upcoming" | "all";

const EMPTY_FILTERS = {
  search: "",
  classification: "",
  min_priority: "",
};

function PriorityInboxInner() {
  const searchParams = useSearchParams();
  const initialSearch = searchParams.get("search") || "";
  const [filters, setFilters] = useState({
    ...EMPTY_FILTERS,
    search: initialSearch,
  });
  const [tab, setTab] = useState<TabId>("important");
  const [automationOn, setAutomationOn] = useState(true);
  const [statsLoading, setStatsLoading] = useState(true);
  const [stats, setStats] = useState({
    important: 0,
    needsAction: 0,
    upcomingDeadlines: 0,
    totalEmails: 0,
    unimportant: 0,
  });

  const [pageSize, setLocalPageSize] = useState(10);

  const queryForTab = useMemo((): EmailQueryParams => {
    const base: EmailQueryParams = {
      page_size: pageSize,
      search: filters.search || undefined,
      classification: filters.classification || undefined,
      min_priority: filters.min_priority
        ? Number(filters.min_priority)
        : undefined,
    };
    if (tab === "actions") {
      return { ...base, requires_action: true, include_unimportant: true };
    }
    if (tab === "upcoming") {
      return {
        ...base,
        has_upcoming_deadline: true,
        include_unimportant: true,
      };
    }
    if (tab === "all") {
      return { ...base, include_unimportant: true };
    }
    return base;
  }, [tab, filters, pageSize]);

  const {
    emails,
    loading,
    error,
    page,
    pages,
    total,
    pageSize: hookPageSize,
    setPage,
    setPageSize,
    setParams,
  } = useEmails(queryForTab);

  useEffect(() => {
    void (async () => {
      setStatsLoading(true);
      try {
        const [overview, important, allMail] = await Promise.all([
          api.overview(),
          api.emails({ page: 1, page_size: 1 }),
          api.emails({ page: 1, page_size: 1, include_unimportant: true }),
        ]);
        const total = allMail.total || overview.total_emails_monitored || 0;
        const imp = important.total || 0;
        setStats({
          important: imp,
          needsAction: overview.pending_actions || 0,
          upcomingDeadlines: overview.upcoming_deadlines || 0,
          totalEmails: total,
          unimportant: Math.max(0, total - imp),
        });
      } catch {
        setStats({
          important: 0,
          needsAction: 0,
          upcomingDeadlines: 0,
          totalEmails: 0,
          unimportant: 0,
        });
      } finally {
        setStatsLoading(false);
      }
    })();
  }, [emails.length, tab]);

  function applyFilters() {
    setPage(1);
    setParams({ ...queryForTab, page: 1, page_size: pageSize });
  }

  function resetFilters() {
    setFilters(EMPTY_FILTERS);
    setPage(1);
    setParams({
      page_size: pageSize,
      include_unimportant:
        tab === "all" || tab === "actions" || tab === "upcoming",
      requires_action: tab === "actions" ? true : undefined,
      has_upcoming_deadline: tab === "upcoming" ? true : undefined,
    });
  }

  useEffect(() => {
    setPage(1);
    setParams({ ...queryForTab, page: 1 });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab]);

  const autoPct =
    stats.totalEmails > 0
      ? Math.min(
          99,
          Math.round(
            ((stats.totalEmails - Math.min(stats.unimportant, stats.totalEmails)) /
              stats.totalEmails) *
              100
          )
        )
      : 97;

  const hoursSaved = Math.max(
    0.5,
    Number(((stats.totalEmails * 2.5) / 60).toFixed(1))
  );

  const displayedEmails = emails;

  const tabs: {
    id: TabId;
    label: string;
    count?: number;
    icon: React.ComponentType<{ className?: string }>;
  }[] = [
    { id: "important", label: "Important Emails", count: stats.important, icon: Inbox },
    { id: "actions", label: "Needs Action", count: stats.needsAction, icon: AlertTriangle },
    {
      id: "upcoming",
      label: "Upcoming",
      count: stats.upcomingDeadlines,
      icon: CalendarDays,
    },
    { id: "all", label: "All Mail", icon: Mail },
  ];

  return (
    <div className="space-y-6">
      <InboxHero />
      <MetricCards
        important={stats.important}
        needsAction={stats.needsAction}
        upcomingDeadlines={stats.upcomingDeadlines}
        autoPrioritisedPct={autoPct}
        loading={statsLoading}
      />

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_300px] xl:grid-cols-[minmax(0,1fr)_320px]">
        <div className="space-y-4">
          <form
            className="flex flex-col gap-3 rounded-2xl border border-border bg-white p-4 shadow-card lg:flex-row lg:items-center"
            onSubmit={(e) => {
              e.preventDefault();
              applyFilters();
            }}
          >
            <div className="relative min-w-0 flex-1">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <Input
                className="rounded-xl border-border bg-surface pl-9"
                placeholder="Subject, sender or keyword"
                value={filters.search}
                onChange={(e) =>
                  setFilters((f) => ({ ...f, search: e.target.value }))
                }
              />
            </div>
            <Select
              className="rounded-xl lg:w-44"
              value={filters.classification}
              onChange={(e) =>
                setFilters((f) => ({ ...f, classification: e.target.value }))
              }
            >
              <option value="">Level: All Important</option>
              <option value="CRITICAL">Critical</option>
              <option value="HIGH">High</option>
              <option value="MEDIUM">Medium</option>
              <option value="LOW">Low</option>
            </Select>
            <Select
              className="rounded-xl lg:w-36"
              value={filters.min_priority}
              onChange={(e) =>
                setFilters((f) => ({ ...f, min_priority: e.target.value }))
              }
            >
              <option value="">Score: Any</option>
              <option value="90">90+</option>
              <option value="75">75+</option>
              <option value="45">45+</option>
            </Select>
            <Button
              type="submit"
              className="rounded-xl bg-brand hover:bg-brand-soft"
            >
              Apply
            </Button>
            <button
              type="button"
              onClick={resetFilters}
              className="px-2 text-sm font-medium text-brand hover:underline"
            >
              Reset
            </button>
          </form>

          <div className="flex flex-wrap gap-2">
            {tabs.map(({ id, label, count, icon: Icon }) => {
              const active = tab === id;
              return (
                <button
                  key={id}
                  type="button"
                  onClick={() => setTab(id)}
                  className={cn(
                    "inline-flex items-center gap-2 rounded-full px-3.5 py-2 text-sm font-medium transition-colors",
                    active
                      ? "bg-brand-deep text-white shadow-panel"
                      : "border border-border bg-white text-navy hover:bg-surface"
                  )}
                >
                  <Icon className="h-4 w-4" />
                  {label}
                  {count != null ? (
                    <span
                      className={cn(
                        "rounded-full px-1.5 py-0.5 text-[10px] font-semibold tabular-nums",
                        active ? "bg-white/20" : "bg-surface text-muted-foreground"
                      )}
                    >
                      {count}
                    </span>
                  ) : null}
                </button>
              );
            })}
          </div>

          <EmailCards
            emails={displayedEmails}
            loading={loading}
            error={error}
          />
          <Pagination
            page={page}
            pages={pages}
            total={total}
            pageSize={hookPageSize}
            onPageChange={setPage}
            onPageSizeChange={(size) => {
              setLocalPageSize(size);
              setPageSize(size);
            }}
            label="emails"
          />
        </div>

        <AutomationPanel
          active={automationOn}
          onToggle={() => setAutomationOn((v) => !v)}
          totalEmails={stats.totalEmails}
          autoPrioritised={Math.max(
            0,
            stats.totalEmails - stats.unimportant
          )}
          needsAction={stats.needsAction}
          withDeadlines={stats.upcomingDeadlines}
          hoursSaved={hoursSaved}
        />
      </div>
    </div>
  );
}

export default function PriorityInboxPage() {
  return (
    <Suspense
      fallback={
        <div className="flex justify-center py-16">
          <Spinner className="h-8 w-8" />
        </div>
      }
    >
      <PriorityInboxInner />
    </Suspense>
  );
}
