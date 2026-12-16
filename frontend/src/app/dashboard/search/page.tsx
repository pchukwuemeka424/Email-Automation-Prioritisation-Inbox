"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { api } from "@/lib/api";
import type { SearchResponse } from "@/lib/types";
import { PageIntro } from "@/components/shared/page-intro";
import { PageLoading } from "@/components/shared/page-status";
import { AlertBanner } from "@/components/ui/alert-banner";
import { formatDate } from "@/lib/utils";

function SearchInner() {
  const params = useSearchParams();
  const q = params.get("q") || "";
  const [data, setData] = useState<SearchResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!q.trim()) {
      setData({ query: "", emails: [], actions: [] });
      return;
    }
    setLoading(true);
    setError(null);
    void api
      .search(q)
      .then(setData)
      .catch((e) =>
        setError(e instanceof Error ? e.message : "Search failed")
      )
      .finally(() => setLoading(false));
  }, [q]);

  return (
    <div className="space-y-6">
      <PageIntro
        eyebrow="Find"
        title="Search"
        description={q ? `Results for “${q}”` : "Search mail and actions from the header."}
      />
      {error ? <AlertBanner>{error}</AlertBanner> : null}
      {loading ? (
        <PageLoading label="Searching" />
      ) : (
        <>
          <section className="space-y-3">
            <h2 className="text-sm font-semibold text-navy">
              Emails ({data?.emails.length || 0})
            </h2>
            {(data?.emails || []).map((email) => (
              <Link
                key={email.id}
                href={`/dashboard/emails/${email.id}`}
                className="panel block p-4 hover:border-brand/40"
              >
                <p className="font-semibold text-navy">
                  {email.subject || "(No subject)"}
                </p>
                <p className="mt-1 text-sm text-muted-foreground">
                  {email.sender?.email || "Unknown sender"}
                  {email.received_at ? ` · ${formatDate(email.received_at)}` : ""}
                </p>
                {email.ai_summary ? (
                  <p className="mt-2 text-sm text-navy/80">{email.ai_summary}</p>
                ) : null}
              </Link>
            ))}
            {q && !(data?.emails || []).length ? (
              <p className="text-sm text-muted-foreground">No matching emails.</p>
            ) : null}
          </section>
          <section className="space-y-3">
            <h2 className="text-sm font-semibold text-navy">
              Actions ({data?.actions.length || 0})
            </h2>
            {(data?.actions || []).map((action) => (
              <Link
                key={action.id}
                href={`/dashboard/emails/${action.email_id}?from=actions`}
                className="panel block p-4 hover:border-brand/40"
              >
                <p className="font-semibold text-navy">
                  {action.description || action.subject || "Action"}
                </p>
                <p className="mt-1 text-sm text-muted-foreground">
                  {action.status} · priority {action.priority ?? "—"}
                </p>
              </Link>
            ))}
            {q && !(data?.actions || []).length ? (
              <p className="text-sm text-muted-foreground">No matching actions.</p>
            ) : null}
          </section>
        </>
      )}
    </div>
  );
}

export default function SearchPage() {
  return (
    <Suspense fallback={<PageLoading label="Loading search" />}>
      <SearchInner />
    </Suspense>
  );
}
