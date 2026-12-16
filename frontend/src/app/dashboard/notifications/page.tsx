"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import type { NotificationItem } from "@/lib/types";
import { PageIntro } from "@/components/shared/page-intro";
import { Pagination } from "@/components/shared/pagination";
import { EmptyState } from "@/components/ui/empty-state";
import { Badge } from "@/components/ui/badge";
import { AlertBanner } from "@/components/ui/alert-banner";
import { formatDate } from "@/lib/utils";

export default function NotificationsPage() {
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(1);
  const [total, setTotal] = useState(0);
  const [pageSize, setPageSize] = useState(10);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void (async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await api.notifications({ page, page_size: pageSize });
        setItems(res.items);
        setTotal(res.total || 0);
        setPages(
          res.pages ??
            Math.max(1, Math.ceil((res.total || 0) / pageSize))
        );
      } catch (e) {
        setError(e instanceof Error ? e.message : "Failed to load notifications");
        setItems([]);
        setTotal(0);
        setPages(1);
      } finally {
        setLoading(false);
      }
    })();
  }, [page, pageSize]);

  return (
    <div className="space-y-6">
      <PageIntro
        eyebrow="Inbox Sentinel"
        title="Alerts"
        description="In-app alerts for actions, deadlines, and high-priority mail."
      />

      {error ? <AlertBanner>{error}</AlertBanner> : null}

      {loading ? (
        <div className="panel px-4 py-16 text-center text-sm text-muted-foreground">
          Loading alerts…
        </div>
      ) : !items.length ? (
        <EmptyState
          title="No alerts yet"
          description="Action items, upcoming deadlines, and priority mail will appear here."
        />
      ) : (
        <ul className="panel divide-y divide-border overflow-hidden">
          {items.map((n) => {
            const title =
              n.payload?.subject ||
              n.notification_type.replace(/_/g, " ");
            const body =
              n.payload?.summary ||
              n.payload?.text ||
              `${n.channel} · ${n.delivery_status}`;
            const href = n.email_id
              ? `/dashboard/emails/${n.email_id}`
              : n.action_id
                ? "/dashboard/actions"
                : n.payload?.dashboard_url?.includes("/dashboard")
                  ? n.payload.dashboard_url.replace(/^https?:\/\/[^/]+/, "")
                  : null;
            const content = (
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <p className="font-semibold capitalize text-navy">{title}</p>
                  <Badge>{n.delivery_status}</Badge>
                </div>
                <p className="mt-1 text-sm text-muted-foreground line-clamp-3">
                  {body}
                </p>
                <p className="mt-2 text-xs text-muted-foreground">
                  {formatDate(n.created_at)} · {n.notification_type} ·{" "}
                  {n.channel}
                </p>
              </div>
            );
            return (
              <li
                key={n.id}
                className="flex flex-col gap-2 px-4 py-4 sm:flex-row sm:items-start sm:justify-between sm:px-5"
              >
                {href ? (
                  <Link href={href} className="block hover:opacity-90">
                    {content}
                  </Link>
                ) : (
                  content
                )}
              </li>
            );
          })}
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
        label="alerts"
      />
    </div>
  );
}
