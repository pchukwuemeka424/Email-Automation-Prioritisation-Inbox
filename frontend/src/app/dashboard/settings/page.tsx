"use client";

import { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Bell,
  CalendarDays,
  Check,
  Clock3,
  Copy,
  ExternalLink,
  Flag,
  Layers,
  Link2,
  Link2Off,
  Mail,
  MessageCircle,
  Moon,
  Pencil,
  Send,
  User,
  Users,
  Shield,
  History,
} from "lucide-react";
import {
  ActivityPanel,
  SecurityPanel,
  TeamPanel,
} from "@/components/settings/workspace-panels";
import { api } from "@/lib/api";
import type {
  TelegramLinkResponse,
  TelegramStatus,
  UserPreferences,
  WhatsAppStatus,
} from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Spinner } from "@/components/ui/spinner";
import { PageIntro } from "@/components/shared/page-intro";
import { PageLoading } from "@/components/shared/page-status";
import { AlertBanner } from "@/components/ui/alert-banner";
import { StatusChip } from "@/components/ui/status-chip";
import { useAuth } from "@/contexts/auth-context";
import { cn } from "@/lib/utils";

const TIMEZONES = [
  "UTC",
  "Africa/Lagos",
  "Europe/London",
  "America/New_York",
  "America/Los_Angeles",
  "Asia/Dubai",
  "Asia/Singapore",
];

const AI_MODELS = [
  "openai/gpt-4o-mini",
  "openai/gpt-4o",
  "openai/gpt-4.1-mini",
  "anthropic/claude-3.5-sonnet",
  "google/gemini-2.0-flash-001",
];

const BRIEFING_TIMES = [
  "06:00",
  "07:00",
  "08:00",
  "09:00",
  "10:00",
  "12:00",
  "18:00",
  "20:00",
];

function SectionCard({
  icon: Icon,
  title,
  description,
  action,
  children,
}: {
  icon: React.ComponentType<{ className?: string }>;
  title: string;
  description: string;
  action?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <section className="panel p-5 sm:p-6">
      <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-brand-faint text-brand-deep">
            <Icon className="h-5 w-5" aria-hidden />
          </div>
          <div>
            <h2 className="text-base font-semibold text-navy">{title}</h2>
            <p className="mt-0.5 text-sm text-muted-foreground">{description}</p>
          </div>
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}

function GoldCheck({
  checked,
  onChange,
  id,
}: {
  checked: boolean;
  onChange: (next: boolean) => void;
  id?: string;
}) {
  return (
    <button
      id={id}
      type="button"
      role="checkbox"
      aria-checked={checked}
      onClick={() => onChange(!checked)}
      className={cn(
        "flex h-5 w-5 shrink-0 items-center justify-center rounded-md border transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand focus-visible:ring-offset-1",
        checked
          ? "border-brand bg-brand text-white"
          : "border-border bg-white text-transparent hover:border-brand/50"
      )}
    >
      <Check className="h-3.5 w-3.5" strokeWidth={3} aria-hidden />
    </button>
  );
}

function FieldShell({
  label,
  htmlFor,
  children,
}: {
  label: string;
  htmlFor: string;
  children: React.ReactNode;
}) {
  return (
    <div className="space-y-1.5">
      <Label htmlFor={htmlFor} className="text-sm font-medium text-navy">
        {label}
      </Label>
      {children}
    </div>
  );
}

export default function SettingsPage() {
  const { user, refreshUser } = useAuth();
  const [prefs, setPrefs] = useState<UserPreferences | null>(null);
  const [telegramLink, setTelegramLink] =
    useState<TelegramLinkResponse | null>(null);
  const [telegramStatus, setTelegramStatus] = useState<TelegramStatus | null>(
    null
  );
  const [botToken, setBotToken] = useState("");
  const [botUsername, setBotUsername] = useState("");
  const [savingBot, setSavingBot] = useState(false);
  const [clearingBot, setClearingBot] = useState(false);
  const [linking, setLinking] = useState(false);
  const [unlinking, setUnlinking] = useState(false);
  const [waitingForLink, setWaitingForLink] = useState(false);
  const [copiedCode, setCopiedCode] = useState(false);
  const [whatsappStatus, setWhatsappStatus] = useState<WhatsAppStatus | null>(
    null
  );
  const [waToken, setWaToken] = useState("");
  const [waPhoneNumberId, setWaPhoneNumberId] = useState("");
  const [waPhone, setWaPhone] = useState("");
  const [waVerifyCode, setWaVerifyCode] = useState("");
  const [savingWa, setSavingWa] = useState(false);
  const [clearingWa, setClearingWa] = useState(false);
  const [startingWaLink, setStartingWaLink] = useState(false);
  const [verifyingWa, setVerifyingWa] = useState(false);
  const [unlinkingWa, setUnlinkingWa] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const pollRef = useRef<number | null>(null);

  const telegramLinked =
    Boolean(user?.telegram_linked) || Boolean(telegramStatus?.linked);
  const whatsappLinked =
    Boolean(user?.whatsapp_linked) || Boolean(whatsappStatus?.linked);

  useEffect(() => {
    void (async () => {
      setLoading(true);
      setError(null);
      try {
        const [p, tg, wa] = await Promise.all([
          api.preferences(),
          api.telegramStatus().catch(() => null),
          api.whatsappStatus().catch(() => null),
        ]);
        setPrefs(p);
        setTelegramStatus(tg);
        setWhatsappStatus(wa);
        if (tg?.bot_username) setBotUsername(tg.bot_username);
        if (wa?.phone_number_id) setWaPhoneNumberId(wa.phone_number_id);
        if (wa?.linked_phone) setWaPhone(wa.linked_phone);
      } catch (e) {
        setError(e instanceof Error ? e.message : "Failed to load settings");
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  useEffect(() => {
    return () => {
      if (pollRef.current != null) window.clearInterval(pollRef.current);
    };
  }, []);

  useEffect(() => {
    if (!waitingForLink) return;
    if (pollRef.current != null) window.clearInterval(pollRef.current);

    pollRef.current = window.setInterval(() => {
      void (async () => {
        try {
          const [status] = await Promise.all([
            api.telegramStatus(),
            refreshUser(),
          ]);
          setTelegramStatus(status);
          if (status.linked) {
            setWaitingForLink(false);
            setTelegramLink(null);
            setMessage("Telegram linked successfully.");
            if (pollRef.current != null) {
              window.clearInterval(pollRef.current);
              pollRef.current = null;
            }
          }
        } catch {
          /* keep polling until expiry */
        }
      })();
    }, 3000);

    const stop = window.setTimeout(() => {
      setWaitingForLink(false);
      if (pollRef.current != null) {
        window.clearInterval(pollRef.current);
        pollRef.current = null;
      }
    }, 10 * 60 * 1000);

    return () => {
      window.clearTimeout(stop);
      if (pollRef.current != null) {
        window.clearInterval(pollRef.current);
        pollRef.current = null;
      }
    };
  }, [waitingForLink, refreshUser]);

  async function save() {
    if (!prefs) return;
    setSaving(true);
    setMessage(null);
    setError(null);
    try {
      const updated = await api.updatePreferences({
        timezone: prefs.timezone,
        monitoring_frequency_seconds: prefs.monitoring_frequency_seconds,
        ai_provider: prefs.ai_provider,
        ai_model: prefs.ai_model,
        data_retention_days: prefs.data_retention_days,
        privacy_local_ai_preferred: prefs.privacy_local_ai_preferred,
        important_only: prefs.important_only,
        important_senders: prefs.important_senders,
        trusted_organisations: prefs.trusted_organisations,
        ignored_senders: prefs.ignored_senders,
        notifications: prefs.notifications,
      });
      setPrefs(updated);
      setMessage("Settings saved.");
      await refreshUser();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Save failed");
    } finally {
      setSaving(false);
    }
  }

  async function saveBotCredentials() {
    setError(null);
    setMessage(null);
    if (!botToken.trim() || !botUsername.trim()) {
      setError("Enter both bot token and bot username.");
      return;
    }
    setSavingBot(true);
    try {
      const status = await api.saveTelegramBot({
        bot_token: botToken.trim(),
        bot_username: botUsername.trim(),
      });
      setTelegramStatus(status);
      setBotUsername(status.bot_username || botUsername.trim().replace(/^@/, ""));
      setBotToken("");
      setMessage(
        "Bot credentials saved. Generate a link code to connect your Telegram chat."
      );
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Failed to save Telegram bot credentials"
      );
    } finally {
      setSavingBot(false);
    }
  }

  async function clearBotCredentials() {
    if (
      !confirm(
        "Remove saved bot credentials? You will need to enter them again to link Telegram."
      )
    )
      return;
    setClearingBot(true);
    setError(null);
    setMessage(null);
    try {
      const status = await api.clearTelegramBot();
      setTelegramStatus(status);
      setBotToken("");
      setBotUsername("");
      setTelegramLink(null);
      setWaitingForLink(false);
      setMessage("Bot credentials removed.");
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Failed to clear Telegram bot credentials"
      );
    } finally {
      setClearingBot(false);
    }
  }

  async function loadTelegramLink() {
    setError(null);
    setMessage(null);
    setLinking(true);
    try {
      const link = await api.telegramLink();
      setTelegramLink(link);
      setWaitingForLink(true);
      setMessage(
        "Link code ready. Open Telegram with the button below, then return here — we’ll confirm when you’re linked."
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to generate link code");
      setWaitingForLink(false);
    } finally {
      setLinking(false);
    }
  }

  async function unlinkTelegram() {
    if (!confirm("Disconnect Telegram? You will stop receiving alerts there."))
      return;
    setUnlinking(true);
    setError(null);
    setMessage(null);
    try {
      await api.telegramUnlink();
      setTelegramLink(null);
      setWaitingForLink(false);
      const status = await api.telegramStatus().catch(() => null);
      setTelegramStatus(status);
      await refreshUser();
      setMessage("Telegram unlinked.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to unlink Telegram");
    } finally {
      setUnlinking(false);
    }
  }

  async function copyLinkCode() {
    if (!telegramLink?.link_code) return;
    try {
      await navigator.clipboard.writeText(telegramLink.link_code);
      setCopiedCode(true);
      window.setTimeout(() => setCopiedCode(false), 1500);
    } catch {
      setError("Could not copy link code");
    }
  }

  async function saveWhatsAppCredentials() {
    setError(null);
    setMessage(null);
    if (!waToken.trim() || !waPhoneNumberId.trim()) {
      setError("Enter WhatsApp access token and phone number ID.");
      return;
    }
    setSavingWa(true);
    try {
      const status = await api.saveWhatsAppCredentials({
        access_token: waToken.trim(),
        phone_number_id: waPhoneNumberId.trim(),
      });
      setWhatsappStatus(status);
      setWaPhoneNumberId(status.phone_number_id || waPhoneNumberId.trim());
      setWaToken("");
      setMessage(
        "WhatsApp credentials saved. Enter your personal number to link alerts."
      );
      await refreshUser();
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Failed to save WhatsApp credentials"
      );
    } finally {
      setSavingWa(false);
    }
  }

  async function clearWhatsAppCredentials() {
    if (
      !confirm(
        "Remove WhatsApp credentials? Linked chat alerts will stop until you reconnect."
      )
    )
      return;
    setClearingWa(true);
    setError(null);
    setMessage(null);
    try {
      const status = await api.clearWhatsAppCredentials();
      setWhatsappStatus(status);
      setWaToken("");
      setWaPhoneNumberId("");
      setWaPhone("");
      setWaVerifyCode("");
      setMessage("WhatsApp credentials removed.");
      await refreshUser();
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Failed to clear WhatsApp credentials"
      );
    } finally {
      setClearingWa(false);
    }
  }

  async function startWhatsAppLink() {
    setError(null);
    setMessage(null);
    if (!waPhone.trim()) {
      setError("Enter your WhatsApp phone number with country code.");
      return;
    }
    setStartingWaLink(true);
    try {
      const status = await api.startWhatsAppLink(waPhone.trim());
      setWhatsappStatus(status);
      const fallbackCode =
        status.verification_code || status.debug_code || null;
      if (fallbackCode) {
        setWaVerifyCode(fallbackCode);
      }
      if (status.delivery_ok === false) {
        setError(
          status.delivery_message ||
            "WhatsApp could not deliver the OTP. Use the code shown below, or message the business number first and resend."
        );
        setMessage(
          fallbackCode
            ? `Pending code ready — enter ${fallbackCode} below (or it is prefilled) to finish linking.`
            : "Verification is pending. Enter the code below once you have it."
        );
      } else {
        setMessage(
          status.delivery_message ||
            "Verification code sent on WhatsApp. Enter it below to finish linking."
        );
      }
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Failed to send WhatsApp verification"
      );
    } finally {
      setStartingWaLink(false);
    }
  }

  async function verifyWhatsAppLink() {
    setError(null);
    setMessage(null);
    if (!waVerifyCode.trim()) {
      setError("Enter the verification code from WhatsApp.");
      return;
    }
    setVerifyingWa(true);
    try {
      const status = await api.verifyWhatsAppLink(waVerifyCode.trim());
      setWhatsappStatus(status);
      setWaVerifyCode("");
      setMessage("WhatsApp linked successfully.");
      await refreshUser();
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Failed to verify WhatsApp code"
      );
    } finally {
      setVerifyingWa(false);
    }
  }

  async function unlinkWhatsApp() {
    if (!confirm("Disconnect WhatsApp? You will stop receiving alerts there."))
      return;
    setUnlinkingWa(true);
    setError(null);
    setMessage(null);
    try {
      const status = await api.unlinkWhatsApp();
      setWhatsappStatus(status);
      setWaVerifyCode("");
      setMessage("WhatsApp unlinked.");
      await refreshUser();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to unlink WhatsApp");
    } finally {
      setUnlinkingWa(false);
    }
  }

  if (loading) {
    return <PageLoading label="Loading settings" />;
  }

  if (!prefs) {
    return (
      <div className="mx-auto max-w-3xl space-y-4 py-10 text-center">
        <AlertBanner>{error || "Failed to load settings"}</AlertBanner>
        <Button
          type="button"
          onClick={() => {
            setLoading(true);
            setError(null);
            void api
              .preferences()
              .then(setPrefs)
              .catch((e) =>
                setError(
                  e instanceof Error ? e.message : "Failed to load settings"
                )
              )
              .finally(() => setLoading(false));
          }}
        >
          Retry
        </Button>
      </div>
    );
  }

  const timezoneOptions = TIMEZONES.includes(prefs.timezone)
    ? TIMEZONES
    : [prefs.timezone, ...TIMEZONES];

  const modelOptions = AI_MODELS.includes(prefs.ai_model)
    ? AI_MODELS
    : [prefs.ai_model, ...AI_MODELS];

  const briefingOptions = BRIEFING_TIMES.includes(
    prefs.notifications.daily_briefing_time
  )
    ? BRIEFING_TIMES
    : [prefs.notifications.daily_briefing_time, ...BRIEFING_TIMES];

  const notificationOptions = [
    {
      key: "critical_immediate" as const,
      label: "Critical alerts immediately",
      icon: AlertTriangle,
    },
    {
      key: "high_prompt" as const,
      label: "Prompt for high priority",
      icon: Flag,
    },
    {
      key: "daily_briefing_enabled" as const,
      label: "Daily briefing",
      icon: CalendarDays,
    },
    {
      key: "quiet_hours_enabled" as const,
      label: "Quiet hours",
      icon: Moon,
    },
  ];

  return (
    <div className="space-y-6">
      <PageIntro
        eyebrow="Workspace"
        title="Settings"
        description="Monitoring, important-only mode, AI provider, Telegram, and WhatsApp alerts."
      />

      {error ? <AlertBanner>{error}</AlertBanner> : null}
      {message ? <AlertBanner tone="success">{message}</AlertBanner> : null}

      <SectionCard
        icon={User}
        title="Profile"
        description="Your account information and connected details."
        action={
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="bg-white"
            disabled
            title="Profile editing coming soon"
          >
            <Pencil className="h-3.5 w-3.5" />
            Edit Profile
          </Button>
        }
      >
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <div className="flex items-center gap-3 rounded-lg border border-border bg-surface/40 px-3.5 py-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand-faint text-brand-deep">
              <User className="h-4 w-4" aria-hidden />
            </div>
            <div className="min-w-0">
              <p className="text-xs text-muted-foreground">Name</p>
              <p className="truncate text-sm font-semibold text-navy">
                {user?.full_name || "—"}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-3 rounded-lg border border-border bg-surface/40 px-3.5 py-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand-faint text-brand-deep">
              <Mail className="h-4 w-4" aria-hidden />
            </div>
            <div className="min-w-0">
              <p className="text-xs text-muted-foreground">Email</p>
              <p className="truncate text-sm font-semibold text-navy">
                {user?.email || "—"}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-3 rounded-lg border border-border bg-surface/40 px-3.5 py-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand-faint text-brand-deep">
              <Send className="h-4 w-4" aria-hidden />
            </div>
            <div className="min-w-0">
              <p className="text-xs text-muted-foreground">Telegram</p>
              {telegramLinked ? (
                <StatusChip tone="success">Linked</StatusChip>
              ) : (
                <StatusChip tone="warning">Not linked</StatusChip>
              )}
            </div>
          </div>
          <div className="flex items-center gap-3 rounded-lg border border-border bg-surface/40 px-3.5 py-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand-faint text-brand-deep">
              <MessageCircle className="h-4 w-4" aria-hidden />
            </div>
            <div className="min-w-0">
              <p className="text-xs text-muted-foreground">WhatsApp</p>
              {whatsappLinked ? (
                <StatusChip tone="success">Linked</StatusChip>
              ) : (
                <StatusChip tone="warning">Not linked</StatusChip>
              )}
            </div>
          </div>
        </div>
      </SectionCard>

      <SectionCard
        icon={Layers}
        title="Monitoring"
        description="Configure how Inbox Sentinel analyses and processes your emails."
      >
        <div className="grid gap-4 sm:grid-cols-2">
          <FieldShell label="Timezone" htmlFor="timezone">
            <Select
              id="timezone"
              value={prefs.timezone}
              onChange={(e) =>
                setPrefs({ ...prefs, timezone: e.target.value })
              }
            >
              {timezoneOptions.map((tz) => (
                <option key={tz} value={tz}>
                  {tz}
                </option>
              ))}
            </Select>
          </FieldShell>

          <FieldShell label="Sync frequency (seconds)" htmlFor="freq">
            <Input
              id="freq"
              type="number"
              min={60}
              max={3600}
              value={prefs.monitoring_frequency_seconds}
              onChange={(e) =>
                setPrefs({
                  ...prefs,
                  monitoring_frequency_seconds: Number(e.target.value),
                })
              }
            />
          </FieldShell>

          <FieldShell label="AI provider" htmlFor="ai_provider">
            <Select
              id="ai_provider"
              value={
                prefs.ai_provider === "openai_compatible" ||
                prefs.ai_provider === "ollama"
                  ? prefs.ai_provider
                  : "openai_compatible"
              }
              onChange={(e) =>
                setPrefs({
                  ...prefs,
                  ai_provider: e.target.value as
                    | "ollama"
                    | "openai_compatible",
                })
              }
            >
              <option value="openai_compatible">
                OpenAI-compatible / OpenRouter
              </option>
              <option value="ollama">Ollama (local)</option>
            </Select>
          </FieldShell>

          <FieldShell label="AI model" htmlFor="ai_model">
            <Select
              id="ai_model"
              value={prefs.ai_model}
              onChange={(e) =>
                setPrefs({ ...prefs, ai_model: e.target.value })
              }
            >
              {modelOptions.map((model) => (
                <option key={model} value={model}>
                  {model}
                </option>
              ))}
            </Select>
          </FieldShell>
        </div>

        <div className="mt-5 grid gap-3 sm:grid-cols-2">
          <label className="flex cursor-pointer items-start gap-3 rounded-lg border border-border bg-surface/30 px-3.5 py-3">
            <GoldCheck
              checked={prefs.privacy_local_ai_preferred}
              onChange={(next) =>
                setPrefs({
                  ...prefs,
                  privacy_local_ai_preferred: next,
                })
              }
            />
            <span>
              <span className="block text-sm font-medium text-navy">
                Prefer local AI when available
              </span>
              <span className="mt-0.5 block text-xs text-muted-foreground">
                Use a local model if detected on your system.
              </span>
            </span>
          </label>

          <label className="flex cursor-pointer items-start gap-3 rounded-lg border border-border bg-surface/30 px-3.5 py-3">
            <GoldCheck
              checked={prefs.important_only !== false}
              onChange={(next) =>
                setPrefs({
                  ...prefs,
                  important_only: next,
                })
              }
            />
            <span>
              <span className="block text-sm font-medium text-navy">
                Important only
              </span>
              <span className="mt-0.5 block text-xs text-muted-foreground">
                Skip spam/promotions and hide unimportant mail from inbox lists.
              </span>
            </span>
          </label>
        </div>
      </SectionCard>

      <SectionCard
        icon={Bell}
        title="Notifications"
        description="Choose which alerts you want to receive and when."
      >
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {notificationOptions.map(({ key, label, icon: Icon }) => (
            <label
              key={key}
              className="flex cursor-pointer items-start gap-3 rounded-lg border border-border bg-surface/30 px-3.5 py-3"
            >
              <GoldCheck
                checked={prefs.notifications[key]}
                onChange={(next) =>
                  setPrefs({
                    ...prefs,
                    notifications: {
                      ...prefs.notifications,
                      [key]: next,
                    },
                  })
                }
              />
              <span className="min-w-0">
                <span className="mb-1 flex items-center gap-1.5 text-brand-deep">
                  <Icon className="h-3.5 w-3.5" aria-hidden />
                </span>
                <span className="block text-sm font-medium leading-snug text-navy">
                  {label}
                </span>
              </span>
            </label>
          ))}
        </div>

        <div className="mt-5 grid gap-4 sm:grid-cols-3">
          <FieldShell label="Daily briefing time" htmlFor="briefing">
            <div className="relative">
              <Clock3 className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <Select
                id="briefing"
                className="pl-9"
                value={prefs.notifications.daily_briefing_time}
                onChange={(e) =>
                  setPrefs({
                    ...prefs,
                    notifications: {
                      ...prefs.notifications,
                      daily_briefing_time: e.target.value,
                    },
                  })
                }
              >
                {briefingOptions.map((time) => (
                  <option key={time} value={time}>
                    {time}
                  </option>
                ))}
              </Select>
            </div>
          </FieldShell>
          <FieldShell label="Working hours start" htmlFor="work_start">
            <Input
              id="work_start"
              type="time"
              value={prefs.notifications.working_hours_start}
              onChange={(e) =>
                setPrefs({
                  ...prefs,
                  notifications: {
                    ...prefs.notifications,
                    working_hours_start: e.target.value,
                  },
                })
              }
            />
          </FieldShell>
          <FieldShell label="Working hours end" htmlFor="work_end">
            <Input
              id="work_end"
              type="time"
              value={prefs.notifications.working_hours_end}
              onChange={(e) =>
                setPrefs({
                  ...prefs,
                  notifications: {
                    ...prefs.notifications,
                    working_hours_end: e.target.value,
                  },
                })
              }
            />
          </FieldShell>
        </div>
      </SectionCard>

      <SectionCard
        icon={Mail}
        title="Sender lists"
        description="VIP senders, trusted organisations, and ignored senders. Lists guide scoring; they do not make every message critical."
      >
        <div className="grid gap-4 lg:grid-cols-3">
          {(
            [
              ["important_senders", "Important senders"],
              ["trusted_organisations", "Trusted organisations"],
              ["ignored_senders", "Ignored senders"],
            ] as const
          ).map(([key, label]) => (
            <FieldShell key={key} label={label} htmlFor={key}>
              <textarea
                id={key}
                rows={5}
                value={(prefs[key] || []).join("\n")}
                onChange={(e) =>
                  setPrefs({
                    ...prefs,
                    [key]: e.target.value
                      .split(/[\n,]/)
                      .map((s) => s.trim().toLowerCase())
                      .filter(Boolean),
                  })
                }
                placeholder="one email or domain per line"
                className="w-full rounded-lg border border-border bg-white px-3 py-2 text-sm text-navy focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20"
              />
            </FieldShell>
          ))}
        </div>
      </SectionCard>

      <SectionCard
        icon={Send}
        title="Telegram"
        description="Save your bot credentials here, then link your chat to receive critical alerts."
        action={
          telegramLinked ? (
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="bg-white"
              disabled={unlinking}
              onClick={() => void unlinkTelegram()}
            >
              {unlinking ? (
                <Spinner className="h-3.5 w-3.5" />
              ) : (
                <Link2Off className="h-3.5 w-3.5" />
              )}
              Unlink chat
            </Button>
          ) : null
        }
      >
        <div className="space-y-5">
          <div className="rounded-lg border border-border bg-surface/30 p-4">
            <p className="text-sm font-medium text-navy">Bot credentials</p>
            <p className="mt-1 text-xs text-muted-foreground">
              Create a bot with <code>@BotFather</code> → /newbot, then paste the
              token and username below. The token is encrypted at rest and never
              shown again.
            </p>
            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              <FieldShell label="Bot username" htmlFor="tg_bot_username">
                <Input
                  id="tg_bot_username"
                  placeholder="MyInboxBot"
                  value={botUsername}
                  onChange={(e) => setBotUsername(e.target.value)}
                  autoComplete="off"
                />
              </FieldShell>
              <FieldShell label="Bot token" htmlFor="tg_bot_token">
                <Input
                  id="tg_bot_token"
                  type="password"
                  placeholder={
                    telegramStatus?.token_hint
                      ? `Saved ${telegramStatus.token_hint} — paste to replace`
                      : "123456:ABC-DEF..."
                  }
                  value={botToken}
                  onChange={(e) => setBotToken(e.target.value)}
                  autoComplete="off"
                />
              </FieldShell>
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <Button
                type="button"
                size="sm"
                disabled={savingBot}
                onClick={() => void saveBotCredentials()}
              >
                {savingBot ? <Spinner className="h-3.5 w-3.5" /> : <Check className="h-3.5 w-3.5" />}
                Save bot credentials
              </Button>
              {telegramStatus?.configured ? (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="bg-white"
                  disabled={clearingBot}
                  onClick={() => void clearBotCredentials()}
                >
                  {clearingBot ? (
                    <Spinner className="h-3.5 w-3.5" />
                  ) : (
                    "Clear credentials"
                  )}
                </Button>
              ) : null}
              {telegramStatus?.configured ? (
                <span className="text-xs text-success">
                  Bot ready
                  {telegramStatus.bot_username
                    ? ` (@${telegramStatus.bot_username})`
                    : ""}
                  {telegramStatus.token_hint
                    ? ` · token ${telegramStatus.token_hint}`
                    : ""}
                </span>
              ) : (
                <span className="text-xs text-muted-foreground">
                  Not configured yet
                </span>
              )}
            </div>
          </div>

          {telegramLinked ? (
            <div className="flex flex-wrap items-center gap-3 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
              <span className="inline-flex h-2 w-2 rounded-full bg-success" />
              <span>
                Chat linked
                {telegramStatus?.bot_username
                  ? ` via @${telegramStatus.bot_username}`
                  : ""}
                . Critical and high-priority alerts will arrive in Telegram.
              </span>
            </div>
          ) : telegramLink ? (
            <div className="space-y-4 text-sm">
              <ol className="list-decimal space-y-1.5 pl-5 text-muted-foreground">
                <li>Copy the code or tap Open Telegram below.</li>
                <li>
                  Confirm the chat with{" "}
                  <span className="font-mono font-medium text-navy">
                    @{telegramLink.bot_username}
                  </span>
                  .
                </li>
                <li>
                  Or send{" "}
                  <span className="font-mono text-navy">
                    /start {telegramLink.link_code}
                  </span>{" "}
                  manually.
                </li>
              </ol>
              <div className="flex flex-wrap items-center gap-2">
                <p className="rounded-lg bg-surface px-4 py-3 font-mono text-lg tracking-[0.2em] text-navy">
                  {telegramLink.link_code}
                </p>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="bg-white"
                  onClick={() => void copyLinkCode()}
                >
                  <Copy className="h-3.5 w-3.5" />
                  {copiedCode ? "Copied" : "Copy"}
                </Button>
              </div>
              <div className="flex flex-wrap items-center gap-3">
                <a
                  href={telegramLink.deep_link}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-brand px-3.5 py-2 text-sm font-medium text-white hover:bg-brand-deep"
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  <ExternalLink className="h-3.5 w-3.5" />
                  Open Telegram
                </a>
                {waitingForLink ? (
                  <span className="inline-flex items-center gap-2 text-xs text-muted-foreground">
                    <Spinner className="h-3.5 w-3.5" />
                    Waiting for link confirmation…
                  </span>
                ) : (
                  <span className="text-xs text-muted-foreground">
                    Expires in{" "}
                    {Math.round(telegramLink.expires_in_seconds / 60)} minutes
                  </span>
                )}
              </div>
            </div>
          ) : (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-white px-4 py-3">
              <p className="text-sm text-muted-foreground">
                After saving bot credentials, generate a one-time code to link
                your Telegram chat.
              </p>
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="border-brand/40 bg-white text-brand-deep hover:bg-brand-faint"
                disabled={linking || !telegramStatus?.configured}
                onClick={() => void loadTelegramLink()}
              >
                {linking ? (
                  <Spinner className="h-3.5 w-3.5" />
                ) : (
                  <Link2 className="h-3.5 w-3.5" />
                )}
                Generate link code
              </Button>
            </div>
          )}
        </div>
      </SectionCard>

      <SectionCard
        icon={MessageCircle}
        title="WhatsApp"
        description="Connect WhatsApp Cloud API to receive critical alerts on your phone."
        action={
          whatsappLinked ? (
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="bg-white"
              disabled={unlinkingWa}
              onClick={() => void unlinkWhatsApp()}
            >
              {unlinkingWa ? (
                <Spinner className="h-3.5 w-3.5" />
              ) : (
                <Link2Off className="h-3.5 w-3.5" />
              )}
              Unlink chat
            </Button>
          ) : null
        }
      >
        <div className="space-y-5">
          <div className="rounded-lg border border-border bg-surface/30 p-4">
            <p className="text-sm font-medium text-navy">Cloud API credentials</p>
            <p className="mt-1 text-xs text-muted-foreground">
              From Meta Developer → WhatsApp → API Setup: copy the permanent
              access token and Phone number ID. Token is encrypted at rest.
            </p>
            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              <FieldShell label="Phone number ID" htmlFor="wa_phone_number_id">
                <Input
                  id="wa_phone_number_id"
                  placeholder="123456789012345"
                  value={waPhoneNumberId}
                  onChange={(e) => setWaPhoneNumberId(e.target.value)}
                  autoComplete="off"
                />
              </FieldShell>
              <FieldShell label="Access token" htmlFor="wa_access_token">
                <Input
                  id="wa_access_token"
                  type="password"
                  placeholder={
                    whatsappStatus?.token_hint
                      ? `Saved ${whatsappStatus.token_hint} — paste to replace`
                      : "EAAB..."
                  }
                  value={waToken}
                  onChange={(e) => setWaToken(e.target.value)}
                  autoComplete="off"
                />
              </FieldShell>
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <Button
                type="button"
                size="sm"
                disabled={savingWa}
                onClick={() => void saveWhatsAppCredentials()}
              >
                {savingWa ? (
                  <Spinner className="h-3.5 w-3.5" />
                ) : (
                  <Check className="h-3.5 w-3.5" />
                )}
                Save WhatsApp credentials
              </Button>
              {whatsappStatus?.configured ? (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="bg-white"
                  disabled={clearingWa}
                  onClick={() => void clearWhatsAppCredentials()}
                >
                  {clearingWa ? (
                    <Spinner className="h-3.5 w-3.5" />
                  ) : (
                    "Clear credentials"
                  )}
                </Button>
              ) : null}
              {whatsappStatus?.configured ? (
                <span className="text-xs text-success">
                  API ready
                  {whatsappStatus.display_phone_number
                    ? ` (${whatsappStatus.display_phone_number})`
                    : ""}
                  {whatsappStatus.token_hint
                    ? ` · token ${whatsappStatus.token_hint}`
                    : ""}
                </span>
              ) : (
                <span className="text-xs text-muted-foreground">
                  Not configured yet
                </span>
              )}
            </div>
          </div>

          {whatsappLinked ? (
            <div className="flex flex-wrap items-center gap-3 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
              <span className="inline-flex h-2 w-2 rounded-full bg-success" />
              <span>
                Linked to{" "}
                <span className="font-mono">
                  {whatsappStatus?.linked_phone || "your WhatsApp"}
                </span>
                . Critical and high-priority alerts will arrive on WhatsApp.
              </span>
            </div>
          ) : (
            <div className="space-y-4 rounded-lg border border-border bg-white p-4">
              {!whatsappStatus?.configured ? (
                <p className="rounded-lg border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-sm text-amber-950">
                  Save Cloud API credentials above first. Then you can enter
                  your personal WhatsApp number and send a one-time code — no
                  .env required.
                </p>
              ) : (
                <p className="text-sm text-muted-foreground">
                  Enter your personal WhatsApp number with country code (E.164,
                  e.g. +234…). We send a one-time code there — enter it below to
                  confirm. If Meta blocks the first send, open WhatsApp, message
                  your business display number once, then click Send again — or
                  use the on-screen fallback code.
                </p>
              )}
              <div className="grid gap-3 sm:grid-cols-2">
                <FieldShell label="Your WhatsApp number" htmlFor="wa_phone">
                  <Input
                    id="wa_phone"
                    placeholder="+2348012345678"
                    value={waPhone}
                    onChange={(e) => setWaPhone(e.target.value)}
                    autoComplete="tel"
                  />
                </FieldShell>
                <FieldShell label="Verification code" htmlFor="wa_code">
                  <Input
                    id="wa_code"
                    placeholder="ABCD1234"
                    value={waVerifyCode}
                    onChange={(e) => setWaVerifyCode(e.target.value)}
                    disabled={
                      !whatsappStatus?.pending_verification &&
                      !whatsappStatus?.verification_code &&
                      !whatsappStatus?.debug_code
                    }
                    autoComplete="one-time-code"
                  />
                </FieldShell>
              </div>
              {whatsappStatus?.verification_code ||
              whatsappStatus?.debug_code ? (
                <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-950">
                  <p className="font-medium">
                    {whatsappStatus.delivery_ok === false
                      ? "WhatsApp delivery failed — use this code"
                      : "Dev verification code"}
                  </p>
                  <p className="mt-1 font-mono text-lg tracking-wider">
                    {whatsappStatus.verification_code ||
                      whatsappStatus.debug_code}
                  </p>
                  <p className="mt-1 text-xs text-amber-900/80">
                    Expires in 10 minutes. Click Verify &amp; link after
                    confirming.
                  </p>
                </div>
              ) : null}
              <div className="flex flex-wrap items-center gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="border-brand/40 bg-white text-brand-deep hover:bg-brand-faint"
                  disabled={
                    startingWaLink ||
                    !whatsappStatus?.configured ||
                    !waPhone.trim()
                  }
                  title={
                    !whatsappStatus?.configured
                      ? "Save WhatsApp credentials above first"
                      : !waPhone.trim()
                        ? "Enter your personal WhatsApp number"
                        : undefined
                  }
                  onClick={() => void startWhatsAppLink()}
                >
                  {startingWaLink ? (
                    <Spinner className="h-3.5 w-3.5" />
                  ) : (
                    <MessageCircle className="h-3.5 w-3.5" />
                  )}
                  Send verification code
                </Button>
                <Button
                  type="button"
                  size="sm"
                  disabled={
                    verifyingWa ||
                    (!whatsappStatus?.pending_verification &&
                      !whatsappStatus?.verification_code &&
                      !whatsappStatus?.debug_code) ||
                    !waVerifyCode.trim()
                  }
                  onClick={() => void verifyWhatsAppLink()}
                >
                  {verifyingWa ? (
                    <Spinner className="h-3.5 w-3.5" />
                  ) : (
                    <Link2 className="h-3.5 w-3.5" />
                  )}
                  Verify & link
                </Button>
                {whatsappStatus?.pending_verification ? (
                  <span className="text-xs text-muted-foreground">
                    {whatsappStatus.delivery_ok === false
                      ? "Code pending — use on-screen code or message business WA then resend"
                      : "Code sent — check WhatsApp (expires in 10 minutes)"}
                  </span>
                ) : !whatsappStatus?.configured ? (
                  <span className="text-xs text-muted-foreground">
                    Send unlocks after credentials are saved
                  </span>
                ) : null}
              </div>
            </div>
          )}
        </div>
      </SectionCard>

      <SectionCard
        icon={Users}
        title="Team"
        description="Invite an assistant after you grant access. Sharing starts only when the mailbox owner invites them."
      >
        <TeamPanel />
      </SectionCard>

      <SectionCard
        icon={History}
        title="Activity"
        description="See who opened which thread and who completed or escalated work."
      >
        <ActivityPanel />
      </SectionCard>

      <SectionCard
        icon={Shield}
        title="Security"
        description="Authenticator MFA and signed-in sessions."
      >
        <SecurityPanel />
      </SectionCard>

      <div className="flex justify-end pb-2">
        <Button
          type="button"
          className="px-6"
          onClick={() => void save()}
          disabled={saving}
        >
          {saving ? (
            <Spinner className="h-4 w-4" />
          ) : (
            <Check className="h-4 w-4" />
          )}
          Save Changes
        </Button>
      </div>
    </div>
  );
}
