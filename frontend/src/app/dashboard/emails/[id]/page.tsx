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
import { AlertBanner } from "@/components/ui/alert-banner";
import { PageLoading } from "@/components/shared/page-status";
import { StatusChip } from "@/components/ui/status-chip";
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
      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-brand-faint text-brand-deep">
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
  const [reply, setReply] = useState("");
  const [replyBusy, setReplyBusy] = useState(false);
  const [escalateNote, setEscalateNote] = useState("");

  useEffect(() => {
    void (async () => {
      setLoading(true);
      setError(null);
      try {
        const detail = await api.email(id);
        setEmail(detail);
        setReply(detail.suggested_reply || "");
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
    return <PageLoading label="Loading message" />;
  }

  if (error && !email) {
    return (
      <div className="space-y-4">
        <BackLink from={from} />
        <AlertBanner>{error}</AlertBanner>
      </div>
    );
  }

  if (!email) {
    return (
      <div className="space-y-4">
        <BackLink from={from} />
        <AlertBanner>Email not found</AlertBanner>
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
      className="space-y-5"
    >
      <BackLink from={from} />

      {error ? <AlertBanner>{error}</AlertBanner> : null}
      {message ? <AlertBanner tone="success">{message}</AlertBanner> : null}

      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div className="flex min-w-0 items-start gap-3">
          <div className="mt-1 flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-brand-faint text-brand-deep">
            <Mail className="h-5 w-5" aria-hidden />
          </div>
          <div className="min-w-0">
            <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-brand-deep">
              Message
            </p>
            <h1 className="mt-1 text-2xl font-semibold tracking-tight text-navy sm:text-[1.75rem]">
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
          <span className="inline-flex items-center gap-2 rounded-lg border border-border bg-white px-3 py-2 text-sm font-medium text-navy">
            <Layers className="h-4 w-4 text-brand-deep" aria-hidden />
            {priorityLabel(email.priority_score)}
          </span>
          {email.provider_web_link ? (
            <a
              href={email.provider_web_link}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex h-10 items-center gap-2 rounded-lg border border-border bg-white px-3.5 text-sm font-medium text-navy hover:bg-surface"
            >
              <ExternalLink className="h-4 w-4" />
              Open in {providerLabel}
            </a>
          ) : null}
        </div>
      </div>

      <div className="panel overflow-hidden">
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
            <StatusChip>{actionRequiredLabel}</StatusChip>
          </InsightCell>
        </div>
      </div>

      <section className="panel p-5 sm:p-6">
        <div className="mb-3 flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-brand-deep" aria-hidden />
          <h2 className="text-sm font-semibold text-navy">AI Summary</h2>
        </div>
        <p className="text-sm leading-relaxed text-navy">
          {email.ai_summary || "No summary available yet."}
        </p>
        <div className="mt-4 flex flex-wrap gap-2">
          {(
            [
              ["not_important", "Not important"],
              ["always_vip", "Always VIP"],
              ["wrong_deadline", "Wrong deadline"],
              ["not_action", "Not an action"],
            ] as const
          ).map(([kind, label]) => (
            <Button
              key={kind}
              type="button"
              variant="outline"
              size="sm"
              className="bg-white"
              onClick={() =>
                void api.correctEmail(email.id, kind).then((detail) => {
                  setEmail(detail);
                  setMessage(`Correction saved: ${label}`);
                })
              }
            >
              {label}
            </Button>
          ))}
        </div>
        {email.classification_explanation.length ? (
          <div className="mt-4 rounded-lg border border-brand/20 bg-brand-faint/60 px-4 py-3">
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

      <section className="grid gap-4 lg:grid-cols-2">
        <div className="panel p-5">
          <h2 className="text-sm font-semibold text-navy">Recipients</h2>
          {email.recipients.length ? (
            <ul className="mt-3 space-y-1.5 text-sm text-navy">
              {email.recipients.map((r, i) => (
                <li key={`${r.email}-${i}`}>
                  <span className="uppercase text-xs text-muted-foreground">
                    {r.type}
                  </span>{" "}
                  {r.name ? `${r.name} <${r.email}>` : r.email}
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-3 text-sm text-muted-foreground">No recipients stored.</p>
          )}
        </div>
        <div className="panel p-5">
          <h2 className="text-sm font-semibold text-navy">Attachments</h2>
          {email.attachments.length ? (
            <ul className="mt-3 space-y-1.5 text-sm text-navy">
              {email.attachments.map((a, i) => (
                <li key={`${a.filename}-${i}`}>
                  {a.filename}
                  {a.size ? ` · ${Math.round(a.size / 1024)} KB` : ""}
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-3 text-sm text-muted-foreground">No attachments.</p>
          )}
        </div>
      </section>

      {email.extracted_deadlines.length ? (
        <section className="panel p-5">
          <h2 className="text-sm font-semibold text-navy">Extracted deadlines</h2>
          <ul className="mt-3 space-y-2 text-sm text-navy">
            {email.extracted_deadlines.map((d, i) => (
              <li key={i}>
                {d.resolved_at ? formatDate(d.resolved_at) : d.raw_text || "Date"}
                {d.verified ? " · verified" : " · unverified"}
                {d.raw_text ? ` · ${d.raw_text}` : ""}
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {email.conversation_id ? (
        <p className="text-sm">
          <Link
            href="/dashboard/conversations"
            className="font-medium text-brand-deep hover:underline"
          >
            View conversation thread
          </Link>
        </p>
      ) : null}

      <section className="panel p-5 sm:p-6">
        <h2 className="text-sm font-semibold text-navy">Suggested reply</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Copy this into Gmail or Outlook. Inbox Sentinel does not send or create drafts.
        </p>
        <label className="mt-3 block">
          <span className="sr-only">Suggested reply text</span>
          <textarea
            className="min-h-[220px] w-full rounded-lg border border-border bg-surface px-3 py-2.5 text-sm leading-relaxed text-navy focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20"
            value={reply}
            onChange={(e) => setReply(e.target.value)}
            placeholder="Generate a copy-only reply"
          />
        </label>
        <div className="mt-3 flex flex-wrap gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={replyBusy}
            onClick={() =>
              void (async () => {
                setReplyBusy(true);
                try {
                  const res = await api.suggestedReplyForEmail(email.id);
                  setReply(res.suggested_reply);
                } catch (e) {
                  setError(e instanceof Error ? e.message : "Could not generate reply");
                } finally {
                  setReplyBusy(false);
                }
              })()
            }
          >
            {replyBusy ? "Generating…" : "Generate reply"}
          </Button>
          <Button
            type="button"
            size="sm"
            onClick={() =>
              void navigator.clipboard.writeText(reply).then(() => {
                setCopied(true);
                window.setTimeout(() => setCopied(false), 1500);
              })
            }
          >
            Copy reply
          </Button>
        </div>
        {email.detected_actions[0]?.id ? (
          <div className="mt-4 flex flex-col gap-2 sm:flex-row">
            <input
              className="h-10 flex-1 rounded-lg border border-border bg-surface px-3 text-sm"
              placeholder="Escalation note for the executive"
              value={escalateNote}
              onChange={(e) => setEscalateNote(e.target.value)}
            />
            <Button
              type="button"
              variant="outline"
              onClick={() =>
                void api
                  .escalateAction(email.detected_actions[0].id!, escalateNote || "Needs executive attention")
                  .then(() => setMessage("Escalated to the executive."))
              }
            >
              Escalate
            </Button>
          </div>
        ) : null}
      </section>

      {email.detected_actions.length ? (
        <section className="panel p-5 sm:p-6">
          <div className="mb-4 flex items-center gap-2">
            <ListChecks className="h-4 w-4 text-brand-deep" aria-hidden />
            <h2 className="text-sm font-semibold text-navy">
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
                  className="flex flex-col gap-3 rounded-lg border border-border bg-surface/50 p-4 sm:flex-row sm:items-center sm:justify-between"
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
          "panel p-5 sm:p-6",
          fullscreen && "fixed inset-4 z-50 overflow-auto shadow-soft"
        )}
      >
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Mail className="h-4 w-4 text-brand-deep" aria-hidden />
            <h2 className="text-sm font-semibold text-navy">Message</h2>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="bg-white"
              onClick={() => void copyText()}
            >
              <Copy className="h-3.5 w-3.5" />
              {copied ? "Copied" : "Copy Text"}
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="bg-white"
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

        {email.body_redacted ? (
          <p className="mb-3 text-sm text-muted-foreground">
            Full message body is hidden. The executive can allow assistant body access in Team settings.
          </p>
        ) : null}
        <div className="rounded-lg border border-border bg-white pl-1">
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
      fallback={<PageLoading label="Loading message" />}
    >
      <EmailDetailInner />
    </Suspense>
  );
}
