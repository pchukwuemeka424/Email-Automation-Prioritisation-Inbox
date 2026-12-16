"use client";

import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  CalendarDays,
  Link2,
  Link2Off,
  Mail,
  MoreHorizontal,
  RefreshCw,
} from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/contexts/auth-context";
import type { EmailAccount, SyncStatus } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { Spinner } from "@/components/ui/spinner";
import { PageIntro } from "@/components/shared/page-intro";
import { PageLoading } from "@/components/shared/page-status";
import { StatTile } from "@/components/shared/stat-tile";
import { AlertBanner } from "@/components/ui/alert-banner";
import { StatusChip } from "@/components/ui/status-chip";
import { cn } from "@/lib/utils";

const AUTO_SYNC_ON_SECONDS = 300;
const AUTO_SYNC_OFF_SECONDS = 3600;

function formatSyncStamp(iso: string | null | undefined): string {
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

function syncLabel(status: SyncStatus): string {
  switch (status) {
    case "idle":
      return "Idle";
    case "syncing":
      return "Syncing";
    case "pending":
      return "Pending";
    case "error":
      return "Error";
    case "disconnected":
      return "Disconnected";
    default:
      return status;
  }
}

function syncDotClass(status: SyncStatus): string {
  if (status === "idle") return "bg-success";
  if (status === "syncing" || status === "pending") return "bg-brand";
  if (status === "error") return "bg-destructive";
  return "bg-muted-foreground";
}

function shortScope(scope: string): string {
  const parts = scope.split(/[\/:]/);
  return parts[parts.length - 1] || scope;
}

function GoogleMark({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" aria-hidden>
      <path
        fill="#EA4335"
        d="M12 10.2v3.6h5.1c-.2 1.2-.9 2.2-1.9 2.9l3.1 2.4c1.8-1.7 2.8-4.1 2.8-7 0-.7-.1-1.4-.2-2H12z"
      />
      <path
        fill="#34A853"
        d="M6.6 14.3l-.9.7-2.5 1.9C4.8 19.5 8.1 21.6 12 21.6c2.7 0 5-.9 6.7-2.4l-3.1-2.4c-.9.6-2 .9-3.6.9-2.8 0-5.1-1.9-5.9-4.4z"
      />
      <path
        fill="#4A90E2"
        d="M3.2 7.1C2.4 8.7 2 10.3 2 12s.4 3.3 1.2 4.9l3.4-2.6C6.2 13.4 6 12.7 6 12s.2-1.4.6-2.3L3.2 7.1z"
      />
      <path
        fill="#FBBC05"
        d="M12 5.9c1.5 0 2.8.5 3.8 1.5l2.8-2.8C16.9 2.9 14.7 2 12 2 8.1 2 4.8 4.1 3.2 7.1l3.4 2.6C7 7.8 9.2 5.9 12 5.9z"
      />
    </svg>
  );
}

function OutlookMark({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" aria-hidden>
      <path
        fill="#0078D4"
        d="M13 4h7.5A1.5 1.5 0 0 1 22 5.5v13a1.5 1.5 0 0 1-1.5 1.5H13V4z"
      />
      <path fill="#0364B8" d="M13 12h9v6.5a1.5 1.5 0 0 1-1.5 1.5H13V12z" />
      <path
        fill="#28A8EA"
        d="M2.5 6.5A2.5 2.5 0 0 1 5 4h8v16H5a2.5 2.5 0 0 1-2.5-2.5v-11z"
      />
      <circle fill="#fff" cx="8.5" cy="12" r="3.2" />
    </svg>
  );
}

function AccountsPageInner() {
  const { user } = useAuth();
  const assistant = user?.workspace_role === "assistant";
  const searchParams = useSearchParams();
  const [accounts, setAccounts] = useState<EmailAccount[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [connecting, setConnecting] = useState<"gmail" | "outlook" | null>(
    null
  );
  const [googleConfigured, setGoogleConfigured] = useState<boolean | null>(
    null
  );
  const [googleRedirectUri, setGoogleRedirectUri] = useState<string | null>(
    null
  );
  const [busyId, setBusyId] = useState<string | null>(null);
  const [autoSync, setAutoSync] = useState(true);
  const [autoSyncBusy, setAutoSyncBusy] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [list, status, prefs] = await Promise.all([
        api.accounts(),
        api.googleStatus().catch(() => ({
          configured: false,
          redirect_uri: "",
          scopes: [] as string[],
        })),
        api.preferences().catch(() => null),
      ]);
      setAccounts(list);
      setGoogleConfigured(status.configured);
      setGoogleRedirectUri(status.redirect_uri || null);
      if (prefs) {
        setAutoSync(prefs.monitoring_frequency_seconds < AUTO_SYNC_OFF_SECONDS);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load accounts");
      setAccounts([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    const connected = searchParams.get("connected");
    if (connected === "gmail") {
      setSuccess("Gmail connected. Sync has been queued.");
    } else if (connected === "outlook") {
      setSuccess("Outlook connected. Sync has been queued.");
    }
    const err = searchParams.get("error");
    if (err) setError(err);
  }, [searchParams]);

  const overview = useMemo(() => {
    const primary = accounts[0];
    const anySyncing = accounts.some(
      (a) => a.sync_status === "syncing" || a.sync_status === "pending"
    );
    const anyError = accounts.some((a) => a.sync_status === "error");
    let status: SyncStatus = "idle";
    if (anySyncing) status = "syncing";
    else if (anyError) status = "error";
    else if (primary) status = primary.sync_status;

    const last = accounts
      .map((a) => a.last_synced_at)
      .filter(Boolean)
      .sort()
      .at(-1);

    return {
      count: accounts.length,
      status,
      lastSync: last ?? null,
    };
  }, [accounts]);

  async function connect(provider: "gmail" | "outlook") {
    setConnecting(provider);
    setError(null);
    try {
      if (provider === "gmail") {
        const status = await api.googleStatus();
        if (!status.configured) {
          setError(
            "Google OAuth not configured. Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET to .env (redirect URI: " +
              status.redirect_uri +
              "), then restart backend."
          );
          setConnecting(null);
          return;
        }
      }
      const res =
        provider === "gmail"
          ? await api.startGmailOAuth()
          : await api.startOutlookOAuth();
      window.location.href = res.authorization_url;
    } catch (e) {
      setError(e instanceof Error ? e.message : "OAuth failed to start");
      setConnecting(null);
    }
  }

  async function syncNow(id: string) {
    setBusyId(id);
    setError(null);
    try {
      await api.syncAccount(id);
      setSuccess("Sync queued");
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Sync failed");
    } finally {
      setBusyId(null);
    }
  }

  async function disconnect(id: string) {
    if (!confirm("Disconnect this account? Monitoring will stop for it."))
      return;
    setBusyId(id);
    setError(null);
    try {
      await api.disconnectAccount(id);
      setSuccess("Account disconnected");
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Disconnect failed");
    } finally {
      setBusyId(null);
    }
  }

  async function toggleAutoSync() {
    const next = !autoSync;
    setAutoSyncBusy(true);
    setError(null);
    try {
      await api.updatePreferences({
        monitoring_frequency_seconds: next
          ? AUTO_SYNC_ON_SECONDS
          : AUTO_SYNC_OFF_SECONDS,
      });
      setAutoSync(next);
      setSuccess(
        next
          ? "Auto Sync enabled (every 5 minutes)."
          : "Auto Sync paused (hourly check only)."
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to update Auto Sync");
    } finally {
      setAutoSyncBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageIntro
        eyebrow="Mailboxes"
        title="Accounts"
        description={
          assistant
            ? "You can see the executive mailboxes. Connecting or disconnecting stays with the executive."
            : "Connect Gmail or Outlook with read-only OAuth. Assistants never receive mailbox tokens."
        }
        action={
          !assistant ? (
            <div className="flex flex-wrap items-center gap-2">
              <Button
                type="button"
                variant="outline"
                className="border-border bg-white px-4"
                onClick={() => connect("gmail")}
                disabled={connecting !== null}
              >
                {connecting === "gmail" ? (
                  <Spinner className="h-4 w-4" />
                ) : (
                  <>
                    <GoogleMark className="h-4 w-4" />
                    Connect Gmail
                  </>
                )}
              </Button>
              <Button
                type="button"
                className="px-4"
                onClick={() => connect("outlook")}
                disabled={connecting !== null}
              >
                {connecting === "outlook" ? (
                  <Spinner className="h-4 w-4" />
                ) : (
                  <>
                    <OutlookMark className="h-4 w-4" />
                    Connect Outlook
                  </>
                )}
              </Button>
            </div>
          ) : null
        }
      />

      {googleConfigured === false ? (
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-950">
          <p className="font-medium">Google OAuth credentials required</p>
          <ol className="mt-2 list-decimal space-y-1 pl-5 text-xs">
            <li>Google Cloud Console → enable Gmail API</li>
            <li>
              Create OAuth client (Web) with redirect URI:
              <code className="ml-1 break-all rounded bg-white px-1">
                {googleRedirectUri ||
                  "https://your.domain/api/v1/oauth/gmail/callback"}
              </code>
            </li>
            <li>
              Put Client ID / Secret in <code>.env</code> as GOOGLE_CLIENT_ID /
              GOOGLE_CLIENT_SECRET
            </li>
            <li>
              For other users while the app is in Testing mode, add their Google
              emails under OAuth consent screen → Test users (or publish the
              app).
            </li>
            <li>
              Restart:{" "}
              <code>docker compose up -d --force-recreate backend</code>
            </li>
          </ol>
        </div>
      ) : null}

      {success ? <AlertBanner tone="success">{success}</AlertBanner> : null}

      {error ? <AlertBanner>{error}</AlertBanner> : null}

      <div className="grid gap-3 sm:grid-cols-3">
        <StatTile
          value={loading ? "—" : String(overview.count)}
          label="Connected accounts"
          icon={Link2}
        />
        <StatTile
          value={loading ? "—" : syncLabel(overview.status)}
          label="Sync status"
          icon={RefreshCw}
        />
        <StatTile
          value={loading ? "—" : formatSyncStamp(overview.lastSync)}
          label="Last sync"
          icon={Mail}
        />
      </div>

      <section className="panel p-5 sm:p-6">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-sm font-semibold text-navy">
            Connected accounts ({loading ? "—" : accounts.length})
          </h2>
          <label className="inline-flex cursor-pointer items-center gap-3 text-sm font-medium text-navy">
            <span>Auto Sync</span>
            <button
              type="button"
              role="switch"
              aria-checked={autoSync}
              disabled={autoSyncBusy || loading}
              onClick={() => void toggleAutoSync()}
              className={cn(
                "relative h-6 w-11 rounded-full transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand focus-visible:ring-offset-2 disabled:opacity-50",
                autoSync ? "bg-brand" : "bg-surface-inset"
              )}
            >
              <span
                className={cn(
                  "absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-transform",
                  autoSync ? "left-5" : "left-0.5"
                )}
              />
            </button>
          </label>
        </div>

        {loading ? (
          <PageLoading label="Loading accounts" />
        ) : !accounts.length ? (
          <EmptyState
            title="No accounts connected"
            description={
              assistant
                ? "The executive has not connected a mailbox yet."
                : "Use Connect Gmail or Connect Outlook to start syncing important mail."
            }
          />
        ) : (
          <ul className="space-y-4">
            {accounts.map((account) => {
              const ProviderMark =
                account.provider === "outlook" ? OutlookMark : GoogleMark;
              const busy = busyId === account.id;
              const scopes =
                account.granted_scopes.length > 0
                  ? account.granted_scopes.map(shortScope).join(", ")
                  : "—";

              return (
                <li
                  key={account.id}
                  className="relative rounded-xl border border-border bg-surface/40 p-4 sm:p-5"
                >
                  <button
                    type="button"
                    className="absolute right-3 top-3 rounded-lg p-1.5 text-muted-foreground hover:bg-white hover:text-navy"
                    aria-label="Account options"
                  >
                    <MoreHorizontal className="h-4 w-4" />
                  </button>

                  <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
                    <div className="min-w-0 flex-1 space-y-3 pr-8">
                      <div className="flex items-start gap-3">
                        <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg border border-border bg-white">
                          <ProviderMark className="h-6 w-6" />
                        </div>
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <p className="truncate text-base font-semibold text-navy">
                              {account.email_address}
                            </p>
                            <StatusChip>
                              {account.provider === "outlook"
                                ? "Outlook"
                                : "Gmail"}
                            </StatusChip>
                          </div>
                          <p className="mt-1.5 flex items-center gap-2 text-sm text-navy">
                            <span
                              className={cn(
                                "h-2 w-2 rounded-full",
                                syncDotClass(account.sync_status)
                              )}
                            />
                            Sync: {syncLabel(account.sync_status)}
                          </p>
                        </div>
                      </div>

                      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm text-muted-foreground">
                        <span className="inline-flex items-center gap-1.5">
                          <CalendarDays className="h-3.5 w-3.5" aria-hidden />
                          {formatSyncStamp(account.last_synced_at)}
                        </span>
                        <span className="inline-flex min-w-0 items-center gap-1.5">
                          <Link2 className="h-3.5 w-3.5 shrink-0" aria-hidden />
                          <span className="truncate">Scopes: {scopes}</span>
                        </span>
                      </div>

                      {account.error_message ? (
                        <p className="text-sm text-destructive">
                          {account.error_message}
                        </p>
                      ) : null}
                    </div>

                    {!assistant ? (
                    <div className="flex flex-wrap items-center gap-2 lg:pt-1">
                      <Button
                        type="button"
                        size="sm"
                        disabled={busy}
                        onClick={() => void syncNow(account.id)}
                      >
                        {busy ? (
                          <Spinner className="h-3.5 w-3.5" />
                        ) : (
                          <RefreshCw className="h-3.5 w-3.5" />
                        )}
                        Sync Now
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        className="bg-white"
                        disabled={busy}
                        onClick={() => void disconnect(account.id)}
                      >
                        <Link2Off className="h-3.5 w-3.5" />
                        Disconnect
                      </Button>
                    </div>
                    ) : null}
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </div>
  );
}

export default function AccountsPage() {
  return (
    <Suspense
      fallback={<PageLoading label="Loading accounts" />}
    >
      <AccountsPageInner />
    </Suspense>
  );
}
