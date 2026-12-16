"use client";

import { useEffect, useState } from "react";
import { ActionList } from "@/components/actions/action-list";
import { PageIntro } from "@/components/shared/page-intro";
import { Pagination } from "@/components/shared/pagination";
import { useActions } from "@/hooks/use-actions";
import { cn } from "@/lib/utils";

type TabId = "upcoming" | "overdue";

export default function DeadlinesPage() {
  const [tab, setTab] = useState<TabId>("upcoming");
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
    complete,
    dismiss,
    snooze,
    verifyDeadline,
    setParams,
  } = useActions({
    has_deadline: true,
    upcoming_only: true,
    status: "pending",
    page_size: 10,
  });

  useEffect(() => {
    setPage(1);
    setParams(
      tab === "overdue"
        ? { overdue: true, page_size: pageSize }
        : {
            has_deadline: true,
            upcoming_only: true,
            status: "pending",
            page_size: pageSize,
          }
    );
  }, [tab, pageSize, setPage, setParams]);

  const unverified = actions.filter((a) => a.deadline && !a.deadline_verified);

  return (
    <div className="space-y-6">
      <PageIntro
        eyebrow="Dates"
        title="Deadlines"
        description="Upcoming and overdue dates extracted from important messages."
      />
      <div className="flex flex-wrap gap-2">
        {(
          [
            ["upcoming", "Upcoming"],
            ["overdue", "Overdue"],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            onClick={() => {
              setTab(id);
              setPage(1);
            }}
            className={cn(
              "rounded-lg px-3.5 py-2 text-sm font-medium",
              tab === id
                ? "bg-navy text-white"
                : "border border-border bg-white text-navy hover:bg-surface"
            )}
          >
            {label}
          </button>
        ))}
      </div>
      <ActionList
        actions={actions}
        loading={loading}
        error={error}
        onComplete={complete}
        onDismiss={dismiss}
        onSnooze={(id) => void snooze(id, 1)}
      />
      {unverified.length ? (
        <section className="panel p-4">
          <h2 className="text-sm font-semibold text-navy">Unverified deadlines</h2>
          <ul className="mt-3 space-y-2">
            {unverified.map((a) => (
              <li key={`verify-${a.id}`}>
                <button
                  type="button"
                  className="text-sm font-medium text-brand-deep hover:underline"
                  onClick={() => void verifyDeadline(a.id, a.deadline!)}
                >
                  Verify deadline for {a.description}
                </button>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
      <Pagination
        page={page}
        pages={pages}
        total={total}
        pageSize={pageSize}
        onPageChange={setPage}
        onPageSizeChange={setPageSize}
        label="deadlines"
      />
    </div>
  );
}
