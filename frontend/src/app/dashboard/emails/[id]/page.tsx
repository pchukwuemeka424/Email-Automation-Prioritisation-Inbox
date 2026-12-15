"use client";

import { Suspense, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import {
  ArrowLeft,
  Check,
  Copy,
  ExternalLink,
  Layers,
  ListChecks,
  Mail,
  Maximize2,
  Minimize2,
  MoreHorizontal,
  ShieldCheck,
  Sparkles,
  Zap,
} from "lucide-react";
import { api } from "@/lib/api";
import type { EmailDetail } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";
import { cn, formatDate, priorityLabel } from "@/lib/utils";

function looksLikeCss(text: string): boolean {
  const t = text.trim();
  if (!t) return false;
  const braces = (t.match(/[{}]/g) || []).length;
  if (braces >= 4 && /font-family|padding\s*:|margin\s*:|border-spacing/i.test(t)) {
    return true;
  }
  return (
    t.startsWith("#outlook") ||
    t.startsWith("body {") ||
    t.startsWith("* {")
  );
}

function cleanEmailHtml(html: string): string {
  let cleaned = html
    .replace(/<style[\s\S]*?<\/style>/gi, "")
    .replace(/<head[\s\S]*?<\/head>/gi, "");
  cleaned = cleaned.replace(
    /^[\s\S]*?(?=<(?:div|table|p|h[1-6]|ul|ol|section|article|span|a|tbody|tr|td)\b)/i,
    ""
  );
  return cleaned.trim();
}

function htmlToPlainPreview(html: string): string {
  return html
    .replace(/<style[\s\S]*?<\/style>/gi, "")
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function readableBody(email: EmailDetail): { html?: string; text?: string } {
  if (email.body_html_sanitized?.trim()) {
    const cleaned = cleanEmailHtml(email.body_html_sanitized);
    const stripped = htmlToPlainPreview(cleaned);
    if (stripped.length > 40 && !looksLikeCss(stripped)) {
      return { html: cleaned };
    }
  }
  const text = (email.body_text || "").trim();
  if (text && !looksLikeCss(text)) {
    return { text };
  }
  if (email.snippet?.trim()) {
    return { text: email.snippet };
  }
  return { text: "No readable message body available." };
}

function formatActionType(type?: string | null): string {
  if (!type) return "Action";
  return type
    .replace(/_/g, " ")
    .toLowerCase()
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

function formatStamp(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return new Intl.DateTimeFormat("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  })
    .format(d)
    .replace(",", "");
}

function InsightCell({
  icon: Icon,
  label,
  children,
}: {
  icon: React.ComponentType<{ className?: string }>;
  label: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex items-start gap-3 px-4 py-3 sm:px-5">
      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-brand-faint text-brand-deep">
        <Icon className="h-4 w-4" aria-hidden />
      </div>
      <div className="min-w-0">
        <p className="text-xs font-medium text-muted-foreground">{label}</p>
        <div className="mt-0.5 text-sm font-semibold text-navy">{children}</div>
      </div>
    </div>
  );
}

function EmailDetailInner() {
  const params = useParams();
  const searchParams = useSearchParams();
  const id = String(params.id);
  const from = searchParams.get("from");
  const [email, setEmail] = useState<EmailDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busyActionId, setBusyActionId] = useState<string | null>(null);
  const [fullscreen, setFullscreen] = useState(false);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    void (async () => {
      setLoading(true);
      setError(null);
      try {
        const detail = await api.email(id);
        setEmail(detail);
      } catch (e) {
        setError(e instanceof Error ? e.message : "Failed to load email");
      } finally {
        setLoading(false);
      }
    })();
  }, [id]);

  const body = useMemo(
    () => (email ? readableBody(email) : { text: "" }),
    [email]
  );

  const plainText = useMemo(() => {
    if (!email) return "";
    if (body.text) return body.text;
    if (body.html) return htmlToPlainPreview(body.html);
    return email.snippet || "";
  }, [email, body]);

  const primaryAction = email?.detected_actions?.[0];
  const actionRequiredLabel = primaryAction?.action_type
    ? formatActionType(primaryAction.action_type)
    : email?.requires_action
      ? "Yes"
      : "None";

  async function completeAction(actionId: string) {
    setBusyActionId(actionId);
    setError(null);
    try {
      await api.updateAction(actionId, { status: "completed" });
      const detail = await api.email(id);
      setEmail(detail);
      setMessage("Action marked as complete.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to update action");
    } finally {
      setBusyActionId(null);
    }
  }

  async function copyText() {
    try {
      await navigator.clipboard.writeText(plainText);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      setError("Could not copy message text");
    }
  }

  if (loading) {
    return (
      <div className="flex justify-center py-16">
        <Spinner className="h-8 w-8" />
      </div>
    );
  }

  if (error && !email) {
    return (
      <div className="mx-auto max-w-5xl space-y-4">
        <BackLink from={from} />
        <p className="rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          {error}
        </p>
      </div>
    );
  }

  if (!email) {
    return (
      <div className="mx-auto max-w-5xl space-y-4">
        <BackLink from={from} />
        <p className="rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          Email not found
        </p>
      </div>
    );
  }

  const providerLabel =
    email.provider === "outlook"
      ? "Outlook"
      : email.provider === "gmail"
        ? "Gmail"
        : email.provider;

  return (
    <div
      className={cn(
        "mx-auto space-y-5",
        fullscreen ? "max-w-6xl" : "max-w-5xl"
      )}
    >
      <BackLink from={from} />

      {error ? (
        <p className="rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          {error}
        </p>
      ) : null}
      {message ? (
        <p className="rounded-2xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
          {message}
        </p>
      ) : null}

      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div className="flex min-w-0 items-start gap-3">
          <div className="mt-1 flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-brand-faint text-brand-deep">
            <Mail className="h-5 w-5" aria-hidden />
          </div>
          <div className="min-w-0">
            <h1 className="text-2xl font-bold tracking-tight text-navy sm:text-3xl">
              {email.subject || "(No subject)"}
            </h1>
            <p className="mt-2 text-sm text-muted-foreground">
              From{" "}
              {email.sender.name
                ? `${email.sender.name} <${email.sender.email}>`
                : email.sender.email}{" "}
              · {formatStamp(email.received_at)}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 lg:pt-1">
          <span className="inline-flex items-center gap-2 rounded-xl border border-border bg-white px-3 py-2 text-sm font-medium text-navy shadow-card">
            <Layers className="h-4 w-4 text-brand-deep" aria-hidden />
            {priorityLabel(email.priority_score)}
          </span>
          {email.provider_web_link ? (
            <a
              href={email.provider_web_link}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex h-10 items-center gap-2 rounded-xl border border-brand/40 bg-white px-3.5 text-sm font-medium text-brand-deep hover:bg-brand-faint"
            >
              <ExternalLink className="h-4 w-4" />
              Open in {providerLabel}
            </a>
          ) : null}
        </div>
      </div>

      <div className="overflow-hidden rounded-2xl border border-border bg-white shadow-card">
        <div className="grid divide-y divide-border sm:grid-cols-2 sm:divide-x sm:divide-y-0 xl:grid-cols-4">
          <InsightCell icon={Sparkles} label="AI Classification">
            {email.classification
              ? email.classification
                  .replace(/_/g, " ")
                  .toLowerCase()
                  .replace(/\b\w/g, (c) => c.toUpperCase())
              : "Unclassified"}
          </InsightCell>
          <InsightCell icon={Layers} label="Priority Score">
            {email.priority_score ?? "—"} / 100
          </InsightCell>
          <InsightCell icon={ShieldCheck} label="Confidence">
            {email.ai_confidence != null
              ? `${Math.round(email.ai_confidence * 100)}%`
              : "—"}
          </InsightCell>
          <InsightCell icon={Zap} label="Action Required">
            <span className="inline-flex rounded-full bg-brand-faint px-2.5 py-0.5 text-xs font-semibold text-brand-deep">
              {actionRequiredLabel}
            </span>
          </InsightCell>
        </div>
      </div>

      <section className="rounded-2xl border border-border bg-white p-5 shadow-card sm:p-6">
        <div className="mb-3 flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-brand-deep" aria-hidden />
          <h2 className="text-base font-semibold text-navy">AI Summary</h2>
        </div>
        <p className="text-sm leading-relaxed text-navy">
          {email.ai_summary || "No summary available yet."}
        </p>
        {email.classification_explanation.length ? (
          <div className="mt-4 rounded-xl border border-brand/20 bg-brand-faint/60 px-4 py-3">
            <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-brand-deep">
              Key takeaways
            </p>
            <ul className="list-disc space-y-1.5 pl-5 text-sm text-navy">
              {email.classification_explanation.map((line, i) => (
                <li key={i}>{line}</li>
              ))}
            </ul>
          </div>
        ) : null}
      </section>

      {email.detected_actions.length ? (
        <section className="rounded-2xl border border-border bg-white p-5 shadow-card sm:p-6">
          <div className="mb-4 flex items-center gap-2">
            <ListChecks className="h-4 w-4 text-brand-deep" aria-hidden />
            <h2 className="text-base font-semibold text-navy">
              Detected Actions ({email.detected_actions.length})
            </h2>
          </div>
          <ul className="space-y-3">
            {email.detected_actions.map((action, i) => {
              const open =
                action.status === "pending" || action.status === "in_progress";
              return (
                <li
                  key={action.id || i}
                  className="flex flex-col gap-3 rounded-xl border border-border bg-surface/40 p-4 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded-full bg-brand-faint px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wide text-brand-deep">
                        {formatActionType(action.action_type)}
                      </span>
                      {action.status ? (
                        <span className="rounded-full bg-white px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wide text-muted-foreground">
                          {action.status}
                        </span>
                      ) : null}
                      {action.priority != null ? (
                        <span className="rounded-full bg-white px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wide text-muted-foreground">
                          Priority {action.priority}
                        </span>
                      ) : null}
                    </div>
                    <p className="mt-2 font-medium text-navy">
                      {action.description || "No description"}
                    </p>
                    {action.deadline ? (
                      <p className="mt-1 text-xs text-muted-foreground">
                        Deadline: {formatDate(action.deadline)}
                      </p>
                    ) : null}
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    {action.id && open ? (
                      <Button
                        type="button"
                        size="sm"
                        className="rounded-xl"
                        disabled={busyActionId === action.id}
                        onClick={() => void completeAction(action.id!)}
                      >
                        {busyActionId === action.id ? (
                          <Spinner className="h-3.5 w-3.5" />
                        ) : (
                          <Check className="h-3.5 w-3.5" />
                        )}
                        Mark as Complete
                      </Button>
                    ) : null}
                    {action.id ? (
                      <Link
                        href="/dashboard/actions"
                        className="rounded-lg p-2 text-muted-foreground hover:bg-white hover:text-navy"
                        aria-label="Open actions"
                      >
                        <MoreHorizontal className="h-4 w-4" />
                      </Link>
                    ) : null}
                  </div>
                </li>
              );
            })}
          </ul>
        </section>
      ) : null}

      <section
        className={cn(
          "rounded-2xl border border-border bg-white p-5 shadow-card sm:p-6",
          fullscreen && "fixed inset-4 z-50 overflow-auto shadow-soft"
        )}
      >
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Mail className="h-4 w-4 text-brand-deep" aria-hidden />
            <h2 className="text-base font-semibold text-navy">Message</h2>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="rounded-xl bg-white"
              onClick={() => void copyText()}
            >
              <Copy className="h-3.5 w-3.5" />
              {copied ? "Copied" : "Copy Text"}
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="rounded-xl bg-white"
              onClick={() => setFullscreen((v) => !v)}
            >
              {fullscreen ? (
                <Minimize2 className="h-3.5 w-3.5" />
              ) : (
                <Maximize2 className="h-3.5 w-3.5" />
              )}
              {fullscreen ? "Exit Full Screen" : "Full Screen"}
            </Button>
          </div>
        </div>

        <div className="rounded-xl border border-border bg-white pl-1">
          <div className="border-l-4 border-brand px-4 py-4 sm:px-5">
            {body.html ? (
              <div
                className="prose prose-sm max-w-none text-navy [&_a]:text-brand [&_img]:max-w-full"
                dangerouslySetInnerHTML={{ __html: body.html }}
              />
            ) : (
              <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed text-navy">
                {body.text}
              </pre>
            )}
          </div>
        </div>
      </section>

      {fullscreen ? (
        <button
          type="button"
          className="fixed inset-0 z-40 bg-navy/40"
          aria-label="Close full screen"
          onClick={() => setFullscreen(false)}
        />
      ) : null}
    </div>
  );
}

function BackLink({ from }: { from?: string | null }) {
  const toActions = from === "actions";
  return (
    <Link
      href={toActions ? "/dashboard/actions" : "/dashboard/priority"}
      className="inline-flex items-center gap-1.5 text-sm font-medium text-brand-deep hover:underline"
    >
      <ArrowLeft className="h-4 w-4" />
      {toActions ? "Back to Actions" : "Back to inbox"}
    </Link>
  );
}

export default function EmailDetailPage() {
  return (
    <Suspense
      fallback={
        <div className="flex justify-center py-16">
          <Spinner className="h-8 w-8" />
        </div>
      }
    >
      <EmailDetailInner />
    </Suspense>
  );
}
