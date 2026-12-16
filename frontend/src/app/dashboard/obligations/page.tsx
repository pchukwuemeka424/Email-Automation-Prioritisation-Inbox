"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import type { ObligationBoard } from "@/lib/types";
import { PageIntro } from "@/components/shared/page-intro";
import { PageLoading } from "@/components/shared/page-status";
import { AlertBanner } from "@/components/ui/alert-banner";
import { StatusChip } from "@/components/ui/status-chip";
import { formatDate } from "@/lib/utils";

export default function ObligationsPage() {
  const [board, setBoard] = useState<ObligationBoard | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [verifying, setVerifying] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    try {
      setBoard(await api.obligations(7));
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load obligations");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
  }, []);

  async function verify(id: string, deadline: string) {
    setVerifying(id);
    try {
      await api.updateAction(id, { deadline });
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not verify deadline");
    } finally {
      setVerifying(null);
    }
  }

  if (loading) {
    return <PageLoading label="Loading obligations" />;
  }

  return (
    <div className="space-y-6">
      <PageIntro
        eyebrow="Seven days"
        title="Obligations"
        description="Deadlines, overdue work, and threads waiting on the executive or the other party."
      />
      {error ? <AlertBanner>{error}</AlertBanner> : null}
      <BoardSection title="Overdue" items={board?.overdue || []} verifying={verifying} onVerify={verify} />
      <BoardSection title="Due in 7 days" items={board?.upcoming || []} verifying={verifying} onVerify={verify} />
      <ConversationSection title="Waiting on the executive" items={board?.waiting_on_exec || []} />
      <ConversationSection title="Waiting on the other party" items={board?.waiting_on_counterpart || []} />
    </div>
  );
}

function BoardSection({
  title,
  items,
  verifying,
  onVerify,
}: {
  title: string;
  items: ObligationBoard["overdue"];
  verifying: string | null;
  onVerify: (id: string, deadline: string) => Promise<void>;
}) {
  return (
    <section className="panel p-5">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-sm font-semibold text-navy">{title}</h2>
        <span className="text-xs tabular-nums text-muted-foreground">
          {items.length}
        </span>
      </div>
      <ul className="mt-3 divide-y divide-border">
        {items.map((item) => (
          <li key={item.id} className="py-3 first:pt-0 last:pb-0">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <p className="font-medium text-navy">{item.description}</p>
              <StatusChip tone={item.deadline_verified ? "success" : "amber"}>
                {item.deadline_verified ? "Verified" : "Unverified"}
              </StatusChip>
            </div>
            <p className="mt-1 text-xs text-muted-foreground">
              {item.subject || "No subject"}
              {item.deadline ? ` · ${formatDate(item.deadline)}` : ""}
            </p>
            <div className="mt-2 flex flex-wrap gap-3">
              <Link
                href={`/dashboard/emails/${item.email_id}?from=actions`}
                className="text-sm font-medium text-brand-deep hover:underline"
              >
                Open
              </Link>
              {item.deadline && !item.deadline_verified ? (
                <button
                  type="button"
                  className="text-sm font-medium text-navy hover:underline"
                  disabled={verifying === item.id}
                  onClick={() => void onVerify(item.id, item.deadline!)}
                >
                  Verify deadline
                </button>
              ) : null}
            </div>
          </li>
        ))}
        {!items.length ? (
          <li className="py-4 text-sm text-muted-foreground">None.</li>
        ) : null}
      </ul>
    </section>
  );
}

function ConversationSection({
  title,
  items,
}: {
  title: string;
  items: ObligationBoard["waiting_on_exec"];
}) {
  return (
    <section className="panel p-5">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-sm font-semibold text-navy">{title}</h2>
        <span className="text-xs tabular-nums text-muted-foreground">
          {items.length}
        </span>
      </div>
      <ul className="mt-3 divide-y divide-border">
        {items.map((c) => (
          <li key={c.id} className="py-3 first:pt-0 last:pb-0">
            <p className="font-medium text-navy">{c.summary || c.original_request || "Thread"}</p>
            {c.email_ids[0] ? (
              <Link
                href={`/dashboard/emails/${c.email_ids[0]}`}
                className="mt-1 inline-flex text-sm font-medium text-brand-deep hover:underline"
              >
                Open
              </Link>
            ) : null}
          </li>
        ))}
        {!items.length ? (
          <li className="py-4 text-sm text-muted-foreground">None.</li>
        ) : null}
      </ul>
    </section>
  );
}
