"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Layers } from "lucide-react";
import { api } from "@/lib/api";
import type { ConversationItem } from "@/lib/types";
import { PageIntro } from "@/components/shared/page-intro";
import { Pagination } from "@/components/shared/pagination";
import { EmptyState } from "@/components/ui/empty-state";
import { AlertBanner } from "@/components/ui/alert-banner";
import { StatusChip } from "@/components/ui/status-chip";
import { formatDate } from "@/lib/utils";
import { cn } from "@/lib/utils";

export default function ConversationsPage() {
  const [items, setItems] = useState<ConversationItem[]>([]);
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(1);
  const [total, setTotal] = useState(0);
  const [pageSize, setPageSize] = useState(10);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState("");

  useEffect(() => {
    void (async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await api.conversations({
          page,
          page_size: pageSize,
          waiting_on: filter || undefined,
        });
        setItems(res.items);
        setTotal(res.total || 0);
        setPages(Math.max(1, res.pages || 1));
      } catch (e) {
        setError(e instanceof Error ? e.message : "Failed to load conversations");
        setItems([]);
      } finally {
        setLoading(false);
      }
    })();
  }, [page, pageSize, filter]);

  return (
    <div className="space-y-6">
      <PageIntro
        eyebrow="Threads"
        title="Conversations"
        description="Waiting threads stay visible until someone confirms they are resolved."
      />
      <div className="flex flex-wrap gap-2">
        {[
          ["", "All"],
          ["exec", "Waiting on executive"],
          ["counterpart", "Waiting on other party"],
        ].map(([id, label]) => (
          <button
            key={id || "all"}
            type="button"
            onClick={() => {
              setFilter(id);
              setPage(1);
            }}
            className={cn(
              "rounded-lg px-3.5 py-2 text-sm font-medium",
              filter === id
                ? "bg-navy text-white"
                : "border border-border bg-white text-navy hover:bg-surface"
            )}
          >
            {label}
          </button>
        ))}
      </div>
      {error ? <AlertBanner>{error}</AlertBanner> : null}
      {loading ? (
        <div className="panel px-4 py-16 text-center text-sm text-muted-foreground">
          Loading conversations…
        </div>
      ) : !items.length ? (
        <EmptyState
          icon={Layers}
          title="No conversations yet"
          description="Synced threads will appear here after mail is analysed."
        />
      ) : (
        <ul className="space-y-3">
          {items.map((c) => (
            <li key={c.id} className="panel p-4 sm:p-5">
              <div className="flex flex-wrap items-center gap-2">
                <StatusChip>{c.status}</StatusChip>
                <span className="text-xs text-muted-foreground">
                  {c.email_count} messages · priority {c.priority}
                </span>
              </div>
              <p className="mt-2 font-semibold text-navy">
                {c.summary || c.original_request || "Conversation"}
              </p>
              {c.latest_development ? (
                <p className="mt-1 text-sm text-muted-foreground">
                  Latest: {c.latest_development}
                </p>
              ) : null}
              <div className="mt-3 flex flex-wrap gap-3 text-xs text-muted-foreground">
                {c.deadline ? <span>Deadline: {formatDate(c.deadline)}</span> : null}
                <span>Updated {formatDate(c.latest_activity)}</span>
              </div>
              {c.waiting_on ? (
                <p className="mt-2 text-xs text-muted-foreground">
                  Waiting on {c.waiting_on === "exec" ? "the executive" : "the other party"}
                </p>
              ) : null}
              {c.suggested_status === "resolved" ? (
                <p className="mt-2 text-xs text-amber-800">
                  Suggested resolved — confirm before closing.
                </p>
              ) : null}
              <div className="mt-3 flex flex-wrap gap-3">
                {c.email_ids[0] ? (
                  <Link
                    href={`/dashboard/emails/${c.email_ids[0]}`}
                    className="inline-flex text-sm font-medium text-brand-deep hover:underline"
                  >
                    Open latest message
                  </Link>
                ) : null}
                {c.status !== "resolved" ? (
                  <button
                    type="button"
                    className="text-sm font-medium text-navy hover:underline"
                    onClick={() =>
                      void api.updateConversation(c.id, "resolved").then(() => {
                        setItems((prev) =>
                          prev.map((item) =>
                            item.id === c.id ? { ...item, status: "resolved" } : item
                          )
                        );
                      })
                    }
                  >
                    Confirm resolved
                  </button>
                ) : null}
              </div>
            </li>
          ))}
        </ul>
      )}
      <Pagination
        page={page}
        pages={pages}
        total={total}
        pageSize={pageSize}
        onPageChange={setPage}
        onPageSizeChange={(size) => {
          setPage(1);
          setPageSize(size);
        }}
        label="conversations"
      />
    </div>
  );
}
