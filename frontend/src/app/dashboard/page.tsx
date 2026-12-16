"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  Clock3,
  Inbox,
  ListChecks,
  ShieldAlert,
} from "lucide-react";
import { api } from "@/lib/api";
import type { DashboardHome } from "@/lib/types";
import { useAuth } from "@/contexts/auth-context";
import { BriefDocument } from "@/components/dashboard/brief-document";
import { PageIntro } from "@/components/shared/page-intro";
import { PageLoading } from "@/components/shared/page-status";
import { StatTile } from "@/components/shared/stat-tile";
import { AlertBanner } from "@/components/ui/alert-banner";
import { formatDate } from "@/lib/utils";

export default function DashboardHomePage() {
  const { user } = useAuth();
  const [home, setHome] = useState<DashboardHome | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    void (async () => {
      try {
        setHome(await api.home());
      } catch (e) {
        setError(e instanceof Error ? e.message : "Failed to load home");
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  if (loading) {
    return <PageLoading label="Loading home" />;
  }

  if (error || !home) {
    return <AlertBanner>{error || "Home unavailable"}</AlertBanner>;
  }

  const assistant = home.is_assistant || user?.workspace_role === "assistant";
  const today = new Intl.DateTimeFormat(undefined, {
    weekday: "long",
    day: "numeric",
    month: "long",
  }).format(new Date());

  if (assistant) {
    return (
      <div className="space-y-6">
        <PageIntro
          eyebrow={today}
          title="Obligation queue"
          description="Work the executive inbox from this queue. Completing items updates Inbox Sentinel only."
        />
        <div className="grid gap-3 sm:grid-cols-3">
          <StatTile
            label="Open actions"
            value={home.stats.pending_actions}
            icon={ListChecks}
          />
          <StatTile
            label="Overdue"
            value={home.stats.overdue_actions}
            icon={AlertTriangle}
            tone="danger"
          />
          <StatTile
            label="Critical mail"
            value={home.stats.critical_emails}
            icon={ShieldAlert}
            tone="warning"
          />
        </div>
        <section className="panel p-5">
          <div className="flex items-center justify-between gap-3">
            <h2 className="text-sm font-semibold text-navy">Queue by deadline</h2>
            <Link
              href="/dashboard/actions"
              className="inline-flex items-center gap-1 text-sm font-medium text-brand-deep hover:underline"
            >
              Full actions board
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          <ul className="mt-4 divide-y divide-border">
            {home.queue.map((item) => (
              <li key={item.id} className="py-3 first:pt-0 last:pb-0">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-brand-deep">
                  {(item.action_type || "action").replace(/_/g, " ")}
                </p>
                <p className="mt-1 font-medium text-navy">{item.description}</p>
                <p className="mt-1 text-xs text-muted-foreground">
                  {item.subject || "No subject"}
                  {item.deadline ? ` · due ${formatDate(item.deadline)}` : ""}
                </p>
                <Link
                  href={`/dashboard/emails/${item.email_id}?from=actions`}
                  className="mt-2 inline-flex text-sm font-medium text-brand-deep hover:underline"
                >
                  Open message
                </Link>
              </li>
            ))}
            {!home.queue.length ? (
              <li className="py-6 text-sm text-muted-foreground">Queue is clear.</li>
            ) : null}
          </ul>
        </section>
        <section className="panel p-5">
          <h2 className="text-sm font-semibold text-navy">Overdue</h2>
          <ul className="mt-3 divide-y divide-border">
            {home.overdue.map((item) => (
              <li key={item.id} className="py-3 first:pt-0 last:pb-0">
                <Link
                  href={`/dashboard/emails/${item.email_id}?from=actions`}
                  className="font-medium text-navy hover:underline"
                >
                  {item.description}
                </Link>
                {item.deadline ? (
                  <p className="mt-1 text-xs text-muted-foreground">
                    {formatDate(item.deadline)}
                  </p>
                ) : null}
              </li>
            ))}
            {!home.overdue.length ? (
              <li className="py-4 text-sm text-muted-foreground">Nothing overdue.</li>
            ) : null}
          </ul>
        </section>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageIntro
        eyebrow={today}
        title="Morning brief"
        description="Critical items, waiting-on-me threads, and the one-page brief. The assistant works the queue."
        action={
          <Link
            href="/dashboard/priority"
            className="inline-flex items-center gap-2 rounded-lg border border-border bg-white px-3.5 py-2 text-sm font-medium text-navy hover:bg-surface"
          >
            <Inbox className="h-4 w-4" />
            Browse inbox
          </Link>
        }
      />
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatTile
          label="Critical"
          value={home.stats.critical_emails}
          icon={ShieldAlert}
          tone="danger"
        />
        <StatTile
          label="Waiting on me"
          value={home.waiting_on_me.length}
          icon={Clock3}
        />
        <StatTile
          label="Overdue"
          value={home.stats.overdue_actions}
          icon={AlertTriangle}
          tone="warning"
        />
        <StatTile
          label="Open actions"
          value={home.stats.pending_actions}
          icon={ListChecks}
          tone="neutral"
        />
      </div>
      <div className="grid gap-4 xl:grid-cols-[minmax(0,1.15fr)_minmax(0,0.85fr)]">
        <section className="panel p-5 sm:p-6">
          <p className="mb-4 text-[11px] font-semibold uppercase tracking-[0.16em] text-muted-foreground">
            Daily report
          </p>
          <BriefDocument brief={home.brief} />
        </section>
        <div className="space-y-4">
          <section className="panel p-5">
            <div className="flex items-center justify-between gap-3">
              <h2 className="text-sm font-semibold text-navy">Critical</h2>
              <Link
                href="/dashboard/critical"
                className="text-xs font-medium text-brand-deep hover:underline"
              >
                View all
              </Link>
            </div>
            <ul className="mt-3 divide-y divide-border">
              {home.critical.map((item) => (
                <li key={item.id} className="py-3 first:pt-0 last:pb-0">
                  <Link
                    href={`/dashboard/emails/${item.id}`}
                    className="font-medium text-navy hover:underline"
                  >
                    {item.subject || "(No subject)"}
                  </Link>
                  {item.ai_summary ? (
                    <p className="mt-1 line-clamp-2 text-sm text-muted-foreground">
                      {item.ai_summary}
                    </p>
                  ) : null}
                </li>
              ))}
              {!home.critical.length ? (
                <li className="py-4 text-sm text-muted-foreground">No critical mail.</li>
              ) : null}
            </ul>
          </section>
          <section className="panel p-5">
            <div className="flex items-center justify-between gap-3">
              <h2 className="text-sm font-semibold text-navy">Waiting on me</h2>
              <Link
                href="/dashboard/conversations"
                className="text-xs font-medium text-brand-deep hover:underline"
              >
                Conversations
              </Link>
            </div>
            <ul className="mt-3 divide-y divide-border">
              {home.waiting_on_me.map((c) => (
                <li key={c.id} className="py-3 first:pt-0 last:pb-0">
                  <p className="font-medium text-navy">
                    {c.summary || c.original_request || "Thread"}
                  </p>
                  {c.email_ids[0] ? (
                    <Link
                      href={`/dashboard/emails/${c.email_ids[0]}`}
                      className="mt-1 inline-flex text-sm font-medium text-brand-deep hover:underline"
                    >
                      Open thread
                    </Link>
                  ) : null}
                </li>
              ))}
              {!home.waiting_on_me.length ? (
                <li className="py-4 text-sm text-muted-foreground">
                  Nobody is waiting on you.
                </li>
              ) : null}
            </ul>
          </section>
        </div>
      </div>
    </div>
  );
}
